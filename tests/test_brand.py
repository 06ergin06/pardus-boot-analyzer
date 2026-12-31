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

    def test_relative_xdg_config_home_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "XDG_CONFIG_HOME": "relative/cfg"}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(
                    brand.config_dir(), os.path.join(tmp, ".config", "bootfn-gui")
                )

    def test_legacy_home_config_is_migrated_when_xdg_config_home_is_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            os.makedirs(legacy)
            with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                json.dump({"lang": "en"}, f)
            xdg = os.path.join(tmp, "xdg")
            env = {"HOME": tmp, "XDG_CONFIG_HOME": xdg}
            with mock.patch.dict(os.environ, env):
                copied = brand.migrate_legacy_config()
                self.assertEqual(len(copied), 1)
                target = os.path.join(xdg, "bootfn-gui", "config.json")
                with open(target, encoding="utf-8") as f:
                    self.assertEqual(json.load(f), {"lang": "en"})
                # Old file stays in place
                self.assertTrue(os.path.exists(os.path.join(legacy, "config.json")))

    def test_migration_continues_after_one_failing_file(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            os.makedirs(legacy)
            for name in ("bad.json", "good.json"):
                with open(os.path.join(legacy, name), "w", encoding="utf-8") as f:
                    f.write("{}")
            real_copy = shutil.copy2

            def fake_copy(src, dst):
                if os.path.basename(src) == "bad.json":
                    raise OSError("simulated read error")
                return real_copy(src, dst)

            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            with mock.patch.dict(os.environ, env):
                with mock.patch("src.brand.shutil.copy2", side_effect=fake_copy):
                    with self.assertLogs("src.brand", level="WARNING") as logs:
                        copied = brand.migrate_legacy_config()
                self.assertIn("simulated read error", "\n".join(logs.output))
                self.assertEqual(len(copied), 1)
                new = os.path.join(tmp, ".config", "bootfn-gui")
                self.assertFalse(os.path.exists(os.path.join(new, "bad.json")))
                self.assertTrue(os.path.exists(os.path.join(new, "good.json")))

    def test_failed_copy_leaves_no_partial_file(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            os.makedirs(legacy)
            with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                f.write('{"lang": "tr"}')
            real_copy = shutil.copy2

            def partial_copy(src, dst):
                with open(dst, "w", encoding="utf-8") as f:
                    f.write('{"lang":')
                raise OSError("disk full")

            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            with mock.patch.dict(os.environ, env):
                with mock.patch("src.brand.shutil.copy2", side_effect=partial_copy):
                    with self.assertLogs("src.brand", level="WARNING") as logs:
                        copied = brand.migrate_legacy_config()
                self.assertIn("disk full", "\n".join(logs.output))
                self.assertEqual(copied, [])
                new = os.path.join(tmp, ".config", "bootfn-gui")
                self.assertFalse(os.path.exists(os.path.join(new, "config.json")))
                self.assertEqual(
                    [n for n in os.listdir(new) if n.startswith(".tmp")]
                    if os.path.isdir(new) else [],
                    [],
                )
                # A later run can still copy the file successfully
                with mock.patch("src.brand.shutil.copy2", side_effect=real_copy):
                    copied = brand.migrate_legacy_config()
                self.assertEqual(len(copied), 1)
                with open(os.path.join(new, "config.json"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), '{"lang": "tr"}')

    def test_dangling_symlink_at_destination_is_left_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            os.makedirs(legacy)
            with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                f.write('{"lang": "en"}')
            new = os.path.join(tmp, ".config", "bootfn-gui")
            os.makedirs(new)
            outside = os.path.join(tmp, "outside.json")
            os.symlink(outside, os.path.join(new, "config.json"))
            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            with mock.patch.dict(os.environ, env):
                copied = brand.migrate_legacy_config()
            self.assertEqual(copied, [])
            self.assertFalse(os.path.exists(outside))
            self.assertTrue(os.path.islink(os.path.join(new, "config.json")))


if __name__ == "__main__":
    unittest.main()
