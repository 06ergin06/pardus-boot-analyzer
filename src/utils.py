import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
import os
import json
import re
from src import locale_mgr
from src.locale_mgr import tr
from src import theme

STATUS_LABEL_KEYS = {
    "active": "su_an_calisiyor",
    "inactive": "su_an_durduruldu",
    "disabled": "boot_calismayacak",
    "masked": "maskelenmis_kapali",
    "static": "statik_sabit",
    "activating": "gecis_yapiyor",
    "deactivating": "gecis_yapiyor",
    "failed": "failed_state",
}

def status_label(status):
    """Label in the current language, which can change while the app runs."""
    key = STATUS_LABEL_KEYS.get(status)
    return tr(key) if key else status

FILTER_MAP = {
    0: "all",
    1: "active",
    2: "inactive",
    3: "disabled",
    4: "masked",
}

SERVICE_TYPE_MAP = {
    0: "all",
    1: "critical",
    2: "suggestion",
    3: "required",
}

VIEW_MAP = {
    0: "services",
    1: "other",
    2: "devices",
}

_current_dir = os.path.dirname(os.path.abspath(__file__))
_json_path = os.path.join(_current_dir, "profiles_data.json")
try:
    with open(_json_path, "r", encoding="utf-8") as _f:
        _config_data = json.load(_f)
except Exception:
    _config_data = {
        "profiles": {},
        "safe_to_disable_services": [],
        "labels": {}
    }

SAFE_TO_DISABLE_SERVICES = set(_config_data.get("safe_to_disable_services", []))


def profile_service_labels():
    lang = locale_mgr.LANG
    return {
        name: values.get(lang, values.get("tr", name))
        for name, values in _config_data.get("labels", {}).items()
    }

_TIME_UNITS = {
    "h": 3600.0,
    "min": 60.0,
    "m": 60.0,
    "s": 1.0,
    "ms": 0.001,
    "us": 0.000001,
    "µs": 0.000001,
}
_TIME_RE = re.compile(r"(\d+(?:\.\d+)?|\.\d+)\s*(min|ms|us|µs|h|m|s)")


def parse_blame_time(time_str):
    """Parse systemd-analyze style durations ('1min 8.634s', '500ms', '1h 2min')."""
    if not time_str:
        return 0.0
    total = 0.0
    found = False
    for value, unit in _TIME_RE.findall(str(time_str)):
        try:
            total += float(value) * _TIME_UNITS[unit]
        except (ValueError, KeyError):
            continue
        found = True
    return total if found else 0.0


def add_command_expander(dialog, options):
    """Attach the shared 'commands to run' expander to a dialog."""
    expander = Gtk.Expander(label=tr("calistirilacak_komutlar"))
    expander.set_margin_start(12)
    expander.set_margin_end(12)
    expander.set_margin_bottom(12)

    cmd_lines = []
    for group_title, cmds in options:
        if len(options) > 1:
            cmd_lines.append(f"<b>• {GLib.markup_escape_text(group_title)}:</b>")
            prefix = "  "
        else:
            prefix = ""
        for cmd in cmds:
            cmd_lines.append(f"{prefix}{GLib.markup_escape_text('sudo systemctl ' + cmd)}")
        if len(options) > 1:
            cmd_lines.append("")

    cmd_text = "\n".join(cmd_lines).strip()

    lbl_cmd = Gtk.Label()
    lbl_cmd.set_markup(f"<span font_family='monospace' size='small'>{cmd_text}</span>")
    lbl_cmd.set_selectable(True)
    lbl_cmd.set_xalign(0)
    lbl_cmd.set_margin_top(8)
    lbl_cmd.set_margin_bottom(8)
    lbl_cmd.set_margin_start(8)
    lbl_cmd.set_margin_end(8)

    frame = Gtk.Frame()
    frame.get_style_context().add_class("monospaced-log")
    frame.add(lbl_cmd)

    expander.add(frame)

    content_area = dialog.get_content_area()
    content_area.pack_end(expander, False, False, 0)
    expander.show_all()

def _is_dark_theme():
    """Compatibility wrapper: src.theme is the single source of truth."""
    return theme.is_dark()


def make_status_markup(status):
    translation = GLib.markup_escape_text(str(status_label(status) or ""))
    color = theme.status_color(status)
    return f'<span foreground="{color}">\u25cf</span> <b>{translation}</b>'
