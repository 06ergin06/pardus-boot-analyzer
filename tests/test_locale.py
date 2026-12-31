"""Tests for translation catalogs and locale coverage."""
import ast
import gettext
import glob
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src import locale_mgr


def code_keys():
    keys = set()
    for path in [os.path.join(ROOT, "main.py")] + glob.glob(os.path.join(ROOT, "src", "**", "*.py"), recursive=True):
        with open(path, encoding="utf-8") as f:
            text = f.read()
        keys.update(re.findall(r'tr\(\s*[\'"]([^\'"]+)[\'"]', text))
    return keys


class LocaleTest(unittest.TestCase):
    def test_fallback_dict_has_no_duplicate_keys(self):
        with open(os.path.join(ROOT, "src", "locale_mgr.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "FALLBACK_DICT" for t in node.targets
            ):
                for lang_node in node.value.values:
                    keys = [k.value for k in lang_node.keys]
                    self.assertEqual(len(keys), len(set(keys)), "duplicate key in FALLBACK_DICT")
                return
        self.fail("FALLBACK_DICT not found")

    def test_fallback_dicts_cover_the_same_keys(self):
        fb = locale_mgr.FALLBACK_DICT
        self.assertEqual(set(fb["tr"]), set(fb["en"]))

    def test_every_code_key_exists_in_both_languages(self):
        fb = locale_mgr.FALLBACK_DICT
        for key in code_keys():
            self.assertIn(key, fb["tr"], f"missing tr key: {key}")
            self.assertIn(key, fb["en"], f"missing en key: {key}")

    def test_mo_catalogs_contain_every_fallback_key(self):
        for lang in ("tr", "en"):
            gt = gettext.translation(
                "messages", localedir=os.path.join(ROOT, "locale"), languages=[lang], fallback=True
            )
            for key in locale_mgr.FALLBACK_DICT[lang]:
                self.assertNotEqual(gt.gettext(key), key, f"{lang} .mo missing {key}")

    def test_tr_resolves_every_key_in_both_languages(self):
        fb = locale_mgr.FALLBACK_DICT
        original = locale_mgr.LANG
        try:
            for lang in ("tr", "en"):
                locale_mgr.init_locale(lang)
                for key, expected in fb[lang].items():
                    self.assertEqual(locale_mgr.tr(key), expected, f"{lang}:{key}")
        finally:
            locale_mgr.init_locale(original)

    def test_tutorial_keys_exist_in_both_languages(self):
        from src.tutorial import TUTORIAL_STEP_KEYS
        fb = locale_mgr.FALLBACK_DICT
        self.assertTrue(TUTORIAL_STEP_KEYS)
        for key in TUTORIAL_STEP_KEYS:
            self.assertIn(key, fb["tr"], key)
            self.assertIn(key, fb["en"], key)

    def test_edge_newlines_are_restored(self):
        original = locale_mgr.LANG
        try:
            for lang in ("tr", "en"):
                locale_mgr.init_locale(lang)
                self.assertTrue(locale_mgr.tr("critical_maske_uyarisi").startswith("\n\n"))
                self.assertTrue(locale_mgr.tr("ve_daha_fazla_service").endswith("\n"))
                self.assertTrue(locale_mgr.tr("profile_apply_dependency_mesaji").endswith("\n\n"))
                self.assertEqual(locale_mgr.tr("hizmetler_yukleniyor") != "hizmetler_yukleniyor", True)
                self.assertEqual(locale_mgr.tr("yetkilendir") != "yetkilendir", True)
        finally:
            locale_mgr.init_locale(original)


if __name__ == "__main__":
    unittest.main()
