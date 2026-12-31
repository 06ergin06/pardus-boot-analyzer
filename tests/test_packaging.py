"""Consistency tests for packaging metadata and brand assets."""
import configparser
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src import brand


class PackagingConsistencyTest(unittest.TestCase):
    def read(self, relative):
        with open(os.path.join(ROOT, relative), encoding="utf-8") as f:
            return f.read()

    def test_version_matches_all_metadata(self):
        version = self.read("VERSION").strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        changelog_first = self.read("debian/changelog").splitlines()[0]
        match = re.match(r"^bootfn-gui \(([^)]+)\)", changelog_first)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), version)
        aur = self.read("AUR/PKGBUILD")
        self.assertIn(f"pkgver={version}", aur)
        tree = ET.parse(os.path.join(ROOT, "io.github.06ergin06.BootFN.metainfo.xml"))
        releases = tree.getroot().findall("./releases/release")
        self.assertTrue(releases)
        self.assertEqual(releases[0].get("version"), version)

    def test_desktop_matches_brand(self):
        self.assertEqual(brand.APP_ID, "bootfn-gui")
        self.assertTrue(os.path.exists(os.path.join(ROOT, "bootfn-gui.svg")))
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read(os.path.join(ROOT, "bootfn-gui.desktop"), encoding="utf-8")
        entry = parser["Desktop Entry"]
        self.assertEqual(entry["Name"], "BootFN")
        self.assertEqual(entry["Exec"], brand.APP_ID)
        self.assertEqual(entry["Icon"], brand.APP_ID)
        self.assertEqual(entry["Type"], "Application")

    def test_metainfo_is_valid_and_matches_brand(self):
        tree = ET.parse(os.path.join(ROOT, "io.github.06ergin06.BootFN.metainfo.xml"))
        root = tree.getroot()
        self.assertEqual(root.tag, "component")
        self.assertEqual(root.get("type"), "desktop-application")
        self.assertEqual(root.findtext("id"), "io.github.06ergin06.BootFN")
        self.assertEqual(root.findtext("name"), brand.APP_NAME)
        self.assertEqual(
            root.findtext("./launchable[@type='desktop-id']"), "bootfn-gui.desktop"
        )
        self.assertEqual(root.findtext("./provides/binary"), brand.APP_ID)

    def test_debian_control_fields(self):
        control = self.read("debian/control")
        self.assertIn("Source: bootfn-gui", control)
        self.assertIn("Package: bootfn-gui", control)
        self.assertIn("Architecture: all", control)
        for dep in ("python3-gi", "python3-gi-cairo", "gir1.2-gtk-3.0",
                    "python3-cairo", "systemd", "sudo"):
            self.assertIn(dep, control)
        self.assertIn("Provides: pardus-boot-analyzer", control)
        self.assertIn("Replaces: pardus-boot-analyzer", control)
        self.assertIn("Conflicts: pardus-boot-analyzer", control)

    def test_debian_install_sources_exist(self):
        install = self.read("debian/bootfn-gui.install")
        expected_pairs = {
            ("main.py", "usr/share/bootfn-gui"),
            ("VERSION", "usr/share/bootfn-gui"),
            ("src", "usr/share/bootfn-gui"),
            ("ui", "usr/share/bootfn-gui"),
            ("locale", "usr/share/bootfn-gui"),
            ("bootfn-gui.svg", "usr/share/bootfn-gui"),
            ("bootfn-gui.svg", "usr/share/pixmaps"),
            ("bootfn-gui.svg", "usr/share/icons/hicolor/scalable/apps"),
            ("bootfn-gui.desktop", "usr/share/applications"),
            ("io.github.06ergin06.BootFN.metainfo.xml", "usr/share/metainfo"),
        }
        seen = set()
        for line in install.splitlines():
            line = line.strip()
            if not line:
                continue
            source, destination = line.split()
            seen.add((source, destination))
            self.assertTrue(os.path.exists(os.path.join(ROOT, source)), source)
        self.assertEqual(seen, expected_pairs)

    def test_debian_scripts_are_executable(self):
        for path in ("debian/rules", "debian/launcher/bootfn-gui",
                     "debian/bootfn-gui.postinst"):
            full = os.path.join(ROOT, path)
            self.assertTrue(os.path.exists(full), path)
            self.assertTrue(os.access(full, os.X_OK), path)

    def test_scripts_reference_metainfo(self):
        for path in ("build_deb.sh", "build_appimage.sh", "AUR/PKGBUILD"):
            self.assertIn("io.github.06ergin06.BootFN.metainfo.xml", self.read(path), path)

    def test_metainfo_filename_matches_component_id(self):
        tree = ET.parse(os.path.join(ROOT, "io.github.06ergin06.BootFN.metainfo.xml"))
        component_id = tree.getroot().findtext("id")
        self.assertEqual(
            os.path.basename("io.github.06ergin06.BootFN.metainfo.xml"),
            component_id + ".metainfo.xml",
        )
        install = self.read("debian/bootfn-gui.install")
        self.assertIn(
            "io.github.06ergin06.BootFN.metainfo.xml usr/share/metainfo", install
        )

    def test_man_page_version_matches(self):
        version = self.read("VERSION").strip()
        man = self.read("debian/bootfn-gui.1")
        self.assertIn(f'"bootfn-gui {version}"', man)

    def test_metadata_license_is_declared_in_copyright(self):
        self.assertIn("License: CC0-1.0", self.read("debian/copyright"))
        self.assertIn("<metadata_license>CC0-1.0</metadata_license>",
                      self.read("io.github.06ergin06.BootFN.metainfo.xml"))

    def test_appstream_validate_tree_when_available(self):
        import shutil
        import subprocess
        import tempfile
        cli = shutil.which("appstreamcli")
        if not cli:
            self.skipTest("appstreamcli not installed")
        with tempfile.TemporaryDirectory() as tmp:
            meta = os.path.join(tmp, "usr/share/metainfo")
            apps = os.path.join(tmp, "usr/share/applications")
            os.makedirs(meta)
            os.makedirs(apps)
            shutil.copy(os.path.join(ROOT, "io.github.06ergin06.BootFN.metainfo.xml"), meta)
            shutil.copy(os.path.join(ROOT, "bootfn-gui.desktop"), apps)
            result = subprocess.run(
                [cli, "validate-tree", "--no-net", tmp],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_readmes_link_each_other_with_english_primary(self):
        en = self.read("README.md")
        tr = self.read("README_TR.md")
        self.assertIn("# BootFN", en)
        self.assertIn("[Türkçe Sürüm (Turkish Version)](README_TR.md)", en)
        self.assertIn("# BootFN", tr)
        self.assertIn("[English Version](README.md)", tr)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "README_EN.md")))


if __name__ == "__main__":
    unittest.main()
