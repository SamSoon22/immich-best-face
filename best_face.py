#!/usr/bin/env python3
"""Choose the largest detected face photo for each Immich person."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable


class ImmichAPIError(RuntimeError):
    """Raised when Immich returns an invalid response or a request fails."""


def make_client(base_url: str, key: str) -> Callable[..., Any]:
    """Create a small standard-library Immich API client."""
    base = base_url.rstrip("/") + "/api"

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(
            base + path,
            method=method,
            data=data,
            headers={
                "x-api-key": key,
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            # Do not include request headers or the API key in error output.
            detail = exc.read().decode("utf-8", errors="replace").strip()
            if len(detail) > 500:
                detail = detail[:500] + "…"
            suffix = f": {detail}" if detail else ""
            raise ImmichAPIError(
                f"Immich API returned HTTP {exc.code} for {method} {path}{suffix}"
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ImmichAPIError(
                f"Could not reach Immich for {method} {path}: {exc}"
            ) from None

        if not raw:
            return None
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ImmichAPIError(
                f"Immich returned invalid JSON for {method} {path}"
            ) from None

    return call


def all_people(call: Callable[..., Any]) -> list[dict[str, Any]]:
    """Fetch all visible people, following Immich pagination."""
    page = 1
    people: list[dict[str, Any]] = []
    while True:
        result = call("GET", f"/people?size=1000&page={page}&withHidden=false")
        if not isinstance(result, dict) or not isinstance(result.get("people"), list):
            raise ImmichAPIError("Unexpected response while fetching people")
        people.extend(p for p in result["people"] if isinstance(p, dict))
        if not result.get("hasNextPage"):
            return people
        page += 1
        if page > 10000:
            raise ImmichAPIError("Stopped after 10,000 people pages; check the server response")


def best_face_for(
    call: Callable[..., Any], person_id: str, samples: int
) -> tuple[tuple[float, str, str] | None, int]:
    """Return the asset with the largest detected face for one person."""
    result = call(
        "POST", "/search/metadata", {"personIds": [person_id], "size": samples}
    )
    try:
        assets = result["assets"]["items"]
    except (TypeError, KeyError):
        raise ImmichAPIError("Unexpected response while searching person photos") from None
    if not isinstance(assets, list):
        raise ImmichAPIError("Unexpected photo list in Immich search response")

    best: tuple[float, str, str] | None = None
    checked = 0
    for asset in assets:
        if not isinstance(asset, dict) or asset.get("type") != "IMAGE":
            continue
        asset_id = asset.get("id")
        if not isinstance(asset_id, str) or not asset_id:
            continue
        try:
            faces = call("GET", "/faces?id=" + urllib.parse.quote(asset_id, safe=""))
        except ImmichAPIError as exc:
            print(f"Warning: could not inspect an asset face: {exc}", file=sys.stderr)
            continue
        if not isinstance(faces, list):
            print("Warning: Immich returned an unexpected face list; skipping asset", file=sys.stderr)
            continue
        for face in faces:
            if not isinstance(face, dict):
                continue
            face_person = face.get("person")
            if not isinstance(face_person, dict) or face_person.get("id") != person_id:
                continue
            try:
                width = float(face["boundingBoxX2"]) - float(face["boundingBoxX1"])
                height = float(face["boundingBoxY2"]) - float(face["boundingBoxY1"])
            except (KeyError, TypeError, ValueError):
                continue
            face_size = min(width, height)
            if face_size <= 0:
                continue
            checked += 1
            if best is None or face_size > best[0]:
                filename = asset.get("originalFileName")
                best = (face_size, asset_id, filename if isinstance(filename, str) else "unknown filename")
    return best, checked


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer") from None
    if number < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return number


def valid_url(value: str) -> str:
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise argparse.ArgumentTypeError("must be a valid http:// or https:// URL")
    if parsed.username or parsed.password:
        raise argparse.ArgumentTypeError("do not put credentials in the URL; use an API key")
    return value.rstrip("/")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=positive_int, default=20,
                        help="people to process (default: 20)")
    parser.add_argument("--samples", type=positive_int, default=150,
                        help="photos to check per person (default: 150)")
    parser.add_argument("--min-face", type=non_negative_int, default=0,
                        help="skip people whose best face is smaller than this many pixels")
    parser.add_argument("--include-named", action="store_true",
                        help="also process people that already have a name")
    parser.add_argument("--apply", action="store_true",
                        help="actually change thumbnails (default: dry run)")
    parser.add_argument("--url", type=valid_url,
                        default=os.environ.get("IMMICH_URL", "http://localhost:2283"),
                        help="Immich address (or IMMICH_URL; default: http://localhost:2283)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    key = os.environ.get("IMMICH_API_KEY") or os.environ.get("IMMICH_KEY")
    if not key:
        print("Error: set IMMICH_API_KEY first (or use the legacy IMMICH_KEY variable).", file=sys.stderr)
        return 2

    call = make_client(args.url, key)
    try:
        people = all_people(call)
        todo = [p for p in people if args.include_named or not p.get("name")][:args.limit]
        mode = "APPLY" if args.apply else "DRY RUN (nothing changed)"
        print(f"{len(people)} visible people; processing {len(todo)}. Mode: {mode}\n")

        for person in todo:
            person_id = person.get("id")
            if not isinstance(person_id, str) or not person_id:
                print("Person without a valid ID: skipped")
                continue
            label = person.get("name") or person_id[:8]
            best, checked = best_face_for(call, person_id, args.samples)
            if best is None:
                print(f"{label}: no usable photo face, skipped")
                continue
            size, asset_id, filename = best
            if size < args.min_face:
                print(f"{label}: best face only {size:g} px (< {args.min_face}), skipped")
                continue
            print(f"{label}: {checked} faces checked; best {size:g} px in {filename}")
            if args.apply:
                call("PUT", "/people/" + urllib.parse.quote(person_id, safe=""),
                     {"featureFaceAssetId": asset_id})
                print("  updated")
        print("\nDONE")
        return 0
    except ImmichAPIError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
