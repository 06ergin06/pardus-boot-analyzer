"""Consistency tests for packaging metadata and brand assets."""
import configparser
import os
import re
import subprocess
import sys
import tempfile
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

    def test_rpm_spec_matches_version_and_brand(self):
        version = self.read("VERSION").strip()
        spec = self.read("packaging/rpm/bootfn-gui.spec")
        self.assertRegex(spec, r"(?m)^Name:\s+bootfn-gui$")
        self.assertRegex(spec, rf"(?m)^Version:\s+{re.escape(version)}$")
        self.assertRegex(spec, r"(?m)^BuildArch:\s+noarch$")
        self.assertRegex(spec, r"(?m)^License:\s+GPL-3\.0-only AND CC0-1\.0$")
        self.assertRegex(spec, r"(?m)^Source0:\s+%\{name\}-%\{version\}\.tar\.gz$")
        for dep in ("python3", "python3-gobject", "python3-cairo", "gtk3",
                    "librsvg2", "systemd", "sudo"):
            self.assertRegex(spec, rf"(?m)^Requires:\s+{re.escape(dep)}$")
        for open_suse_dep in ("BuildRequires:  AppStream", "python3-gobject-cairo",
                               "gdk-pixbuf-loader-rsvg"):
            self.assertIn(open_suse_dep, spec)
        self.assertIn("%if 0%{?suse_version}", spec)
        self.assertIn("desktop-file-validate bootfn-gui.desktop", spec)
        self.assertIn("appstreamcli validate --no-net io.github.06ergin06.BootFN.metainfo.xml", spec)
        self.assertIn("%{_bindir}/bootfn-gui", spec)
        self.assertIn("%{_datadir}/metainfo/io.github.06ergin06.BootFN.metainfo.xml", spec)
        self.assertIn("%changelog", spec)

    def test_rpm_build_script_and_ci_wiring(self):
        script = os.path.join(ROOT, "build_rpm.sh")
        self.assertTrue(os.path.exists(script))
        self.assertTrue(os.access(script, os.X_OK))
        source = self.read("build_rpm.sh")
        self.assertIn("set -euo pipefail", source)
        self.assertIn("rpmbuild", source)
        self.assertIn("packaging/rpm/${PKG_NAME}.spec", source)
        self.assertIn("Version mismatch", source)
        self.assertIn("desktop-file-validate", source)
        self.assertIn("appstreamcli", source)
        self.assertIn("--nodeps", source)
        self.assertIn("*.rpm", self.read(".gitignore"))
        workflow = self.read(".github/workflows/release.yml")
        self.assertIn("./build_rpm.sh", workflow)
        self.assertIn("*.rpm", workflow)
        self.assertIn("rpmlint -r packaging/rpm/bootfn-gui.rpmlintrc bootfn-gui-*.noarch.rpm", workflow)
        self.assertNotIn("rpmlint bootfn-gui-*.noarch.rpm || true", workflow)
        apt_block = workflow.split("apt-get install -y", 1)[1].split("- name: Run tests", 1)[0]
        self.assertIn("rpmlint \\", apt_block)
        rpmlintrc = self.read("packaging/rpm/bootfn-gui.rpmlintrc")
        self.assertIn('addFilter("explicit-lib-dependency")', rpmlintrc)
        self.assertIn('addFilter("files-duplicate")', rpmlintrc)

    def test_readmes_document_rpm(self):
        version = self.read("VERSION").strip()
        for name in ("README.md", "README_TR.md"):
            text = self.read(name)
            self.assertIn(f"bootfn-gui-{version}-1*.noarch.rpm", text)
            self.assertIn("./build_rpm.sh", text)
            self.assertIn("rpm-build desktop-file-utils appstream", text)
            self.assertIn("rpm desktop-file-utils appstream", text)

    def test_ci_runners_and_test_workflow(self):
        release = self.read(".github/workflows/release.yml")
        self.assertIn("runs-on: ubuntu-24.04", release)
        self.assertNotIn("runs-on: ubuntu-22.04", release)
        test_workflow = self.read(".github/workflows/test.yml")
        self.assertIn("pull_request:", test_workflow)
        self.assertIn("runs-on: ubuntu-24.04", test_workflow)
        self.assertIn("python3 -m unittest discover -s tests -v", test_workflow)
        self.assertIn("python3 -m pyflakes main.py src tests", test_workflow)
        self.assertIn("desktop-file-validate bootfn-gui.desktop", test_workflow)
        self.assertIn("appstreamcli validate --no-net io.github.06ergin06.BootFN.metainfo.xml", test_workflow)
        self.assertIn("- main", test_workflow)
        self.assertIn("- rebrand", test_workflow)

    def test_monospaced_log_css_exists(self):
        self.assertIn(".monospaced-log", self.read("ui/style.css"))

    def test_readmes_link_each_other_with_english_primary(self):
        en = self.read("README.md")
        tr = self.read("README_TR.md")
        self.assertIn("# BootFN", en)
        self.assertIn("[Türkçe Sürüm (Turkish Version)](README_TR.md)", en)
        self.assertIn("# BootFN", tr)
        self.assertIn("[English Version](README.md)", tr)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "README_EN.md")))


