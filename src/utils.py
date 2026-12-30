import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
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

def parse_blame_time(time_str):
    if not time_str:
        return 0
    time_str = time_str.strip()
    if "min" in time_str:
        m = re.match(r"([\d.]+)\s*min(?:\s+([\d.]+)(ms|s)?)?", time_str)
        if m:
            minutes = float(m.group(1))
            val_str = m.group(2)
            if val_str:
                val = float(val_str)
                unit = m.group(3) or "s"
                seconds = val / 1000 if unit == "ms" else val
            else:
                seconds = 0.0
            return minutes * 60 + seconds
        return 0
    if time_str.endswith("us"):
        return float(time_str.rstrip("us")) / 1000000
    if time_str.endswith("ms"):
        return float(time_str.rstrip("ms")) / 1000
    if time_str.endswith("u"):
        return float(time_str.rstrip("u")) / 1000000
    if time_str.endswith("s"):
        return float(time_str.rstrip("s"))
    if time_str.endswith("m"):
        return float(time_str.rstrip("m")) * 60
    if time_str.endswith("h"):
        return float(time_str.rstrip("h")) * 3600
    return 0

def _is_dark_theme():
    """Compatibility wrapper: src.theme is the single source of truth."""
    return theme.is_dark()


def make_status_markup(status):
    translation = status_label(status)
    color = theme.status_color(status)
    return f'<span foreground="{color}">\u25cf</span> <b>{translation}</b>'
