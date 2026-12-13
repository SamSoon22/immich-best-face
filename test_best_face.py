import unittest

import best_face


class ValidationTests(unittest.TestCase):
    def test_positive_int(self):
        self.assertEqual(best_face.positive_int("12"), 12)
        for value in ("0", "-1", "abc"):
            with self.subTest(value=value), self.assertRaises(Exception):
                best_face.positive_int(value)

    def test_non_negative_int(self):
        self.assertEqual(best_face.non_negative_int("0"), 0)
        with self.assertRaises(Exception):
            best_face.non_negative_int("-1")

    def test_url_validation(self):
        self.assertEqual(best_face.valid_url("https://immich.example/"), "https://immich.example")
        for value in ("localhost:2283", "ftp://example.com", "https://user:pass@example.com"):
            with self.subTest(value=value), self.assertRaises(Exception):
                best_face.valid_url(value)


class FaceSelectionTests(unittest.TestCase):
    def test_selects_largest_matching_face_and_ignores_video(self):
        def fake_call(method, path, body=None):
            if method == "POST":
                return {"assets": {"items": [
                    {"id": "small", "type": "IMAGE", "originalFileName": "small.jpg"},
                    {"id": "large", "type": "IMAGE", "originalFileName": "large.jpg"},
                    {"id": "video", "type": "VIDEO"},
                ]}}
            if path == "/faces?id=small":
                return [{"person": {"id": "person"}, "boundingBoxX1": 0, "boundingBoxY1": 0,
                         "boundingBoxX2": 30, "boundingBoxY2": 40}]
            if path == "/faces?id=large":
                return [{"person": {"id": "person"}, "boundingBoxX1": 0, "boundingBoxY1": 0,
                         "boundingBoxX2": 90, "boundingBoxY2": 100}]
            raise AssertionError(path)

        best, checked = best_face.best_face_for(fake_call, "person", 10)
        self.assertEqual(best, (90.0, "large", "large.jpg"))
        self.assertEqual(checked, 2)

    def test_ignores_invalid_or_non_positive_boxes(self):
        def fake_call(method, path, body=None):
            if method == "POST":
                return {"assets": {"items": [{"id": "asset", "type": "IMAGE"}]}}
            return [
                {"person": {"id": "p"}, "boundingBoxX1": 5, "boundingBoxY1": 5,
                 "boundingBoxX2": 5, "boundingBoxY2": 20},
                {"person": {"id": "p"}, "boundingBoxX1": "bad", "boundingBoxY1": 0,
                 "boundingBoxX2": 10, "boundingBoxY2": 10},
            ]
        best, checked = best_face.best_face_for(fake_call, "p", 10)
        self.assertIsNone(best)
        self.assertEqual(checked, 0)

    def test_unexpected_search_response_raises_clear_error(self):
        with self.assertRaises(best_face.ImmichAPIError):
            best_face.best_face_for(lambda *args: {}, "p", 10)


class PeopleTests(unittest.TestCase):
    def test_paginates_people(self):
        calls = []
        def fake_call(method, path, body=None):
            calls.append(path)
            if "page=1" in path:
                return {"people": [{"id": "1"}], "hasNextPage": True}
            return {"people": [{"id": "2"}], "hasNextPage": False}
        self.assertEqual([p["id"] for p in best_face.all_people(fake_call)], ["1", "2"])
        self.assertEqual(len(calls), 2)

    def test_invalid_people_response_raises(self):
        with self.assertRaises(best_face.ImmichAPIError):
            best_face.all_people(lambda *args: None)


if __name__ == "__main__":
    unittest.main()
