"""First-run interactive tour for BootFN.

The tour is drawn inside the main window with a Gtk.Overlay: a dimmed
backdrop with a highlighted hole and an arrow pointing at the relevant
widget, plus a card with explanation and navigation buttons.
"""
import math

import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib, Gdk

from src import brand, theme
from src.locale_mgr import tr


PAGE_ROW = {"analysis": 0, "autostart": 1, "services": 2, "profiles": 3}

TUTORIAL_STEP_KEYS = (
    "tutorial_analysis_title", "tutorial_analysis_text",
    "tutorial_optimize_title", "tutorial_optimize_text",
    "tutorial_pdf_title", "tutorial_pdf_text",
    "tutorial_autostart_title", "tutorial_autostart_text",
    "tutorial_services_title", "tutorial_services_text",
    "tutorial_profiles_title", "tutorial_profiles_text",
    "tutorial_star_title", "tutorial_star_text",
)


def _rounded_rect(cr, x, y, w, h, radius):
    radius = min(radius, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - radius, y + radius, radius, -math.pi / 2, 0)
    cr.arc(x + w - radius, y + h - radius, radius, 0, math.pi / 2)
    cr.arc(x + radius, y + h - radius, radius, math.pi / 2, math.pi)
    cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _translate(widget, dest):
    """translate_coordinates() returns (x, y) on new PyGObject, (ok, x, y) on old."""
    result = widget.translate_coordinates(dest, 0, 0)
    if len(result) == 3:
        ok, x, y = result
        return (x, y) if ok else None
    if len(result) == 2:
        return result
    return None


def _segment_rect_entry(sx, sy, tx, ty, rx, ry, rw, rh):
    """First intersection of segment (s -> t) with the target rectangle."""
    if rx <= sx <= rx + rw and ry <= sy <= ry + rh:
        return sx, sy
    dx, dy = tx - sx, ty - sy
    t_enter, t_exit = 0.0, 1.0
    for p, q in (
        (-dx, sx - rx),
        (dx, rx + rw - sx),
        (-dy, sy - ry),
        (dy, ry + rh - sy),
    ):
        if p == 0:
            if q < 0:
                return tx, ty
        else:
            r = q / p
            if p < 0:
                if r > t_exit:
                    return tx, ty
                if r > t_enter:
                    t_enter = r
            else:
                if r < t_enter:
                    return tx, ty
                if r < t_exit:
                    t_exit = r
    return sx + t_enter * dx, sy + t_enter * dy


