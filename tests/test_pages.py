"""Lightweight tests for page wiring that does not require a display."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.pages.profiles import ProfilesPage, _write_unique_json
from src.pages.analysis import AnalysisPage


class ProfilesPageWiringTest(unittest.TestCase):
    def test_profiles_page_exposes_load_all(self):
        class DummyController:
            window = None
            manager = object()

            def set_status(self, _text):
                pass

            def _ensure_auth(self):
                return False

            def _calculate_profile_savings(self, _info):
                return 0.0

            def load_all(self):
                return "loaded"

        controller = DummyController()
        page = ProfilesPage(controller)
        self.assertEqual(page.load_all, controller.load_all)
        self.assertEqual(page.load_all(), "loaded")


class UniqueProfileWriteTest(unittest.TestCase):
    def test_writes_unique_files_without_overwriting(self):
        with tempfile.TemporaryDirectory() as directory:
            first = _write_unique_json(directory, "prof", {"v": 1})
            second = _write_unique_json(directory, "prof", {"v": 2})
            self.assertEqual(os.path.basename(first), "prof.json")
            self.assertEqual(os.path.basename(second), "prof-1.json")
            with open(first, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"v": 1})
            with open(second, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"v": 2})
            self.assertEqual(
                [n for n in os.listdir(directory) if n.startswith(".tmp")], []
            )

    def test_existing_file_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = os.path.join(directory, "prof.json")
            with open(existing, "w", encoding="utf-8") as f:
                f.write('{"existing": true}')
            result = _write_unique_json(directory, "prof", {"v": 2})
            self.assertEqual(os.path.basename(result), "prof-1.json")
            with open(existing, encoding="utf-8") as f:
                self.assertEqual(f.read(), '{"existing": true}')

    def test_falls_back_when_hardlinks_are_unsupported(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch("src.pages.profiles.os.link", side_effect=OSError("no hardlinks")):
                result = _write_unique_json(directory, "prof", {"v": 1})
            self.assertEqual(os.path.basename(result), "prof.json")
            with open(result, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"v": 1})


class AnalysisPageErrorTest(unittest.TestCase):
    def test_get_optimizable_services_propagates_errors(self):
        class FailingManager:
            def get_unit_file_states(self):
                raise RuntimeError("systemctl failed")

        class DummyController:
            window = None
            manager = FailingManager()

            def set_status(self, _text):
                pass

            def _ensure_auth(self):
                return False

            def load_all(self):
                pass

            def _format_time(self, value):
                return value

        page = AnalysisPage(DummyController())
        with self.assertRaises(RuntimeError):
            page._get_optimizable_services()

    def test_collect_data_keeps_boot_data_when_optimizable_fails(self):
        class PartialManager:
            def get_total_boot_time(self):
                return "10.0s", ""

            def get_system_info(self):
                return {"os": "Linux", "kernel": "6", "ram": "8 GB", "uptime": "1"}

        class DummyController:
            window = None
            manager = PartialManager()

            def set_status(self, _text):
                pass

            def _ensure_auth(self):
                return False

            def load_all(self):
                pass

            def _format_time(self, value):
                return value

        page = AnalysisPage(DummyController())

        def failing():
            raise RuntimeError("systemctl failed")

        page._get_optimizable_services = failing
        data = page._collect_data()
        self.assertEqual(data["total_time"], "10.0s")
        self.assertEqual(data["optimizable_services"], [])
        self.assertEqual(data["total_savings_sec"], 0.0)
        self.assertIn("systemctl failed", data["optimizable_error"])


if __name__ == "__main__":
    unittest.main()
