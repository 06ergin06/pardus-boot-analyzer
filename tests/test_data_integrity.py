"""Regression checks on the bundled service/profile data."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def load(name):
    with open(os.path.join(ROOT, "src", name), encoding="utf-8") as f:
        return json.load(f)


class DataIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.services = load("services_data.json")
        cls.profiles = load("profiles_data.json")

    def test_safe_to_disable_list_excludes_critical_and_required(self):
        safe = set(self.profiles.get("safe_to_disable_services", []))
        self.assertTrue(safe)
        protected = {
            name for name, info in self.services.items()
            if info.get("critical") or info.get("required")
        }
        self.assertEqual(safe & protected, set())
        self.assertTrue(safe <= set(self.services))
        for name in safe:
            self.assertTrue(self.services[name].get("safe_to_disable"), name)

    def test_builtin_profiles_do_not_disable_critical_or_required_services(self):
        protected = {
            name for name, info in self.services.items()
            if info.get("critical") or info.get("required")
        }
        self.assertTrue(protected)
        for profile_id, profile in self.profiles.get("profiles", {}).items():
            for svc, action in profile.get("services", {}).items():
                self.assertIn(action, ("enable", "disable"), f"{profile_id}:{svc}")
                self.assertIn(svc, self.services, f"{profile_id}:{svc}")
                if action != "disable":
                    continue
                info = self.services[svc]
                self.assertFalse(info.get("critical"), f"{profile_id} disables critical {svc}")
                self.assertFalse(info.get("required"), f"{profile_id} disables required {svc}")

    def test_services_data_entries_have_required_translation_fields(self):
        self.assertTrue(self.services)
        for name, info in self.services.items():
            for field in ("description_tr", "description_en", "suggestion_tr", "suggestion_en"):
                self.assertTrue(isinstance(info.get(field), str) and info[field].strip(),
                                f"{name} missing {field}")


if __name__ == "__main__":
    unittest.main()