class TutorialOverlay:
    def __init__(self, controller):
        self.controller = controller
        self.window = controller.window
        self.overlay = controller.overlay
        self.index = 0
        self._backdrop = None
        self._card = None
        self._active = False
        self._pending_id = 0
        self._key_handler = 0
        self._destroy_handler = 0
        self._dont_show = False
        self._persisted = False
        self.steps = [
            {
                "page": "analysis",
                "title_key": "tutorial_analysis_title",
                "text_key": "tutorial_analysis_text",
                "target": lambda: getattr(self.controller.analysis_page, "card_boot", None),
            },
            {
                "page": "analysis",
                "title_key": "tutorial_optimize_title",
                "text_key": "tutorial_optimize_text",
                "target": lambda: getattr(self.controller.analysis_page, "btn_quick_optimize", None),
            },
            {
                "page": "analysis",
                "title_key": "tutorial_pdf_title",
                "text_key": "tutorial_pdf_text",
                "target": lambda: getattr(self.controller.analysis_page, "card_sysinfo", None),
            },
            {
                "page": "autostart",
                "title_key": "tutorial_autostart_title",
                "text_key": "tutorial_autostart_text",
                "target": lambda: getattr(self.controller.autostart_page, "autostart_listbox", None),
                "max_height": 300,
            },
            {
                "page": "services",
                "title_key": "tutorial_services_title",
                "text_key": "tutorial_services_text",
                "target": lambda: getattr(self.controller.services_page, "treeview", None),
                "max_height": 300,
            },
            {
                "page": "profiles",
                "title_key": "tutorial_profiles_title",
                "text_key": "tutorial_profiles_text",
                "target": lambda: getattr(self.controller.profiles_page, "profiles_grid", None),
                "max_height": 330,
            },
            {
                "page": None,
                "title_key": "tutorial_star_title",
                "text_key": "tutorial_star_text",
                "target": None,
                "star": True,
            },
        ]

    # --- public API ---
    def show(self):
        if self._active:
            return
        self._active = True

        self._backdrop = Gtk.DrawingArea()
        self._backdrop.set_hexpand(True)
        self._backdrop.set_vexpand(True)
        self._backdrop.set_halign(Gtk.Align.FILL)
        self._backdrop.set_valign(Gtk.Align.FILL)
        self._backdrop.set_can_focus(False)
        self._backdrop.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.SCROLL_MASK
        )
        self._backdrop.connect("draw", self._on_draw)
        self._backdrop.connect("size-allocate", self._on_backdrop_allocated)
        self._backdrop.connect("button-press-event", lambda *a: True)
        self._backdrop.connect("button-release-event", lambda *a: True)
        self._backdrop.connect("scroll-event", lambda *a: True)
        self.overlay.add_overlay(self._backdrop)

        self._card = self._build_card()
        self._card.connect("size-allocate", self._on_card_allocated)
        self.overlay.add_overlay(self._card)

        self._backdrop.show()
        self._card.show_all()
        self._key_handler = self.window.connect("key-press-event", self._on_key_press)
        self._destroy_handler = self.window.connect("destroy", self._on_window_destroy)
        self._go_to_step(0)

    def retranslate(self):
        if not self._active or self._card is None:
            return
        self._chk_dont_show.set_label(tr("tutorial_dont_show"))
        self._btn_skip.set_label(tr("tutorial_skip"))
        self._btn_back.set_label(tr("tutorial_back"))
        self._btn_star.set_label(tr("tutorial_star_button"))
        self._go_to_step(self.index)

    def _persist_dont_show(self):
        if self._dont_show and not self._persisted:
            try:
                brand.update_config(show_tutorial=False)
                self._persisted = True
            except Exception:
                pass

    def _on_window_destroy(self, *_args):
        self._persist_dont_show()

    def close(self):
        if not self._active:
            return
        self._active = False
        self._persist_dont_show()
        if self._pending_id:
            try:
                GLib.source_remove(self._pending_id)
            except Exception:
                pass
            self._pending_id = 0
        if self._key_handler:
            try:
                self.window.disconnect(self._key_handler)
            except Exception:
                pass
            self._key_handler = 0
        if self._destroy_handler:
            try:
                self.window.disconnect(self._destroy_handler)
            except Exception:
                pass
            self._destroy_handler = 0
        for widget in (self._backdrop, self._card):
            if widget is not None:
                try:
                    self.overlay.remove(widget)
                    widget.destroy()
                except Exception:
                    pass
        self._backdrop = None
        self._card = None

    # --- card construction ---
    def _build_card(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.get_style_context().add_class("tutorial-card")
        card.set_size_request(500, -1)
        card.set_halign(Gtk.Align.CENTER)
        card.set_valign(Gtk.Align.END)
        card.set_margin_top(24)
        card.set_margin_bottom(24)
        card.set_margin_start(24)
        card.set_margin_end(24)

        self._lbl_step = Gtk.Label(xalign=0)
        self._lbl_step.get_style_context().add_class("tutorial-step")
        card.pack_start(self._lbl_step, False, False, 0)

        self._lbl_title = Gtk.Label(xalign=0)
        self._lbl_title.get_style_context().add_class("tutorial-title")
        self._lbl_title.set_line_wrap(True)
        self._lbl_title.set_max_width_chars(46)
        card.pack_start(self._lbl_title, False, False, 0)

        self._lbl_text = Gtk.Label(xalign=0)
        self._lbl_text.get_style_context().add_class("tutorial-text")
        self._lbl_text.set_line_wrap(True)
        self._lbl_text.set_max_width_chars(62)
        self._lbl_text.set_justify(Gtk.Justification.LEFT)
        card.pack_start(self._lbl_text, False, False, 0)

        self._chk_dont_show = Gtk.CheckButton(label=tr("tutorial_dont_show"))
        self._chk_dont_show.connect("toggled", self._on_dont_show_toggled)
        card.pack_start(self._chk_dont_show, False, False, 4)

        h_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        card.pack_start(h_buttons, False, False, 4)

        self._btn_skip = Gtk.Button(label=tr("tutorial_skip"))
        self._btn_skip.connect("clicked", lambda *_: self.close())
        h_buttons.pack_start(self._btn_skip, False, False, 0)
        h_buttons.pack_start(Gtk.Box(), True, True, 0)

        self._btn_back = Gtk.Button(label=tr("tutorial_back"))
        self._btn_back.connect("clicked", self._on_back)
        h_buttons.pack_start(self._btn_back, False, False, 0)

        self._btn_star = Gtk.Button(label=tr("tutorial_star_button"))
        self._btn_star.get_style_context().add_class("suggested-action")
        self._btn_star.connect("clicked", self._on_star_clicked)
        h_buttons.pack_start(self._btn_star, False, False, 0)

        self._btn_next = Gtk.Button(label=tr("tutorial_next"))
        self._btn_next.get_style_context().add_class("suggested-action")
        self._btn_next.connect("clicked", self._on_next)
        h_buttons.pack_start(self._btn_next, False, False, 0)
        return card

    # --- navigation ---
    def _go_to_step(self, index):
        if index < 0 or index >= len(self.steps):
            return
        self.index = index
        step = self.steps[index]

        page = step.get("page")
        if page:
            row = self.controller.sidebar_listbox.get_row_at_index(PAGE_ROW[page])
            if row is not None and self.controller.sidebar_listbox.get_selected_row() is not row:
                self.controller.sidebar_listbox.select_row(row)

        self._lbl_step.set_text(f"{index + 1} / {len(self.steps)}")
        self._lbl_title.set_text(tr(step["title_key"]))
        self._lbl_text.set_text(tr(step["text_key"]))
        self._btn_back.set_sensitive(index > 0)
        self._btn_next.set_label(
            tr("tutorial_finish") if index == len(self.steps) - 1 else tr("tutorial_next")
        )
        self._btn_star.set_visible(bool(step.get("star")))

        if self._card is not None:
            self._card.queue_resize()
            self._card.queue_draw()
        if self._backdrop is not None:
            self._backdrop.queue_draw()

        if self._pending_id:
            try:
                GLib.source_remove(self._pending_id)
            except Exception:
                pass
        self._pending_id = GLib.timeout_add(300, self._refresh_after_switch)

    def _refresh_after_switch(self):
        self._pending_id = 0
        if not self._active:
            return False
        self._position_card()
        if self._backdrop is not None:
            self._backdrop.queue_draw()
        return False

    def _on_back(self, *_args):
        self._go_to_step(self.index - 1)

    def _on_next(self, *_args):
        if self.index >= len(self.steps) - 1:
            self.close()
        else:
            self._go_to_step(self.index + 1)

    def _on_dont_show_toggled(self, checkbox):
        self._dont_show = checkbox.get_active()

    def _on_star_clicked(self, *_args):
        try:
            Gtk.show_uri_on_window(self.window, brand.REPO_URL, Gdk.CURRENT_TIME)
        except Exception:
            try:
                Gtk.show_uri(self.window.get_screen(), brand.REPO_URL, Gdk.CURRENT_TIME)
            except Exception:
                self.controller.set_status(brand.REPO_URL)

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def _on_card_allocated(self, *_args):
        if self._backdrop is not None:
            self._backdrop.queue_draw()

    def _on_backdrop_allocated(self, *_args):
        self._position_card()
        if self._backdrop is not None:
            self._backdrop.queue_draw()

    # --- geometry / drawing ---
    def _target_rect(self):
        step = self.steps[self.index]
        getter = step.get("target")
        if getter is None or self._backdrop is None:
            return None
        bw = self._backdrop.get_allocated_width()
        bh = self._backdrop.get_allocated_height()
        if bw <= 0 or bh <= 0:
            return None
        target = getter()
        if target is None or not target.get_realized():
            return None
        tw = target.get_allocated_width()
        th = target.get_allocated_height()
        if tw <= 0 or th <= 0:
            return None
        pos = _translate(target, self._backdrop)
        if pos is None:
            return None
        x, y = pos
        x = max(0, min(x, bw - 1))
        y = max(0, min(y, bh - 1))
        width = max(1, min(tw, bw - x))
        height = max(1, min(th, bh - y))
        max_height = step.get("max_height")
        if max_height:
            height = min(height, int(max_height))
        pad = 4
        x = max(0, x - pad)
        y = max(0, y - pad)
        width = min(bw - x, width + 2 * pad)
        height = min(bh - y, height + 2 * pad)
        if width <= 0 or height <= 0:
            return None
        return x, y, width, height

    def _position_card(self):
        if self._card is None or self._backdrop is None:
            return
        bh = self._backdrop.get_allocated_height()
        if bh <= 0:
            return
        rect = self._target_rect()
        if rect is None:
            align = Gtk.Align.CENTER
        else:
            _x, y, _w, h = rect
            target_center_y = y + h / 2
            # Place the card on the opposite half so the arrow has room.
            align = Gtk.Align.START if target_center_y > bh * 0.5 else Gtk.Align.END
        if self._card.get_valign() != align:
            self._card.set_valign(align)
            self._card.queue_resize()
            if self.overlay is not None:
                self.overlay.queue_resize()

    def _on_draw(self, area, cr):
        if not self._active:
            return False
        width = area.get_allocated_width()
        height = area.get_allocated_height()
        if width <= 0 or height <= 0:
            return False

        rect = self._target_rect()
        dim = (0.0, 0.0, 0.0, 0.58)
        if rect is None:
            cr.set_source_rgba(*dim)
            cr.rectangle(0, 0, width, height)
            cr.fill()
            return False

        x, y, w, h = rect
        if y > 0:
            cr.set_source_rgba(*dim)
            cr.rectangle(0, 0, width, y)
            cr.fill()
        if height > y + h:
            cr.set_source_rgba(*dim)
            cr.rectangle(0, y + h, width, height - (y + h))
            cr.fill()
        if x > 0:
            cr.set_source_rgba(*dim)
            cr.rectangle(0, y, x, h)
            cr.fill()
        if width > x + w:
            cr.set_source_rgba(*dim)
            cr.rectangle(x + w, y, width - (x + w), h)
            cr.fill()

        accent = theme.rgba(theme.color('accent'))
        cr.set_source_rgba(*accent)
        cr.set_line_width(3)
        _rounded_rect(cr, x, y, w, h, 10)
        cr.stroke()

        # Arrow from the card to the highlighted area
        if self._card is not None:
            pos = _translate(self._card, area)
            if pos is not None:
                cx, cy = pos
                cw = self._card.get_allocated_width()
                ch = self._card.get_allocated_height()
                tx, ty = x + w / 2.0, y + h / 2.0
                sx = min(max(tx, cx), cx + cw)
                sy = min(max(ty, cy), cy + ch)
                if x <= sx <= x + w and y <= sy <= y + h:
                    # The card overlaps the target: aim at the nearest target edge
                    # from the card centre and start outside the target.
                    ccx, ccy = cx + cw / 2.0, cy + ch / 2.0
                    candidates = [
                        (abs(ccx - x), x, min(max(ccy, y), y + h), -1, 0),
                        (abs((x + w) - ccx), x + w, min(max(ccy, y), y + h), 1, 0),
                        (abs(ccy - y), min(max(ccx, x), x + w), y, 0, -1),
                        (abs((y + h) - ccy), min(max(ccx, x), x + w), y + h, 0, 1),
                    ]
                    _dist, ex, ey, dx, dy = min(candidates, key=lambda c: c[0])
                    sx = min(max(ex + dx * 36.0, 8.0), width - 8.0)
                    sy = min(max(ey + dy * 36.0, 8.0), height - 8.0)
                else:
                    ex, ey = _segment_rect_entry(sx, sy, tx, ty, x, y, w, h)
                cr.set_source_rgba(*accent)
                cr.set_line_width(4)
                cr.move_to(sx, sy)
                cr.line_to(ex, ey)
                cr.stroke()

                angle = math.atan2(ey - sy, ex - sx)
                size = 15.0
                cr.move_to(ex, ey)
                cr.line_to(ex - size * math.cos(angle - math.pi / 7),
                           ey - size * math.sin(angle - math.pi / 7))
                cr.line_to(ex - size * math.cos(angle + math.pi / 7),
                           ey - size * math.sin(angle + math.pi / 7))
                cr.close_path()
                cr.fill()
        return False
