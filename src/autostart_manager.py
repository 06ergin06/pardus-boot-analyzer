import os
import re
import shutil
import tempfile

from src import locale_mgr


_LEGACY_DELAY_PATTERNS = (
    re.compile(r'^\s*sh\s+-c\s+"sleep\s+(\d+)\s*&&\s*(.*)"\s*$'),
    re.compile(r"^\s*sh\s+-c\s+'sleep\s+(\d+)\s*&&\s*(.*)'\s*$"),
)


def _split_legacy_delay(exec_value):
    """Return (delay, command) for entries written by old versions."""
    for pattern in _LEGACY_DELAY_PATTERNS:
        match = pattern.match(exec_value or "")
        if match:
            return int(match.group(1)), match.group(2)
    return 0, exec_value


def _parse_list(value):
    return [part.strip() for part in (value or "").split(";") if part.strip()]


class AutostartManager:
    def __init__(self, system_manager):
        self.system_manager = system_manager

    def get_autostart_dir(self):
        path = os.path.expanduser("~/.config/autostart")
        if not os.path.exists(path):
            os.makedirs(path, exist_ok=True)
        return path

    def get_autostart_entries(self):
        autostart_dir = self.get_autostart_dir()
        entries = []
        if not os.path.exists(autostart_dir):
            return entries

        for filename in sorted(os.listdir(autostart_dir)):
            if filename.endswith(".desktop"):
                filepath = os.path.join(autostart_dir, filename)
                entry = self.parse_desktop_file(filepath)
                if not entry["name"]:
                    entry["name"] = os.path.splitext(filename)[0]
                if entry.get("hidden"):
                    entry["enabled"] = False
                entries.append(entry)
        return entries

    def _read_main_group(self, filepath):
        """Return (lines, start, end, newline) for the [Desktop Entry] group."""
        with open(filepath, "r", encoding="utf-8", errors="replace", newline="") as f:
            raw = f.read()
        newline = "\r\n" if "\r\n" in raw else "\n"
        lines = raw.splitlines()
        header = None
        for idx, line in enumerate(lines):
            if line.strip() == "[Desktop Entry]":
                header = idx
                break
        if header is None:
            return lines, 0, len(lines), newline
        end = len(lines)
        for idx in range(header + 1, len(lines)):
            stripped = lines[idx].strip()
            if stripped.startswith("[") and stripped.endswith("]"):
                end = idx
                break
        return lines, header + 1, end, newline

    def _main_group_values(self, filepath):
        lines, start, end, _newline = self._read_main_group(filepath)
        values = {}
        for line in lines[start:end]:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            values[key.strip()] = value
        return values

    def parse_desktop_file(self, filepath):
        info = {
            "name": "",
            "exec": "",
            "comment": "",
            "icon": "system-run",
            "delay": 0,
            "enabled": True,
            "filepath": filepath,
            "type": "",
            "no_display": False,
            "hidden": False,
            "only_show_in": [],
            "not_show_in": [],
            "try_exec": "",
        }
        try:
            values = self._main_group_values(filepath)
        except Exception:
            return info

        localized_names = {}
        for key, value in values.items():
            if key == "Name":
                info["name"] = value
            elif key.startswith("Name[") and key.endswith("]"):
                localized_names[key[5:-1]] = value
            elif key == "Exec":
                info["exec"] = value
            elif key == "Comment":
                info["comment"] = value
            elif key == "Icon":
                info["icon"] = value or "system-run"
            elif key == "Type":
                info["type"] = value
            elif key == "X-GNOME-Autostart-enabled":
                info["enabled"] = value.strip().lower() not in ("false", "0", "no")
            elif key == "X-GNOME-Autostart-Delay":
                try:
                    info["delay"] = max(0, int(value.strip()))
                except ValueError:
                    pass
            elif key == "NoDisplay":
                info["no_display"] = value.strip().lower() == "true"
            elif key == "Hidden":
                info["hidden"] = value.strip().lower() == "true"
            elif key == "OnlyShowIn":
                info["only_show_in"] = _parse_list(value)
            elif key == "NotShowIn":
                info["not_show_in"] = _parse_list(value)
            elif key == "TryExec":
                info["try_exec"] = value.strip()

        if localized_names:
            lang = getattr(locale_mgr, "LANG", "tr") or "tr"
            lang = lang.split(".")[0].split("@")[0]
            base_lang = lang.split("_")[0].lower()
            candidates = [lang]
            if base_lang != lang:
                candidates.append(base_lang)
            candidates.extend(
                sorted(k for k in localized_names
                       if k.split(".")[0].split("@")[0].split("_")[0].lower() == base_lang)
            )
            candidates.append("en")
            seen = set()
            for candidate in candidates:
                if candidate in seen:
                    continue
                seen.add(candidate)
                if candidate in localized_names:
                    info["name"] = localized_names[candidate]
                    break

        legacy_delay, command = _split_legacy_delay(info["exec"])
        if legacy_delay:
            info["delay"] = info["delay"] or legacy_delay
            info["exec"] = command
        return info

    @staticmethod
    def _write_atomic(filepath, text, mode=None):
        target = os.path.realpath(filepath) if os.path.islink(filepath) else filepath
        directory = os.path.dirname(os.path.abspath(target))
        if mode is None:
            try:
                mode = os.stat(target).st_mode & 0o777
            except OSError:
                mode = 0o644
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".desktop", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            os.chmod(tmp_path, mode)
            os.replace(tmp_path, target)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def _update_entry_keys(self, filepath, updates=None, remove=None):
        """Update only the given keys inside [Desktop Entry].

        Comments, blank lines, unknown keys and all other groups
        ([Desktop Action ...] etc.) are preserved.
        """
        updates = dict(updates or {})
        remove = set(remove or ())
        lines, start, end, newline = self._read_main_group(filepath)

        new_lines = []
        found = set()
        for idx, line in enumerate(lines):
            if start <= idx < end:
                stripped = line.strip()
                if stripped and not stripped.startswith("#") and "=" in stripped:
                    key = stripped.split("=", 1)[0].strip()
                    if key in remove:
                        continue
                    if key in updates:
                        new_lines.append(f"{key}={updates[key]}")
                        found.add(key)
                        continue
            new_lines.append(line)

        missing = {k: v for k, v in updates.items() if k not in found}
        if missing:
            if start > 0 or (new_lines and new_lines[0].strip() == "[Desktop Entry]"):
                # insert at the end of the [Desktop Entry] group
                removed_before = sum(
                    1 for idx in range(start, min(end, len(lines)))
                    if lines[idx].strip()
                    and not lines[idx].strip().startswith("#")
                    and "=" in lines[idx].strip()
                    and lines[idx].strip().split("=", 1)[0].strip() in remove
                )
                end_index = end - removed_before
                for offset, (key, value) in enumerate(missing.items()):
                    new_lines.insert(end_index + offset, f"{key}={value}")
            else:
                new_lines = ["[Desktop Entry]"] + [f"{k}={v}" for k, v in missing.items()] + new_lines

        self._write_atomic(filepath, newline.join(new_lines) + newline)

    def add_autostart_entry(self, name, command, comment="", icon="system-run", delay=0):
        if not name or not name.strip() or not command or not command.strip():
            raise ValueError("name and command are required")
        clean = "".join(c for c in name if c.isalnum() or c in (" ", "_", "-")).strip()
        clean = clean.replace(" ", "_").lower() or "autostart"
        filepath = os.path.join(self.get_autostart_dir(), f"{clean}.desktop")
        counter = 1
        while os.path.exists(filepath):
            filepath = os.path.join(self.get_autostart_dir(), f"{clean}_{counter}.desktop")
            counter += 1
        self.save_autostart_entry(filepath, name, command, comment, icon, True, delay)
        return filepath

    def save_autostart_entry(self, filepath, name, command, comment="", icon="system-run", enabled=True, delay=0):
        """Create a new autostart desktop entry atomically."""
        for label, value in (("name", name), ("command", command), ("comment", comment or ""), ("icon", icon or "")):
            if "\n" in value or "\r" in value:
                raise ValueError(f"{label} cannot contain newlines")
        lines = [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={name}",
            f"Exec={command}",
            f"Comment={comment}",
            f"Icon={icon}",
            f"X-GNOME-Autostart-enabled={'true' if enabled else 'false'}",
        ]
        if delay > 0:
            lines.append(f"X-GNOME-Autostart-Delay={int(delay)}")
        self._write_atomic(filepath, "\n".join(lines) + "\n")

    def remove_autostart_entry(self, filepath):
        if os.path.exists(filepath):
            os.remove(filepath)
            return True
        return False

    def toggle_autostart_entry(self, filepath, enabled):
        values = self._main_group_values(filepath)
        updates = {"X-GNOME-Autostart-enabled": "true" if enabled else "false"}
        remove = set()
        if enabled and values.get("Hidden", "").strip().lower() == "true":
            remove.add("Hidden")
        legacy_delay, command = _split_legacy_delay(values.get("Exec", ""))
        if legacy_delay:
            updates["Exec"] = command
            existing_delay = values.get("X-GNOME-Autostart-Delay")
            if existing_delay is None or existing_delay.strip() in ("", "0"):
                updates["X-GNOME-Autostart-Delay"] = str(legacy_delay)
        self._update_entry_keys(filepath, updates=updates, remove=remove)

    def update_autostart_delay(self, filepath, delay):
        delay = int(delay)
        values = self._main_group_values(filepath)
        updates = {}
        remove = set()
        if delay > 0:
            updates["X-GNOME-Autostart-Delay"] = str(delay)
        else:
            remove.add("X-GNOME-Autostart-Delay")

        # Old versions wrapped Exec in `sh -c "sleep N && cmd"` in addition to
        # X-GNOME-Autostart-Delay. Unwrap it so the delay is applied once.
        legacy_delay, command = _split_legacy_delay(values.get("Exec", ""))
        if legacy_delay:
            updates["Exec"] = command

        self._update_entry_keys(filepath, updates=updates, remove=remove)

    def _desktop_allowed(self, info):
        if info.get("no_display") or info.get("hidden"):
            return False
        try_exec = info.get("try_exec")
        if try_exec and shutil.which(try_exec) is None:
            return False
        current = [
            part.strip().lower()
            for part in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")
            if part.strip()
        ]
        only = [d.lower() for d in info.get("only_show_in", [])]
        not_show = [d.lower() for d in info.get("not_show_in", [])]
        if only and (not current or not set(only).intersection(current)):
            return False
        if not_show and current and set(not_show).intersection(current):
            return False
        return True

    def _application_dirs(self):
        data_home = os.environ.get("XDG_DATA_HOME")
        if not (data_home and os.path.isabs(data_home)):
            data_home = os.path.expanduser("~/.local/share")
        dirs = [os.path.join(data_home, "applications")]
        # Older versions always scanned ~/.local/share even when XDG_DATA_HOME
        # pointed elsewhere; keep those entries visible.
        legacy_user_apps = os.path.expanduser("~/.local/share/applications")
        if legacy_user_apps not in dirs:
            dirs.append(legacy_user_apps)
        data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
        for data_dir in data_dirs.split(":"):
            data_dir = data_dir.strip()
            if data_dir and os.path.isabs(data_dir):
                apps_dir = os.path.join(data_dir, "applications")
                if apps_dir not in dirs:
                    dirs.append(apps_dir)
        dirs.append("/var/lib/flatpak/exports/share/applications")
        dirs.append(os.path.expanduser("~/.local/share/flatpak/exports/share/applications"))
        return dirs

    def get_installed_applications(self):
        apps = []
        seen = set()
        for directory in self._application_dirs():
            if not os.path.isdir(directory):
                continue
            for filename in sorted(os.listdir(directory)):
                if not filename.endswith(".desktop") or filename in seen:
                    continue
                seen.add(filename)
                filepath = os.path.join(directory, filename)
                try:
                    info = self.parse_desktop_file(filepath)
                except Exception:
                    continue
                if not info["name"] or not info["exec"]:
                    continue
                if info.get("type") and info["type"] != "Application":
                    continue
                if not self._desktop_allowed(info):
                    continue
                apps.append(info)
        apps.sort(key=lambda x: x["name"].lower())
        return apps
