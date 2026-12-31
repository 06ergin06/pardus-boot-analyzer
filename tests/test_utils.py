"""Tests for shared utility helpers."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.utils import parse_blame_time, STATUS_LABEL_KEYS


class ParseBlameTimeTest(unittest.TestCase):
    def test_supported_formats(self):
        cases = {
            "1.2s": 1.2,
            "500ms": 0.5,
            "1min 8.634s": 68.634,
            "2min": 120.0,
            "1h 2min 3s": 3723.0,
            "12.345us": 12.345e-6,
            "1min 500ms": 60.5,
            "491ms": 0.491,
            "": 0.0,
            "abc": 0.0,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertAlmostEqual(parse_blame_time(text), expected, places=9)

    def test_failed_status_has_a_label_key(self):
        self.assertEqual(STATUS_LABEL_KEYS.get("failed"), "failed_state")

    def test_make_status_markup_escapes_translation(self):
        from unittest import mock
        from src.utils import make_status_markup
        with mock.patch("src.utils.status_label", return_value="A & <B>"):
            markup = make_status_markup("active")
        self.assertIn("A &amp; &lt;B&gt;", markup)


if __name__ == "__main__":
    unittest.main()
