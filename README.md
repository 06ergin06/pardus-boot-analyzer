<p align="center">
  <img src="bootfn-gui.svg" width="128" height="128" alt="BootFN Logo">
</p>

# BootFN

**Boot Faster Now**

[Türkçe Sürüm (Turkish Version)](README_TR.md)

BootFN is a desktop application that analyzes your system's boot time and helps you optimize unnecessary services and applications that run at startup.

### About the Project
BootFN was originally developed as **Pardus Boot Analyzer** for the 2026 TEKNOFEST Pardus Bug Catching and Suggestion Competition (Development Category) by an independent developer.

### Developer
* [**İbrahim Hakkı Ergin**](https://github.com/06ergin06)

### Screenshots

| Page | Light Mode | Dark Mode |
| :---: | :---: | :---: |
| **Dashboard** | ![Dashboard Light](screenshots/shared/l1.png) | ![Dashboard Dark](screenshots/shared/d1.png) |
| **Autostart** | ![Autostart Light](screenshots/shared/l2.png) | ![Autostart Dark](screenshots/shared/d2.png) |
| **Services** | ![Services Light](screenshots/shared/l3.png) | ![Services Dark](screenshots/shared/d3.png) |
| **Profiles** | ![Profiles Light](screenshots/shared/l4.png) | ![Profiles Dark](screenshots/shared/d4.png) |

---

## Features

* **Boot Time Analysis:** Graphically displays loading times for firmware, loader, kernel, initrd (early boot), and userspace.
* **Service Optimization (systemd):** Lists boot times of system services and highlights safe services that can be disabled for faster boot.
* **Boot & Current State Separation:** Allows managing service startup configuration (start at boot / do not start) and current runtime state (start now / stop now) independently. Offers dual-action prompt options.
* **Custom Profile Management:** Apply presets like Office, Developer, and Minimum Services, or create and back up your own custom profiles.
* **Startup Applications:** List, add, or remove applications configured to auto-start when the user session begins.
* **PDF Reporting:** Generates a PDF report with the boot phases, the 10 slowest services, and the services you can turn off.
* **Native Log Viewer:** Displays systemd journal logs (journalctl) with automatic administrator privilege prompt when needed.
* **First-Run Tutorial:** A guided tour opens the relevant sections and points at each part of the interface on first launch. It can be hidden with the "Don't show again" option, and its last page asks for a star on GitHub.

## Requirements

The following packages must be installed on your system:

* python3
* python3-gi (PyGObject)
* python3-gi-cairo
* gir1.2-gtk-3.0
* python3-cairo
* librsvg2-common (SVG icon rendering)
* systemd (`systemd-analyze`, `systemctl`, `journalctl`)
* sudo

To install them on Debian/Ubuntu:
```bash
sudo apt install python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-cairo librsvg2-common systemd sudo
```

## Installation and Usage

### Running from Source Code

After cloning the repository, run the application from the project directory:
```bash
python3 main.py
```

### Debian Package (.deb) Installation

* **GUI Installation:** You can double-click the `.deb` file to install it with a graphical package installer.
* **Terminal Installation:**
  ```bash
  sudo dpkg -i bootfn-gui_2.0.0_all.deb
  sudo apt install -f
  ```
  The package declares `Provides`, `Replaces` and `Conflicts` for the old `pardus-boot-analyzer` package, so it can take over an existing installation.

### AppImage Portable Package

To run the application as a standalone AppImage without installation:
```bash
chmod +x BootFN-GUI-x86_64.AppImage
./BootFN-GUI-x86_64.AppImage
```

### Fedora / openSUSE (RPM) Installation

Install the RPM package with your package manager:
```bash
sudo dnf install ./bootfn-gui-2.0.0-1*.noarch.rpm
```
or
```bash
sudo rpm -Uvh ./bootfn-gui-2.0.0-1*.noarch.rpm
```
The spec file is at `packaging/rpm/bootfn-gui.spec`.

### Arch Linux (AUR) Installation

You can install the application on Arch Linux or Arch-based distributions (Manjaro, EndeavourOS, etc.) directly via the AUR:
```bash
yay -S bootfn-gui-git
```
or
```bash
paru -S bootfn-gui-git
```

### Building Debian and AppImage Packages

The native Debian package is built with debhelper from the `debian/` directory:
```bash
sudo apt install debhelper devscripts
dpkg-buildpackage -us -uc -b
# output: ../bootfn-gui_2.0.0_all.deb
```

Quick fallback (works on non-Debian hosts without debhelper):
```bash
./build_deb.sh
```

To build the AppImage:
```bash
./build_appimage.sh
```

To build the RPM package:
```bash
# Fedora / openSUSE
sudo dnf install rpm-build desktop-file-utils appstream
# or openSUSE: sudo zypper install rpm-build desktop-file-utils AppStream

# Debian / Ubuntu
sudo apt install rpm desktop-file-utils appstream

./build_rpm.sh
```
Output: `bootfn-gui-2.0.0-1*.noarch.rpm` (the `%check` step validates the desktop entry and AppStream metadata).

### Configuration and Migration

BootFN stores its settings under `~/.config/bootfn-gui`. On first launch, settings from the previous `~/.config/pardus-boot-analyzer` directory (and custom profiles from `~/.config/boot-manager-profiles`) are **copied** to the new location. The old files are left untouched and are never deleted.

## License
This project is licensed under the [GPL-3.0 License](LICENSE).
