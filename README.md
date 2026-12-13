# immich-best-face

> An open-source utility by [Omar Studio](https://www.omarabbas.me).

Choose a better People thumbnail in [Immich](https://immich.app/) by finding the largest detected face among a person's photos.

The tool updates only the person's \`featureFaceAssetId\`. It does not rename, hide, merge, or delete people or photos.

## Safety

- Dry-run mode is the default. Nothing changes unless you pass \`--apply\`.
- Start with a small \`--limit\` and review the proposed changes.
- Back up your Immich database before applying changes.
- Use an Immich API key with only the permissions the installed Immich version requires to read people/assets and update people.
- Keep your API key private. Do not commit it, paste it into an issue, or put it in the command line.
- The largest detected face is used as a simple size heuristic. This does not measure sharpness, expression, image quality, or whether a face is obscured.

This project is independent and is not affiliated with or endorsed by the Immich project.

## Requirements

- Python 3.10 or newer
- An Immich server and an API key
- No third-party Python packages

## Setup

Set your API key in the environment:

\`\`\`bash
export IMMICH_API_KEY="your-api-key"
# Optional; defaults to http://localhost:2283
export IMMICH_URL="http://localhost:2283"
\`\`\`

Create an API key in Immich from your account settings. Grant only the permissions needed by the endpoints supported by your Immich version.

## Usage

Preview up to five unnamed people without changing anything:

\`\`\`bash
python3 best_face.py --limit 5
\`\`\`

Apply the changes after reviewing the dry-run output:

\`\`\`bash
python3 best_face.py --limit 5 --apply
\`\`\`

Include people who already have a name:

\`\`\`bash
python3 best_face.py --include-named --limit 10
\`\`\`

Only update people whose best detected face is at least 80 pixels across its shorter dimension:

\`\`\`bash
python3 best_face.py --min-face 80 --limit 10
\`\`\`

## Options

| Option | Description | Default |
|---|---|---:|
| \`--limit N\` | Maximum number of people to process; must be greater than zero. | \`20\` |
| \`--samples N\` | Maximum number of photos searched per person; must be greater than zero. | \`150\` |
| \`--min-face PX\` | Skip people whose best face is smaller than this many pixels; zero disables the threshold. | \`0\` |
| \`--include-named\` | Also process people who already have a name. | Off |
| \`--apply\` | Write the selected thumbnail to Immich. Without it, the tool only previews. | Off |
| \`--url URL\` | Immich server URL. Supports HTTP and HTTPS. | \`IMMICH_URL\` or \`http://localhost:2283\` |

The API key can be supplied as \`IMMICH_API_KEY\`. \`IMMICH_KEY\` is also accepted for compatibility with earlier versions.

## Run tests

The test suite uses only Python's standard library:

\`\`\`bash
python3 -m unittest discover -s . -p 'test*.py' -v
\`\`\`

## Compatibility

Immich's API can change between releases. This project uses the People, metadata search, face lookup, and person update API routes. It has not been integration-tested against every Immich release. Check compatibility with your installed server using a dry run before applying changes.

## About Omar Studio

[Omar Studio](https://www.omarabbas.me) is the independent creative and technology practice behind this project. Explore more work and projects at [omarabbas.me](https://www.omarabbas.me).

This is an independent community tool. It is not affiliated with or endorsed by Immich. Contributions, bug reports, and practical feedback are welcome.

## License

MIT. See [LICENSE](LICENSE).
