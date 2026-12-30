"""Tests for the language preference config writer."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import locale_mgr


class LanguageConfigTest(unittest.TestCase):
    def setUp(self):
        self.original_lang = locale_mgr.LANG

    def tearDown(self):
        locale_mgr.init_locale(self.original_lang)

    def test_save_lang_pref_preserves_existing_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "config.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"lang": "tr", "window": {"w": 1000}}, f)
            with mock.patch.object(locale_mgr, "CONFIG_DIR", directory), \
                    mock.patch.object(locale_mgr, "CONFIG_PATH", path):
                locale_mgr.save_lang_pref("en")
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data, {"lang": "en", "window": {"w": 1000}})
            self.assertEqual(os.listdir(directory), ["config.json"])

    def test_save_lang_pref_creates_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "sub", "config.json")
            config_dir = os.path.join(directory, "sub")
            with mock.patch.object(locale_mgr, "CONFIG_DIR", config_dir), \
                    mock.patch.object(locale_mgr, "CONFIG_PATH", path):
                locale_mgr.save_lang_pref("tr")
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"lang": "tr"})


if __name__ == "__main__":
    unittest.main()
