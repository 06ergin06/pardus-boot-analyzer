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

    def test_should_show_tutorial_defaults_true_and_can_be_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            with mock.patch.dict(os.environ, env):
                self.assertTrue(brand.should_show_tutorial())
                path = brand.config_file()
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump({"lang": "tr", "other": 1}, f)
                brand.update_config(show_tutorial=False)
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                self.assertEqual(data, {"lang": "tr", "other": 1, "show_tutorial": False})
                self.assertFalse(brand.should_show_tutorial())
                self.assertEqual(os.listdir(os.path.dirname(path)), ["config.json"])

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

    def test_legacy_sources_include_xdg_config_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            home_legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            xdg = os.path.join(tmp, "xdg")
            xdg_legacy = os.path.join(xdg, "pardus-boot-analyzer", "profiles")
            os.makedirs(home_legacy)
            os.makedirs(xdg_legacy)
            with open(os.path.join(home_legacy, "config.json"), "w", encoding="utf-8") as f:
                json.dump({"lang": "tr"}, f)
            with open(os.path.join(xdg_legacy, "x.json"), "w", encoding="utf-8") as f:
                json.dump({"name": "X", "services": {}}, f)
            env = {"HOME": tmp, "XDG_CONFIG_HOME": xdg}
            with mock.patch.dict(os.environ, env):
                copied = brand.migrate_legacy_config()
                self.assertEqual(len(copied), 2)
                new = os.path.join(xdg, "bootfn-gui")
                self.assertTrue(os.path.exists(os.path.join(new, "config.json")))
                self.assertTrue(os.path.exists(os.path.join(new, "profiles", "x.json")))
                self.assertTrue(os.path.exists(os.path.join(home_legacy, "config.json")))

    def test_legacy_bases_are_deduplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"HOME": tmp, "XDG_CONFIG_HOME": os.path.join(tmp, ".config")}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(brand.legacy_config_dirs(), [os.path.join(tmp, ".config", "pardus-boot-analyzer")])

    def test_falls_back_to_replace_when_hardlink_is_unsupported(self):
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            os.makedirs(legacy)
            with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                f.write('{"lang": "en"}')
            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            with mock.patch.dict(os.environ, env):
                with mock.patch("src.brand.os.link", side_effect=OSError("no hardlinks")):
                    copied = brand.migrate_legacy_config()
                self.assertEqual(len(copied), 1)
                new = os.path.join(tmp, ".config", "bootfn-gui")
                with open(os.path.join(new, "config.json"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), '{"lang": "en"}')
                # Existing destination must not be overwritten on the fallback path either
                with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                    f.write('{"lang": "tr"}')
                with mock.patch("src.brand.os.link", side_effect=OSError("no hardlinks")):
                    self.assertEqual(brand.migrate_legacy_config(), [])
                with open(os.path.join(new, "config.json"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), '{"lang": "en"}')

    def test_link_race_does_not_overwrite_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            new = os.path.join(tmp, ".config", "bootfn-gui")
            os.makedirs(legacy)
            os.makedirs(new)
            with open(os.path.join(legacy, "config.json"), "w", encoding="utf-8") as f:
                f.write('{"lang": "en"}')
            with open(os.path.join(new, "config.json"), "w", encoding="utf-8") as f:
                f.write('{"lang": "tr"}')
            env = {"HOME": tmp, "XDG_CONFIG_HOME": ""}
            real_lexists = os.path.lexists
            calls = {"n": 0}

            def first_check_lies(path):
                # Pretend the destination is absent once, then let os.link report the race.
                if path.endswith("bootfn-gui/config.json") and calls["n"] == 0:
                    calls["n"] += 1
                    return False
                return real_lexists(path)

            with mock.patch.dict(os.environ, env):
                with mock.patch("src.brand.os.path.lexists", side_effect=first_check_lies):
                    with mock.patch("src.brand.os.link", side_effect=FileExistsError):
                        copied = brand.migrate_legacy_config()
                self.assertEqual(copied, [])
                with open(os.path.join(new, "config.json"), encoding="utf-8") as f:
                    self.assertEqual(f.read(), '{"lang": "tr"}')

    def test_listdir_error_on_one_legacy_source_does_not_stop_others(self):
        with tempfile.TemporaryDirectory() as tmp:
            home_legacy = os.path.join(tmp, ".config", "pardus-boot-analyzer")
            xdg = os.path.join(tmp, "xdg")
            xdg_legacy = os.path.join(xdg, "pardus-boot-analyzer")
            os.makedirs(home_legacy)
            os.makedirs(xdg_legacy)
            with open(os.path.join(xdg_legacy, "config.json"), "w", encoding="utf-8") as f:
                f.write('{"lang": "en"}')
            env = {"HOME": tmp, "XDG_CONFIG_HOME": xdg}
            real_listdir = os.listdir

            def listdir(path):
                if path == home_legacy:
                    raise PermissionError("denied")
                return real_listdir(path)

            with mock.patch.dict(os.environ, env):
                with mock.patch("src.brand.os.listdir", side_effect=listdir):
                    with self.assertLogs("src.brand", level="WARNING") as logs:
                        copied = brand.migrate_legacy_config()
                self.assertIn("denied", "\n".join(logs.output))
                self.assertEqual(len(copied), 1)
                self.assertTrue(os.path.exists(os.path.join(xdg, "bootfn-gui", "config.json")))


if __name__ == "__main__":
    unittest.main()
