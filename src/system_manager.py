import subprocess
import re
import os
import threading

from src.autostart_manager import AutostartManager
from src.profile_manager import ProfileManager
from src.locale_mgr import tr

class SystemManager:
    def __init__(self):
        self.password = None
        self._root_lock = threading.Lock()
        self._cache_lock = threading.RLock()
        self._blame_data_cache = None
        self._total_boot_time_cache = None
        self._unit_file_states_cache = {}
        self._system_info_cache = None

        # Instantiate sub-managers
        self.autostart = AutostartManager(self)
        self.profiles = ProfileManager(self)

    def clear_cache(self):
        with self._cache_lock:
            self._blame_data_cache = None
            self._total_boot_time_cache = None
            self._unit_file_states_cache = {}
            self._system_info_cache = None

    # --- Service & Device Management ---
    def get_services(self):
        output = subprocess.check_output(
            ["systemctl", "list-units", "--all", "--no-pager", "--no-legend"],
            text=True, timeout=15, env=self._c_env()
        )
        services = []
        for line in output.strip().splitlines():
            line = line.strip().lstrip("\u25cf").strip()
            parts = line.split()
            if len(parts) >= 4:
                services.append({
                    "name": parts[0],
                    "load": parts[1],
                    "active": parts[2],
                    "sub": parts[3],
                    "description": " ".join(parts[4:]) if len(parts) > 4 else ""
                })
                
        # Merge inactive/unloaded unit files from list-unit-files so they don't disappear when stopped and disabled
        try:
            file_output = subprocess.check_output(
                ["systemctl", "list-unit-files", "--no-pager", "--no-legend"],
                text=True, timeout=15, env=self._c_env()
            )
            existing_names = {s["name"] for s in services}
            for line in file_output.strip().splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    name = parts[0]
                    if name not in existing_names and not name.endswith("@.service") and "@" not in name:
                        # Add as inactive/dead service
                        services.append({
                            "name": name,
                            "load": "loaded",
                            "active": "inactive",
                            "sub": "dead",
                            "description": ""
                        })
        except Exception:
            pass
            
        return services

    def get_unit_file_states(self, unit_type="service"):
        """Map unit name to unit-file state.

        ``unit_type`` defaults to ``"service"``; pass ``None`` to include
        every unit type (used by the services page which also lists
        sockets, mounts and targets).
        """
        with self._cache_lock:
            if unit_type in self._unit_file_states_cache:
                return self._unit_file_states_cache[unit_type]
            cmd = ["systemctl", "list-unit-files", "--no-pager", "--no-legend"]
            if unit_type:
                cmd.append(f"--type={unit_type}")
            output = subprocess.check_output(
                cmd, text=True, timeout=15, env=self._c_env()
            )
            states = {}
            for line in output.strip().splitlines():
                parts = line.split()
                if len(parts) >= 2:
                    states[parts[0]] = parts[1]
            self._unit_file_states_cache[unit_type] = states
            return states

    def get_blame_data(self):
        with self._cache_lock:
            if self._blame_data_cache is not None:
                return self._blame_data_cache
            my_env = self._c_env()
            output = subprocess.check_output(
                ["systemd-analyze", "blame"], text=True, env=my_env, timeout=15
            )
            data = []
            for line in output.strip().splitlines():
                parts = line.strip().split(None, 1)
                if len(parts) == 2:
                    time_str, name = parts
                    data.append({"name": name, "time": time_str})
            self._blame_data_cache = (data, output)
            return self._blame_data_cache

    def get_total_boot_time(self):
        with self._cache_lock:
            if self._total_boot_time_cache is not None:
                return self._total_boot_time_cache
            my_env = self._c_env()
            output = subprocess.check_output(
                ["systemd-analyze"], text=True, env=my_env, timeout=15
            )

            lines = output.strip().splitlines()
            if not lines:
                self._total_boot_time_cache = ("--", "")
                return self._total_boot_time_cache
            first_line = lines[0]

            # If there is a "=", the total boot time is after "="
            if "=" in first_line:
                target = first_line.split("=")[-1].strip()
            else:
                # Otherwise, it is after "finished in"
                if "finished in" in first_line:
                    target = first_line.split("finished in")[-1].strip()
                else:
                    target = first_line

            # Match time format from the target string (e.g. "1min 8.634s" or "35.473s")
            match = re.search(r"(\d+(?:\.\d+)?\s*(?:s|ms|min|m|h)(?:\s+\d+(?:\.\d+)?\s*(?:s|ms|min|m|h))*)", target)
            res = match.group(1) if match else target

            self._total_boot_time_cache = (res, output.strip())
            return self._total_boot_time_cache

    def enable_service(self, name):
        return self._run_auth(["enable", name])

    def disable_service(self, name):
        return self._run_auth(["disable", name])

    def start_service(self, name):
        return self._run_auth(["start", name])

    def stop_service(self, name):
        return self._run_auth(["stop", name])

    def mask_service(self, name):
        return self._run_auth(["mask", name])

    def unmask_service(self, name):
        return self._run_auth(["unmask", name])

    @staticmethod
    def _c_env():
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        return env

    def check_sudo_password(self, password):
        """Check a password without caching it and return (ok, error_code).

        The caller decides whether to keep the password (for example only
        after the password dialog actually succeeded).
        """
        if not password:
            return False, "invalid_password"
        try:
            result = subprocess.run(
                ["sudo", "-S", "-p", "", "-v"],
                input=password + "\n",
                capture_output=True, text=True,
                timeout=15,
                env=self._c_env()
            )
            if result.returncode == 0:
                return True, None
            return False, "invalid_password"
        except FileNotFoundError:
            return False, "sudo_not_found"
        except subprocess.TimeoutExpired:
            return False, "timeout"
        except OSError:
            return False, "error"

    def verify_sudo_password(self, password):
        """Check a password and return only the boolean result."""
        ok, _error = self.check_sudo_password(password)
        return ok

    def run_root_command(self, args, timeout=60):
        """Run an argv list as root through ``sudo -S``.

        Arguments are never joined into a shell string, so unit names or
        paths containing shell metacharacters cannot be interpreted.
        """
        if not self.password:
            return False, tr("err_no_password")
        if isinstance(args, str):
            raise TypeError("run_root_command expects an argument list")
        cmd = list(args)
        if not cmd:
            return False, tr("err_no_password")
        with self._root_lock:
            try:
                result = subprocess.run(
                    ["sudo", "-S", "-p", "", "--"] + cmd,
                    input=self.password + "\n",
                    capture_output=True, text=True,
                    timeout=timeout,
                    env=self._c_env()
                )
            except subprocess.TimeoutExpired:
                return False, tr("err_timeout_auth")
            except Exception as e:
                return False, str(e)
        if result.returncode == 0:
            return True, result.stdout.strip()
        err = (result.stderr or result.stdout or "").strip()
        lowered = err.lower()
        if any(marker in lowered for marker in (
            "incorrect password", "sorry, try again",
            "authentication failure", "password is required",
            "a terminal is required",
        )):
            self.password = None
        return False, err

    def _run_auth(self, args):
        verb = args[0]
        units = args[1:]
        cmd = ["systemctl", "--no-pager", "--no-ask-password", verb]
        if units:
            cmd += ["--"] + units
        ok, msg = self.run_root_command(cmd)
        if ok:
            return True, tr("success_operation")
        else:
            return False, msg

    @staticmethod
    def journal_output_needs_auth(text):
        lowered = (text or "").strip().lower()
        return (
            not lowered
            or "-- no entries --" in lowered
            or "not seeing messages" in lowered
            or "insufficient permissions" in lowered
            or "no journal files were found" in lowered
        )

    def get_journal_log(self, name, lines=100):
        env = self._c_env()
        result = subprocess.run(
            ["journalctl", "-u", name, "--no-pager", "-n", str(lines)],
            capture_output=True, text=True, timeout=15, env=env
        )
        out = result.stdout.strip()
        if self.journal_output_needs_auth(out) and self.password is not None:
            try:
                res = subprocess.run(
                    ["sudo", "-S", "-p", "", "journalctl", "-u", name, "--no-pager", "-n", str(lines)],
                    input=self.password + "\n",
                    capture_output=True, text=True, timeout=15, env=env
                )
                if res.returncode == 0:
                    return res.stdout
                err = (res.stderr or res.stdout or "").lower()
                if any(marker in err for marker in (
                    "incorrect password", "sorry, try again",
                    "authentication failure", "password is required",
                )):
                    self.password = None
            except Exception:
                pass
        return result.stdout if result.returncode == 0 else result.stderr

    def get_dependencies(self, name):
        try:
            result = subprocess.run(
                ["systemctl", "list-dependencies", name, "--no-pager"],
                capture_output=True, text=True, timeout=15, env=self._c_env()
            )
            deps = []
            lines = result.stdout.strip().splitlines()
            if len(lines) > 1:
                for line in lines[1:]:
                    cleaned = line.replace("●", "").replace("├─", "").replace("└─", "").replace("│", "").strip()
                    if cleaned.endswith(".service"):
                        deps.append(cleaned)
            return deps
        except Exception:
            return []

    def get_reverse_dependencies(self, name):
        try:
            result = subprocess.run(
                ["systemctl", "list-dependencies", name, "--reverse", "--no-pager"],
                capture_output=True, text=True, timeout=15, env=self._c_env()
            )
            deps = []
            lines = result.stdout.strip().splitlines()
            if len(lines) > 1:
                for line in lines[1:]:
                    cleaned = line.replace("●", "").replace("├─", "").replace("└─", "").replace("│", "").strip()
                    if cleaned.endswith(".service"):
                        deps.append(cleaned)
            return deps
        except Exception:
            return []

    # --- Autostart Delegation ---
    def get_autostart_dir(self):
        return self.autostart.get_autostart_dir()

    def get_autostart_entries(self):
        return self.autostart.get_autostart_entries()

    def parse_desktop_file(self, filepath):
        return self.autostart.parse_desktop_file(filepath)

    def add_autostart_entry(self, name, command, comment="", icon="system-run", delay=0):
        return self.autostart.add_autostart_entry(name, command, comment, icon, delay)

    def save_autostart_entry(self, filepath, name, command, comment="", icon="system-run", enabled=True, delay=0):
        return self.autostart.save_autostart_entry(filepath, name, command, comment, icon, enabled, delay)

    def remove_autostart_entry(self, filepath):
        return self.autostart.remove_autostart_entry(filepath)

    def toggle_autostart_entry(self, filepath, enabled):
        return self.autostart.toggle_autostart_entry(filepath, enabled)

    def update_autostart_delay(self, filepath, delay):
        return self.autostart.update_autostart_delay(filepath, delay)

    def get_installed_applications(self):
        return self.autostart.get_installed_applications()

    # --- Profiles / Backup Delegation ---
    def apply_profile_batch(self, enable_list, disable_list, stop_disabled=False):
        return self.profiles.apply_profile_batch(
            enable_list, disable_list, stop_disabled=stop_disabled
        )

    def create_backup(self):
        return self.profiles.create_backup()

    def get_backups(self):
        return self.profiles.get_backups()

    def restore_backup(self, filepath):
        return self.profiles.restore_backup(filepath)

    def get_system_info(self):
        with self._cache_lock:
            if self._system_info_cache is None:
                os_name = "Linux"
                if os.path.exists("/etc/os-release"):
                    try:
                        with open("/etc/os-release", "r") as f:
                            for line in f:
                                if line.startswith("PRETTY_NAME="):
                                    os_name = line.split("=", 1)[1].strip().strip('"')
                                    break
                    except Exception:
                        pass

                kernel = tr("unknown")
                try:
                    kernel = subprocess.check_output(["uname", "-r"], text=True, timeout=5).strip()
                except Exception:
                    pass

                ram = tr("unknown")
                if os.path.exists("/proc/meminfo"):
                    try:
                        with open("/proc/meminfo", "r") as f:
                            for line in f:
                                if line.startswith("MemTotal:"):
                                    total_kb = int(line.split()[1])
                                    ram = f"{total_kb / 1024 / 1024:.1f} GB"
                                    break
                    except Exception:
                        pass

                uptime = tr("unknown")
                if os.path.exists("/proc/uptime"):
                    try:
                        with open("/proc/uptime", "r") as f:
                            uptime_seconds = float(f.readline().split()[0])
                            hours = int(uptime_seconds // 3600)
                            minutes = int((uptime_seconds % 3600) // 60)
                            if hours > 0:
                                uptime = f"{hours} {tr('unit_hours')} {minutes} {tr('unit_mins')}"
                            else:
                                uptime = f"{minutes} {tr('unit_mins')}"
                    except Exception:
                        pass

                self._system_info_cache = {
                    "os": os_name,
                    "kernel": kernel,
                    "ram": ram,
                    "uptime": uptime
                }
            return self._system_info_cache