class RpmBuildScriptTest(unittest.TestCase):
    def setUp(self):
        import shutil
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        os.makedirs(os.path.join(self.dir, "packaging", "rpm"))
        shutil.copy(os.path.join(ROOT, "build_rpm.sh"), os.path.join(self.dir, "build_rpm.sh"))
        shutil.copy(os.path.join(ROOT, "VERSION"), os.path.join(self.dir, "VERSION"))
        shutil.copy(
            os.path.join(ROOT, "packaging", "rpm", "bootfn-gui.spec"),
            os.path.join(self.dir, "packaging", "rpm", "bootfn-gui.spec"),
        )
        self.fakebin = os.path.join(self.dir, "fakebin")
        os.makedirs(self.fakebin)
        self.args_file = os.path.join(self.dir, "rpmbuild.args")
        fake = os.path.join(self.fakebin, "rpmbuild")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(f"""#!/bin/bash
printf '%s\\n' "$@" > "{self.args_file}"
topdir=""
prev=""
for arg in "$@"; do
  if [ "$prev" = "--define" ]; then
    case "$arg" in _topdir*) topdir="${{arg#_topdir }}" ;; esac
  fi
  prev="$arg"
done
if [ -z "$topdir" ]; then
  echo "no topdir" >&2
  exit 2
fi
mkdir -p "$topdir/RPMS/noarch"
echo "fake rpm" > "$topdir/RPMS/noarch/bootfn-gui-2.0.0-1.noarch.rpm"
""")
        os.chmod(fake, 0o755)
        for tool in ("desktop-file-validate", "appstreamcli"):
            path = os.path.join(self.fakebin, tool)
            with open(path, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nexit 0\n")
            os.chmod(path, 0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, extra_path=True):
        import subprocess
        env = dict(os.environ)
        env["PATH"] = self.fakebin + (os.pathsep + env.get("PATH", "") if extra_path else "")
        return subprocess.run(
            ["/bin/bash", os.path.join(self.dir, "build_rpm.sh")],
            cwd=self.dir, env=env, capture_output=True, text=True, timeout=30,
        )

    def test_builds_with_fake_rpmbuild(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(os.path.exists(
            os.path.join(self.dir, "bootfn-gui-2.0.0-1.noarch.rpm")
        ))
        with open(self.args_file, encoding="utf-8") as f:
            args = f.read().splitlines()
        self.assertIn("--nodeps", args)
        self.assertIn("-bb", args)
        self.assertIn("packaging/rpm/bootfn-gui.spec", args)

    def test_version_mismatch_fails(self):
        spec_path = os.path.join(self.dir, "packaging", "rpm", "bootfn-gui.spec")
        with open(spec_path, encoding="utf-8") as f:
            spec = f.read()
        spec = re.sub(r"(?m)^Version:\s+2\.0\.0$", "Version:        9.9.9", spec)
        with open(spec_path, "w", encoding="utf-8") as f:
            f.write(spec)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Version mismatch", result.stderr)

    def test_missing_rpmbuild_fails_with_message(self):
        os.remove(os.path.join(self.fakebin, "rpmbuild"))
        result = self.run_script(extra_path=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("rpmbuild is required", result.stderr)

    def test_missing_check_tool_fails_with_message(self):
        os.remove(os.path.join(self.fakebin, "appstreamcli"))
        env = dict(os.environ)
        env["PATH"] = self.fakebin
        result = subprocess.run(
            ["/bin/bash", os.path.join(self.dir, "build_rpm.sh")],
            cwd=self.dir, env=env, capture_output=True, text=True, timeout=30,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("appstreamcli is required", result.stderr)


if __name__ == "__main__":
    unittest.main()
