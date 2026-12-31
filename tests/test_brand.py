"""Tests for BootFN brand constants and legacy config migration."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import brand


class BrandConfigTest(unittest.TestCase):
    def test_brand_constants(self):
        self.assertEqual(brand.APP_NAME, "BootFN")
        self.assertEqual(brand.APP_ID, "bootfn-gui")
        self.assertEqual(brand.TAGLINE, "Boot Faster Now")
        self.assertEqual(brand.CONFIG_DIR_NAME, "bootfn-gui")

    def test_migrate_legacy_config_copies_without_deleting_or_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = os.path.join(tmp, ".config")
            legacy = os.path.join(base, "pardus-boot-analyzer")
            os.makedirs(os.path.join(legacy, "profiles"))
            os.makedirs(os.path.join(legacy, "backups"))
            with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                json.dump({"lang": "en"}, f)
            with open(os.path.join(legacy, "profiles", "mine.json"), "w", encoding="utf-8") as f:
                json.dump({"name": "Mine", "services": {}}, f)
            with open(os.path.join(legacy, "backups", "backup_1.json"), "w", encoding="utf-8") as f:
                json.dump({"name": "b", "services": {}}, f)
            old_profiles = os.path.join(base, "boot-manager-profiles")
            os.makedirs(old_profiles)
            with open(os.path.join(old_profiles, "old.json"), "w", encoding="utf-8") as f:
                json.dump({"name": "Old", "services": {}}, f)

            new = os.path.join(base, "bootfn-gui")
            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            with mock.patch.dict(os.environ, env):
                copied = brand.migrate_legacy_config()
                self.assertEqual(len(copied), 4)
                self.assertEqual(brand.config_dir(), new)
                with open(os.path.join(new, "config.json"), encoding="utf-8") as f:
                    self.assertEqual(json.load(f), {"lang": "en"})
                self.assertTrue(os.path.exists(os.path.join(new, "profiles", "mine.json")))
                self.assertTrue(os.path.exists(os.path.join(new, "profiles", "old.json")))
                self.assertTrue(os.path.exists(os.path.join(new, "backups", "backup_1.json")))
                # legacy files are still there
                self.assertTrue(os.path.exists(os.path.join(legacy, "config.json")))
                self.assertTrue(os.path.exists(os.path.join(old_profiles, "old.json")))

                # existing new files are never overwritten; migration is idempotent
                with open(os.path.join(new, "config.json"), "w", encoding="utf-8") as f:
                    json.dump({"lang": "tr"}, f)
                self.assertEqual(brand.migrate_legacy_config(), [])
                with open(os.path.join(new, "config.json"), encoding="utf-8") as f:
                    self.assertEqual(json.load(f), {"lang": "tr"})

    def test_xdg_config_home_is_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": "/nonexistent-home", "XDG_CONFIG_HOME": tmp}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(brand.config_dir(), os.path.join(tmp, "bootfn-gui"))
                self.assertEqual(
                    brand.config_path("backups"),
                    os.path.join(tmp, "bootfn-gui", "backups"),
                )


if __name__ == "__main__":
    unittest.main()
