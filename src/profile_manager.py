import os
import json
from src.locale_mgr import tr
from src.unit_states import (
    is_enabled, is_masked, is_enableable, is_disableable, enable_args, mask_args
)


class ProfileManager:
    def __init__(self, system_manager):
        self.system_manager = system_manager

    def _run_systemctl(self, action_args, unit):
        if isinstance(action_args, str):
            action_args = [action_args]
        return self.system_manager.run_root_command(
            ["systemctl", "--no-pager", "--no-ask-password"] + list(action_args) + ["--", unit]
        )

    def _execute_actions(self, actions, success_message=None):
        errors = []
        for action_args, unit in actions:
            ok, msg = self._run_systemctl(action_args, unit)
            if not ok:
                errors.append(f"{' '.join(action_args)} {unit}: {msg}")
        self.system_manager.clear_cache()
        if errors:
            return False, "\n".join(errors)
        return True, success_message or tr("profile_applied")

    def apply_profile_batch(self, enable_list, disable_list, stop_disabled=False):
        """Apply the boot configuration of a profile.

        Profiles only change the boot configuration (enable/disable).
        ``stop_disabled`` is used by the quick optimizer to also stop the
        affected services in the current session.
        """
        self.system_manager.clear_cache()
        current_unit_states = self.system_manager.get_unit_file_states()
        current_active_states = {}
        if stop_disabled:
            for s in self.system_manager.get_services():
                current_active_states[s["name"]] = s["active"]

        actions = []
        for svc in enable_list:
            unit_state = current_unit_states.get(svc, "unknown")
            if not is_enableable(unit_state):
                continue
            actions.append((["enable"], svc))

        for svc in disable_list:
            unit_state = current_unit_states.get(svc, "unknown")
            if is_disableable(unit_state):
                actions.append((["disable"], svc))
            if stop_disabled and current_active_states.get(svc) in ("active", "reloading"):
                actions.append((["stop"], svc))

        if not actions:
            return True, tr("profile_applied")
        return self._execute_actions(actions)

    @staticmethod
    def _backup_dir():
        return os.path.expanduser("~/.config/pardus-boot-analyzer/backups")

    @staticmethod
    def _write_json_atomic(filepath, data):
        import tempfile
        directory = os.path.dirname(filepath)
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, filepath)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def create_backup(self):
        try:
            self.system_manager.clear_cache()
            states = self.system_manager.get_unit_file_states()
            active = {}
            try:
                for s in self.system_manager.get_services():
                    if s["name"] in states:
                        active[s["name"]] = s["active"]
            except Exception:
                active = {}
            backup_dir = self._backup_dir()
            os.makedirs(backup_dir, exist_ok=True)

            import datetime
            now = datetime.datetime.now()
            date_str = now.strftime("%Y-%m-%d_%H-%M-%S_%f")
            pretty_date = now.strftime("%d.%m.%Y %H:%M:%S")

            filepath = os.path.join(backup_dir, f"backup_{date_str}.json")
            data = {
                "timestamp": date_str,
                "name": tr("restore_point_name").format(pretty_date),
                "services": states,
                "active": active,
            }
            self._write_json_atomic(filepath, data)
            return True, filepath
        except Exception as e:
            return False, str(e)

    def get_backups(self):
        backup_dir = self._backup_dir()
        if not os.path.exists(backup_dir):
            return []

        backups = []
        for name in os.listdir(backup_dir):
            if name.endswith(".json") and name.startswith("backup_"):
                fpath = os.path.join(backup_dir, name)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
                        continue
                    if not isinstance(data.get("name"), str):
                        continue
                    if not isinstance(data.get("timestamp"), str):
                        data["timestamp"] = ""
                    if not isinstance(data.get("active"), dict):
                        data["active"] = {}
                    data["filepath"] = fpath
                    backups.append(data)
                except Exception:
                    pass
        backups.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return backups

    def restore_backup(self, filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            backup_states = data["services"]
            backup_active = data.get("active", {}) or {}
            self.system_manager.clear_cache()
            current_states = self.system_manager.get_unit_file_states()
            current_active = {
                s["name"]: s["active"]
                for s in self.system_manager.get_services()
            }

            actions = []
            for svc, target in backup_states.items():
                if svc not in current_states:
                    continue
                curr = current_states[svc]
                target_masked = is_masked(target)
                curr_masked = is_masked(curr)
                target_enabled = is_enabled(target)

                if target_masked and curr_masked:
                    if target == "masked" and curr == "masked-runtime":
                        actions.append((["unmask", "--runtime"], svc))
                        actions.append((["mask"], svc))
                    elif target == "masked-runtime" and curr == "masked":
                        actions.append((["unmask"], svc))
                        actions.append((["mask", "--runtime"], svc))
                elif target_masked and not curr_masked:
                    if is_disableable(curr):
                        actions.append((["disable"], svc))
                    actions.append((mask_args(target), svc))
                elif not target_masked and curr_masked:
                    if curr == "masked-runtime":
                        actions.append((["unmask", "--runtime"], svc))
                    else:
                        actions.append((["unmask"], svc))
                    if target_enabled:
                        actions.append((enable_args(target), svc))
                elif not target_masked:
                    if target_enabled:
                        if curr == "enabled-runtime" and target == "enabled":
                            actions.append((["enable"], svc))
                        elif not is_enabled(curr):
                            actions.append((enable_args(target), svc))
                    elif is_disableable(curr):
                        actions.append((["disable"], svc))

            for svc, target_active in backup_active.items():
                if svc not in current_states:
                    continue
                target = backup_states.get(svc, current_states[svc])
                curr_active = current_active.get(svc, "inactive")
                if target_active == "active":
                    if not is_masked(target) and curr_active != "active":
                        actions.append((["start"], svc))
                elif curr_active == "active":
                    actions.append((["stop"], svc))

            if not actions:
                return True, tr("profile_already_matching_backup")
            return self._execute_actions(actions, tr("restore_yukleme_basarili"))
        except Exception as e:
            return False, str(e)
