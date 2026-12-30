import os
import json

APP_DIR = os.path.dirname(os.path.abspath(__file__))


def _read_version():
    try:
        with open(os.path.join(APP_DIR, "VERSION"), "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return "dev"


# Tell gettext/GTK which application language to use without overriding the
# user's locale. Internal commands force LC_ALL=C where they parse output.
locale_value = (
    os.environ.get("LC_ALL")
    or os.environ.get("LC_MESSAGES")
    or os.environ.get("LANG")
    or "tr"
)
lang = locale_value.split(".")[0].split("_")[0].lower()
if lang not in ("en", "tr"):
    lang = "tr"
try:
    config_path = os.path.join(
        os.path.expanduser("~/.config/pardus-boot-analyzer"), "config.json"
    )
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if isinstance(cfg, dict) and cfg.get("lang") in ("en", "tr"):
            lang = cfg["lang"]
except Exception:
    pass
os.environ["LANGUAGE"] = lang

def _read_gtk_settings():
    """Read the user's GTK3 settings.ini without importing GTK."""
    path = os.path.expanduser("~/.config/gtk-3.0/settings.ini")
    settings = {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                settings[key.strip()] = value.strip()
    except Exception:
        pass
    return settings


def _detect_dark_preference():
    """Return True when the desktop requests a dark colour scheme."""
    # 1. An explicit GTK_THEME with a clear light/dark name decides the direction.
    value = (os.environ.get("GTK_THEME") or "").lower()
    if value:
        if any(word in value for word in ("dark", "black", "night", "dracula", "nokto")):
            return True
        if "light" in value or "bright" in value or value in ("adwaita", "adwaita:light"):
            return False

    # 2. Freedesktop colour-scheme portal (Wayland, GNOME, KDE, Hyprland).
    try:
        import subprocess
        out = subprocess.check_output(
            ["dbus-send", "--print-reply", "--dest=org.freedesktop.portal.Desktop",
             "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings.Read",
             "string:org.freedesktop.appearance", "string:color-scheme"],
            stderr=subprocess.DEVNULL, timeout=1
        ).decode("utf-8")
        if "uint32 1" in out:
            return True
        if "uint32 2" in out:
            return False
    except Exception:
        pass

    # 3. gtk-3.0/settings.ini (X11 sessions and older setups).
    settings = _read_gtk_settings()
    prefer = (settings.get("gtk-application-prefer-dark-theme") or "").lower()
    if prefer in ("1", "true", "yes"):
        return True

    theme_name = (settings.get("gtk-theme-name") or "").lower()
    if any(word in theme_name for word in ("dark", "black", "night", "dracula")):
        return True

    return False


def _system_uses_high_contrast():
    """High-contrast themes are an accessibility choice; never override them."""
    value = (os.environ.get("GTK_THEME") or "").lower()
    if "highcontrast" in value or "high-contrast" in value:
        return True
    theme_name = (_read_gtk_settings().get("gtk-theme-name") or "").lower()
    return "highcontrast" in theme_name or "high-contrast" in theme_name


def _configure_theme_environment():
    """
    Use Adwaita everywhere so the application looks the same on GNOME, KDE,
    XFCE, bare window managers and every third-party GTK theme.
    """
    if _system_uses_high_contrast():
        # Keep the user's HighContrast GTK theme untouched, but tell our
        # palette which variant it is so CSS and Python markup stay in sync.
        value = " ".join((
            os.environ.get("GTK_THEME") or "",
            _read_gtk_settings().get("gtk-theme-name") or "",
        )).lower()
        dark = "inverse" in value
        os.environ["PARDUS_BA_DARK"] = "1" if dark else "0"
        return

    dark = _detect_dark_preference()
    os.environ["PARDUS_BA_DARK"] = "1" if dark else "0"
    os.environ["GTK_THEME"] = "Adwaita:dark" if dark else "Adwaita"


# Apply the controlled theme before GTK is imported.
try:
    _configure_theme_environment()
except Exception:
    pass

import gi
from gi.repository import GLib
# Desktops find the panel icon by matching this name to the .desktop file; GTK reads it on import.
GLib.set_prgname("pardus-boot-analyzer")
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf
from src.controller import Controller
from src.locale_mgr import tr

class PardusAboutDialog(Gtk.AboutDialog):
    def __init__(self, parent):
        super().__init__(transient_for=parent, modal=True)
        self.set_program_name(tr("title"))
        self.set_version(_read_version())
        self.set_comments(tr("about_comments"))
        self.set_copyright("© 2026 İbrahim Hakkı Ergin")
        self.set_website("https://github.com/06ergin06/pardus-boot-analyzer")
        self.set_website_label("Website")
        
        self.set_license(tr("lisans"))
        self.set_wrap_license(True)
        
        # Load logo for AboutDialog
        import os
        current_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.join(current_dir, "pardus-boot-analyzer.svg")
        
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_path, 64, 64, True)
            self.set_logo(pixbuf)
        except Exception:
            icon_theme = Gtk.IconTheme.get_default()
            if icon_theme.has_icon("pardus-boot-analyzer"):
                self.set_logo_icon_name("pardus-boot-analyzer")
            elif icon_theme.has_icon("pardus"):
                self.set_logo_icon_name("pardus")
            else:
                self.set_logo_icon_name("utilities-system-monitor")
            
        self.set_authors(["İbrahim Hakkı Ergin"])
        self.set_artists(["İbrahim Hakkı Ergin"])
        self.add_credit_section(
            tr("contributors"),
            ["Ali Haydar Sucu", "Huzeyfe Çağılcı"],
        )

class PardusBootManager:
    def __init__(self):
        # We construct the Window programmatically to enable a modern layout
        self.window = Gtk.Window(title=tr("title"))
        self.window.set_default_size(1050, 720)
        self.window.set_position(Gtk.WindowPosition.CENTER)
        
        # Load the custom SVG logo path safely
        import os
        current_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.join(current_dir, "pardus-boot-analyzer.svg")
        
        # Construct HeaderBar matching native Pardus design
        self.hb = hb = Gtk.HeaderBar()
        hb.set_show_close_button(True)
        hb.set_title(tr("title"))
        self.window.set_titlebar(hb)
        
        # Logo and name on the left of the header, like Pardus Software Center
        try:
            Gtk.Window.set_default_icon_from_file(icon_path)
            scale = self.window.get_scale_factor()
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(icon_path, 28 * scale, 28 * scale, True)
            img_logo = Gtk.Image.new_from_surface(Gdk.cairo_surface_create_from_pixbuf(pixbuf, scale, None))
        except GLib.Error:
            img_logo = Gtk.Image.new_from_icon_name("utilities-system-monitor", Gtk.IconSize.MENU)
        self.lbl_app = Gtk.Label(label=tr("title"))
        self.lbl_app.get_style_context().add_class("app-name")
        h_brand = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        h_brand.set_margin_start(6)
        h_brand.pack_start(img_logo, False, False, 0)
        h_brand.pack_start(self.lbl_app, False, False, 0)
        hb.pack_start(h_brand)
        hb.set_custom_title(Gtk.Box())

        # Add About button to HeaderBar
        btn_about = Gtk.Button()
        btn_about.set_image(Gtk.Image.new_from_icon_name("help-about-symbolic", Gtk.IconSize.BUTTON))
        btn_about.set_tooltip_text(tr("about"))
        btn_about.connect("clicked", self._on_about_clicked)
        hb.pack_end(btn_about)
        
        # Add Language button to HeaderBar
        from src.locale_mgr import LANG
        btn_lang = Gtk.Button(label="EN" if LANG == "tr" else "TR")
        btn_lang.set_tooltip_text("Dil Değiştir / Switch Language")
        btn_lang.connect("clicked", self._on_lang_clicked)
        hb.pack_end(btn_lang)
        
        # Load Controller which will construct the layout dynamically
        self.controller = Controller(self.window)
        
        self.window.connect("destroy", Gtk.main_quit)
        self.window.show_all()

    def _on_about_clicked(self, button):
        dlg = PardusAboutDialog(self.window)
        dlg.run()
        dlg.destroy()

    def _on_lang_clicked(self, button):
        from src.locale_mgr import LANG, save_lang_pref, tr

        new_lang = "en" if LANG == "tr" else "tr"
        save_lang_pref(new_lang)
        os.environ["LANGUAGE"] = new_lang
        
        # 1. Update HeaderBar button label and tooltip
        button.set_label("EN" if new_lang == "tr" else "TR")
        self.window.set_title(tr("title"))
        self.hb.set_title(tr("title"))
        self.lbl_app.set_text(tr("title"))
        
        # 2. Update About button tooltip text
        for child in self.window.get_titlebar().get_children():
            if isinstance(child, Gtk.Button) and child != button:
                # This must be the about button
                child.set_tooltip_text(tr("about"))
        
        # 3. Dynamic UI Rebuilding on Controller
        self.controller.rebuild_ui_for_language()

if __name__ == "__main__":
    app = PardusBootManager()
    Gtk.main()
