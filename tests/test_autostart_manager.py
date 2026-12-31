"""Tests for autostart desktop-entry parsing and safe updates."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.autostart_manager import AutostartManager
from src import locale_mgr


class AutostartParseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.manager = AutostartManager(None)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_only_desktop_entry_group_is_parsed(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Type=Application
Name=Main App
Exec=/usr/bin/main %U
Icon=main

[Desktop Action new-window]
Name=New Window
Exec=/usr/bin/main --new-window
""")
        info = self.manager.parse_desktop_file(path)
        self.assertEqual(info["name"], "Main App")
        self.assertEqual(info["exec"], "/usr/bin/main %U")
        self.assertEqual(info["icon"], "main")
        self.assertTrue(info["enabled"])

    def test_localized_name_follows_app_language(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Name=Test
Name[tr]=Deneme
Name[en]=Test EN
Exec=test
""")
        with mock.patch.object(locale_mgr, "LANG", "tr"):
            self.assertEqual(self.manager.parse_desktop_file(path)["name"], "Deneme")
        with mock.patch.object(locale_mgr, "LANG", "en"):
            self.assertEqual(self.manager.parse_desktop_file(path)["name"], "Test EN")

    def test_country_localized_name_falls_back_to_base_language(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Name=Base
Name[tr_TR]=TrTRName
Exec=test
""")
        with mock.patch.object(locale_mgr, "LANG", "tr"):
            self.assertEqual(self.manager.parse_desktop_file(path)["name"], "TrTRName")

    def test_locale_with_encoding_or_modifier_is_normalized(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Name=Base
Name[tr]=TrName
Exec=test
""")
        with mock.patch.object(locale_mgr, "LANG", "tr.UTF-8"):
            self.assertEqual(self.manager.parse_desktop_file(path)["name"], "TrName")

    def test_exact_country_name_wins_over_base_language(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Name=Base
Name[tr]=TrName
Name[tr_TR]=TrTRName
Exec=test
""")
        with mock.patch.object(locale_mgr, "LANG", "tr_TR"):
            self.assertEqual(self.manager.parse_desktop_file(path)["name"], "TrTRName")

    def test_flags_are_parsed(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Type=Application
Name=Hidden
Exec=hidden
NoDisplay=true
Hidden=true
OnlyShowIn=GNOME;KDE;
NotShowIn=XFCE;
TryExec=missing-binary-xyz
X-GNOME-Autostart-enabled=false
X-GNOME-Autostart-Delay=7
""")
        info = self.manager.parse_desktop_file(path)
        self.assertTrue(info["no_display"])
        self.assertTrue(info["hidden"])
        self.assertEqual(info["only_show_in"], ["GNOME", "KDE"])
        self.assertEqual(info["not_show_in"], ["XFCE"])
        self.assertEqual(info["try_exec"], "missing-binary-xyz")
        self.assertFalse(info["enabled"])
        self.assertEqual(info["delay"], 7)

    def test_legacy_sleep_wrapper_is_understood(self):
        path = self.write("app.desktop", """\
[Desktop Entry]
Name=Legacy
Exec=sh -c "sleep 5 && /usr/bin/app --flag"
""")
        info = self.manager.parse_desktop_file(path)
        self.assertEqual(info["exec"], "/usr/bin/app --flag")
        self.assertEqual(info["delay"], 5)


class AutostartWriteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.manager = AutostartManager(None)
        self.patcher = mock.patch.dict(os.environ, {
            "HOME": self.dir, "XDG_CONFIG_HOME": "", "XDG_DATA_HOME": "",
        })
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_toggle_preserves_unknown_keys_comments_and_action_groups(self):
        path = os.path.join(self.dir, "app.desktop")
        original = """\
# user comment
[Desktop Entry]
Type=Application
Name=Test
Name[tr]=Deneme
Exec=/usr/bin/foo --bar
Icon=foo
OnlyShowIn=GNOME;
X-Custom-Key=value

[Desktop Action new]
Name=New
Exec=/usr/bin/foo --new
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(original)
        self.manager.toggle_autostart_entry(path, False)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("# user comment", content)
        self.assertIn("Name[tr]=Deneme", content)
        self.assertIn("OnlyShowIn=GNOME;", content)
        self.assertIn("X-Custom-Key=value", content)
        self.assertIn("Exec=/usr/bin/foo --bar", content)
        self.assertIn("[Desktop Action new]", content)
        self.assertIn("Exec=/usr/bin/foo --new", content)
        self.assertIn("X-GNOME-Autostart-enabled=false", content)

    def test_toggle_normalizes_legacy_delay_and_keeps_delay(self):
        path = os.path.join(self.dir, "legacy.desktop")
        with open(path, "w", encoding="utf-8") as f:
            f.write("""\
[Desktop Entry]
Name=Legacy
Exec=sh -c "sleep 5 && /usr/bin/app"
Icon=app
""")
        self.manager.toggle_autostart_entry(path, False)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Exec=/usr/bin/app", content)
        self.assertNotIn("sh -c", content)
        self.assertIn("X-GNOME-Autostart-Delay=5", content)
        self.assertIn("X-GNOME-Autostart-enabled=false", content)
        info = self.manager.parse_desktop_file(path)
        self.assertEqual(info["delay"], 5)
        self.assertEqual(info["exec"], "/usr/bin/app")

    def test_toggle_normalizes_legacy_delay_with_zero_x_gnome_delay(self):
        path = os.path.join(self.dir, "legacy0.desktop")
        with open(path, "w", encoding="utf-8") as f:
            f.write("""\
[Desktop Entry]
Name=Legacy
Exec=sh -c "sleep 5 && /usr/bin/app"
X-GNOME-Autostart-Delay=0
""")
        self.manager.toggle_autostart_entry(path, False)
        info = self.manager.parse_desktop_file(path)
        self.assertEqual(info["delay"], 5)
        self.assertEqual(info["exec"], "/usr/bin/app")

    def test_hidden_autostart_entry_listed_disabled_and_unhidden_on_enable(self):
        autostart_dir = os.path.join(self.dir, ".config/autostart")
        os.makedirs(autostart_dir)
        path = os.path.join(autostart_dir, "hidden.desktop")
        with open(path, "w", encoding="utf-8") as f:
            f.write("""\
[Desktop Entry]
Name=Hidden App
Exec=/usr/bin/hidden
Hidden=true
X-GNOME-Autostart-enabled=true
""")
        entries = self.manager.get_autostart_entries()
        self.assertEqual(len(entries), 1)
        self.assertFalse(entries[0]["enabled"])
        self.manager.toggle_autostart_entry(path, True)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertNotIn("Hidden=true", content)
        self.assertIn("X-GNOME-Autostart-enabled=true", content)
        self.assertTrue(self.manager.parse_desktop_file(path)["enabled"])

    def test_crlf_and_symlink_are_preserved(self):
        real = os.path.join(self.dir, "real.desktop")
        with open(real, "wb") as f:
            f.write(b"[Desktop Entry]\r\nName=App\r\nExec=/usr/bin/app\r\n")
        link = os.path.join(self.dir, "link.desktop")
        os.symlink(real, link)
        self.manager.toggle_autostart_entry(link, False)
        self.assertTrue(os.path.islink(link))
        with open(real, "rb") as f:
            content = f.read()
        self.assertIn(b"\r\n", content)
        self.assertIn(b"X-GNOME-Autostart-enabled=false\r\n", content)

    def test_update_delay_sets_and_removes_key_only(self):
        path = os.path.join(self.dir, "app.desktop")
        with open(path, "w", encoding="utf-8") as f:
            f.write("""\
[Desktop Entry]
Name=App
Exec=/usr/bin/app
OnlyShowIn=GNOME;
""")
        self.manager.update_autostart_delay(path, 12)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("X-GNOME-Autostart-Delay=12", content)
        self.assertIn("OnlyShowIn=GNOME;", content)
        self.assertIn("Exec=/usr/bin/app", content)
        self.manager.update_autostart_delay(path, 0)
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertNotIn("X-GNOME-Autostart-Delay", content)
        self.assertIn("OnlyShowIn=GNOME;", content)
        self.assertIn("Exec=/usr/bin/app", content)

    def test_add_entry_uses_only_gnome_delay_key(self):
        path = self.manager.add_autostart_entry(
            "My App!", "/usr/bin/myapp --flag", comment="c", delay=3
        )
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.assertIn("Exec=/usr/bin/myapp --flag", content)
        self.assertNotIn("sh -c", content)
        self.assertIn("X-GNOME-Autostart-Delay=3", content)
        self.assertTrue(os.path.basename(path).endswith(".desktop"))

    def test_add_entry_punctuation_only_name_gets_fallback(self):
        path = self.manager.add_autostart_entry("!!!", "/usr/bin/app")
        self.assertEqual(os.path.basename(path), "autostart.desktop")

    def test_newline_injection_rejected(self):
        with self.assertRaises(ValueError):
            self.manager.add_autostart_entry("App", "/usr/bin/app\nExec=/bin/sh")


class InstalledAppsTest(unittest.TestCase):
    def test_hidden_entries_are_skipped_and_xdg_dirs_scanned(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            user_dir = os.path.join(home, ".local/share/applications")
            sys_dir = os.path.join(tmp, "sysdir/applications")
            os.makedirs(user_dir)
            os.makedirs(sys_dir)

            def write(folder, name, body):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write(body)

            write(user_dir, "a.desktop", "[Desktop Entry]\nType=Application\nName=User App\nExec=userapp\n")
            write(sys_dir, "a.desktop", "[Desktop Entry]\nType=Application\nName=System Override\nExec=sysapp\n")
            write(sys_dir, "hidden.desktop", "[Desktop Entry]\nType=Application\nName=Hidden\nExec=hidden\nNoDisplay=true\n")
            write(sys_dir, "action.desktop", "[Desktop Entry]\nType=Application\nName=Action App\nExec=app %U\n\n[Desktop Action x]\nName=X\nExec=wrong\n")
            env = {
                "HOME": home,
                "XDG_CONFIG_HOME": "",
                "XDG_DATA_HOME": "",
                "XDG_DATA_DIRS": os.path.join(tmp, "sysdir"),
                "XDG_CURRENT_DESKTOP": "GNOME",
            }
            with mock.patch.dict(os.environ, env):
                apps = AutostartManager(None).get_installed_applications()
            names = {a["name"]: a["exec"] for a in apps}
            self.assertIn("User App", names)
            self.assertNotIn("System Override", names)
            self.assertNotIn("Hidden", names)
            self.assertEqual(names["Action App"], "app %U")

    def test_xdg_data_home_and_empty_xdg_data_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_home = os.path.join(tmp, "xdgdata")
            os.makedirs(os.path.join(data_home, "applications"))
            with open(os.path.join(data_home, "applications", "custom.desktop"), "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=CustomXDG\nExec=custom\n")
            legacy_dir = os.path.join(tmp, "home", ".local", "share", "applications")
            os.makedirs(legacy_dir)
            with open(os.path.join(legacy_dir, "legacy.desktop"), "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=LegacyUserApp\nExec=legacy\n")
            env = {"HOME": os.path.join(tmp, "home"), "XDG_DATA_HOME": data_home,
                   "XDG_DATA_DIRS": "", "XDG_CURRENT_DESKTOP": "GNOME"}
            with mock.patch.dict(os.environ, env):
                apps = AutostartManager(None).get_installed_applications()
            self.assertIn("CustomXDG", [a["name"] for a in apps])
            self.assertIn("LegacyUserApp", [a["name"] for a in apps])
            self.assertTrue(any(d == "/usr/share/applications"
                                for d in AutostartManager(None)._application_dirs()))

    def test_relative_xdg_data_home_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            apps = os.path.join(home, ".local", "share", "applications")
            os.makedirs(apps)
            with open(os.path.join(apps, "local.desktop"), "w", encoding="utf-8") as f:
                f.write("[Desktop Entry]\nType=Application\nName=Local App\nExec=local\n")
            env = {"HOME": home, "XDG_DATA_HOME": "relative/data", "XDG_DATA_DIRS": ""}
            with mock.patch.dict(os.environ, env):
                names = [a["name"] for a in AutostartManager(None).get_installed_applications()]
            self.assertIn("Local App", names)

    def test_relative_xdg_data_dirs_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "HOME": tmp,
                "XDG_DATA_HOME": "",
                "XDG_DATA_DIRS": "relative/share:/usr/share",
            }
            with mock.patch.dict(os.environ, env):
                dirs = AutostartManager(None)._application_dirs()
            self.assertTrue(all(os.path.isabs(d) for d in dirs), dirs)
            self.assertNotIn(os.path.abspath("relative/share/applications"), dirs)
            self.assertIn("/usr/share/applications", dirs)

    def test_only_show_in_is_filtered_when_desktop_is_unknown(self):
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": ""}, clear=False):
            os.environ.pop("XDG_CURRENT_DESKTOP", None)
            manager = AutostartManager(None)
            self.assertFalse(manager._desktop_allowed({"only_show_in": ["KDE"]}))
            self.assertTrue(manager._desktop_allowed({"not_show_in": ["KDE"]}))


if __name__ == "__main__":
    unittest.main()
