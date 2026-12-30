"""Lightweight tests for page wiring that does not require a display."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.pages.profiles import ProfilesPage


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


if __name__ == "__main__":
    unittest.main()
