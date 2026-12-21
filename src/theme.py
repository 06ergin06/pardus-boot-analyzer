"""Central colour palette and theme helpers.

The application forces an Adwaita base (light or dark) on every desktop and
uses this fixed palette (mirrored by ui/tokens*.css) so the look is identical
everywhere.  Keep this module free of GTK imports: it is used before ``gi`` is
imported by ``main.py``.
"""

import os

# Colours sampled from the Pardus 25 / adw-gtk3 reference screenshots.
LIGHT = {
    "bg": "#fafafb",
    "header_bg": "#ebebed",
    "header_button_bg": "#d9d9da",
    "sidebar_bg": "#f2f2f5",
    "sidebar_selected": "#cfddf2",
    "surface": "#ffffff",
    "surface_alt": "#f2f2f5",
    "control_bg": "#e6e6e7",
    "control_border": "#d4d4d6",
    "control_hover": "#d9d9da",
    "tree_header_bg": "#fafafb",
    "border": "#e6e6e7",
    "border_strong": "#cfcfd1",
    "fg": "#323233",
    "fg_dim": "#6f6f70",
    "fg_faint": "#878787",
    "accent": "#3584e4",
    "accent_hover": "#4990e7",
    "accent_fg": "#ffffff",
    "suggested_bg": "#4990e7",
    "suggested_hover": "#3584e4",
    "selection": "#3584e4",
    "selection_fg": "#ffffff",
    "muted": "#6c757d",
    "success": "#198754",
    "danger": "#c01c28",
    "warning": "#9a5b00",
    "phases": ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"),
}

DARK = {
    "bg": "#222226",
    "header_bg": "#2e2e32",
    "header_button_bg": "#434346",
    "sidebar_bg": "#212124",
    "sidebar_selected": "#243247",
    "surface": "#2f2f33",
    "surface_alt": "#28282c",
    "control_bg": "#38383b",
    "control_border": "#47474b",
    "control_hover": "#434346",
    "tree_header_bg": "#28282c",
    "border": "#47474b",
    "border_strong": "#5a5a5e",
    "fg": "#ffffff",
    "fg_dim": "#a9a9aa",
    "fg_faint": "#86868a",
    "accent": "#3584e4",
    "accent_hover": "#62a0ea",
    "accent_fg": "#ffffff",
    "suggested_bg": "#4990e7",
    "suggested_hover": "#3584e4",
    "selection": "#3584e4",
    "selection_fg": "#ffffff",
    "muted": "#a0a0a6",
    "success": "#4cc38a",
    "danger": "#ff7b7b",
    "warning": "#ffb454",
    "phases": ("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"),
}

STATUS_MAP = {
    "active": "success",
    "failed": "danger",
    "activating": "warning",
    "deactivating": "warning",
}


def is_dark():
    """Return True when the controlled Adwaita base is the dark variant."""
    marker = os.environ.get("PARDUS_BA_DARK")
    if marker is not None:
        return marker == "1"

    value = (os.environ.get("GTK_THEME") or "").lower()
    return any(word in value for word in ("dark", "black", "night"))


def palette():
    return DARK if is_dark() else LIGHT


def color(name):
    colors = palette()
    return colors.get(name, colors["fg"])


def phase_colors():
    return palette()["phases"]


def status_color(status):
    if status in ("inactive", "disabled", "masked", "static"):
        return color("muted")
    return color(STATUS_MAP.get(status, "muted"))


def rgba(hex_color, alpha=1.0):
    """Convert ``#rrggbb`` to a Cairo-compatible RGBA tuple."""
    value = (hex_color or "#000000").lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    try:
        return (
            int(value[0:2], 16) / 255.0,
            int(value[2:4], 16) / 255.0,
            int(value[4:6], 16) / 255.0,
            alpha,
        )
    except (ValueError, IndexError):
        return (0.0, 0.0, 0.0, alpha)
