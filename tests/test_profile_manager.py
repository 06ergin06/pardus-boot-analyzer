"""Tests for the profile/backup manager."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.profile_manager import ProfileManager


class FakeSystemManager:
    def __init__(self, unit_states=None, active=None):
        self.unit_states = unit_states or {}
        self.active = active or {}
        self.commands = []
        self.cleared = 0

    def clear_cache(self):
        self.cleared += 1

    def get_unit_file_states(self):
        return dict(self.unit_states)

    def get_services(self):
        return [{"name": name, "active": state} for name, state in self.active.items()]

    def run_root_command(self, args):
        self.commands.append(list(args))
        return True, ""


class ProfileApplyTest(unittest.TestCase):
    def test_profile_apply_only_changes_boot_config(self):
        fake = FakeSystemManager(
            {"a.service": "enabled", "b.service": "disabled"},
            {"a.service": "active", "b.service": "inactive"},
        )
        ok, _ = ProfileManager(fake).apply_profile_batch(["b.service"], ["a.service"])
        self.assertTrue(ok)
        self.assertEqual(
            [(c[-3], c[-1]) for c in fake.commands],
            [("enable", "b.service"), ("disable", "a.service")],
        )

    def test_quick_optimize_stops_disabled_active_units(self):
        fake = FakeSystemManager(
            {"a.service": "enabled"},
            {"a.service": "active"},
        )
        ok, _ = ProfileManager(fake).apply_profile_batch(
            [], ["a.service"], stop_disabled=True
        )
        self.assertTrue(ok)
        self.assertEqual(
            [(c[-3], c[-1]) for c in fake.commands],
            [("disable", "a.service"), ("stop", "a.service")],
        )

    def test_static_and_masked_units_are_not_touched_by_profiles(self):
        fake = FakeSystemManager(
            {"s.service": "static", "m.service": "masked", "d.service": "disabled"},
            {"s.service": "active", "m.service": "inactive", "d.service": "inactive"},
        )
        ok, _ = ProfileManager(fake).apply_profile_batch(
            ["s.service", "m.service", "d.service"], ["s.service", "m.service"]
        )
        self.assertTrue(ok)
        self.assertEqual(
            [(c[-3], c[-1]) for c in fake.commands],
            [("enable", "d.service")],
        )


class BackupTest(unittest.TestCase):
    def make_manager(self, states, active):
        fake = FakeSystemManager(states, active)
        return fake, ProfileManager(fake)

    def test_create_backup_stores_state_active_and_unique_names(self):
        fake, manager = self.make_manager(
            {"a.service": "enabled"}, {"a.service": "active"}
        )
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"HOME": home}):
                ok1, path1 = manager.create_backup()
                ok2, path2 = manager.create_backup()
                self.assertTrue(ok1 and ok2)
                self.assertNotEqual(path1, path2)
                with open(path1, encoding="utf-8") as f:
                    data = json.load(f)
                self.assertEqual(data["services"], {"a.service": "enabled"})
                self.assertEqual(data["active"], {"a.service": "active"})

    def test_get_backups_skips_malformed_files(self):
        _, manager = self.make_manager({}, {})
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"HOME": home}):
                bdir = manager._backup_dir()
                os.makedirs(bdir)
                with open(os.path.join(bdir, "backup_bad.json"), "w", encoding="utf-8") as f:
                    json.dump({"name": "only name"}, f)
                with open(os.path.join(bdir, "backup_good.json"), "w", encoding="utf-8") as f:
                    json.dump({"timestamp": "t", "name": "ok", "services": {}}, f)
                backups = manager.get_backups()
                self.assertEqual([b["name"] for b in backups], ["ok"])

    def test_restore_backup_applies_boot_config_and_active_state(self):
        fake, manager = self.make_manager(
            {"a.service": "enabled", "b.service": "disabled", "c.service": "enabled"},
            {"a.service": "inactive", "b.service": "inactive", "c.service": "inactive"},
        )
        backup = {
            "services": {
                "a.service": "enabled",
                "b.service": "enabled",
                "c.service": "masked",
            },
            "active": {
                "a.service": "active",
                "b.service": "active",
                "c.service": "inactive",
            },
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(backup, f)
            path = f.name
        try:
            ok, msg = manager.restore_backup(path)
        finally:
            os.unlink(path)
        self.assertTrue(ok, msg)
        self.assertEqual(
            [(c[-3], c[-1]) for c in fake.commands],
            [
                ("enable", "b.service"),
                ("disable", "c.service"),
                ("mask", "c.service"),
                ("start", "a.service"),
                ("start", "b.service"),
            ],
        )

    def test_restore_old_backup_without_active_field(self):
        fake, manager = self.make_manager(
            {"a.service": "disabled"}, {"a.service": "active"}
        )
        backup = {"services": {"a.service": "enabled"}}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(backup, f)
            path = f.name
        try:
            ok, _ = manager.restore_backup(path)
        finally:
            os.unlink(path)
        self.assertTrue(ok)
        self.assertEqual(
            [(c[-3], c[-1]) for c in fake.commands],
            [("enable", "a.service")],
        )

    def test_restore_already_matching(self):
        fake, manager = self.make_manager(
            {"a.service": "enabled"}, {"a.service": "active"}
        )
        backup = {
            "services": {"a.service": "enabled"},
            "active": {"a.service": "active"},
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(backup, f)
            path = f.name
        try:
            ok, msg = manager.restore_backup(path)
        finally:
            os.unlink(path)
        self.assertTrue(ok)
        self.assertEqual(fake.commands, [])


if __name__ == "__main__":
    unittest.main()
