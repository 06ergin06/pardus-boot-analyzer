import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf
import threading
import cairo
import datetime
import math
import os
import re

from src import theme
from src.locale_mgr import tr
from src.utils import parse_blame_time, SAFE_TO_DISABLE_SERVICES
from src.service_db import get_description
try:
    from gi.repository import Pango
except ImportError:
    class PangoFallback:
        EllipsizeMode = type('EllipsizeMode', (), {'END': 3})
    Pango = PangoFallback()

class AnalysisPage:
    def __init__(self, controller):
        self.controller = controller
        self.window = controller.window
        self.manager = controller.manager
        self.set_status = controller.set_status
        self._ensure_auth = controller._ensure_auth
        self.load_all = controller.load_all
        self._format_time = controller._format_time

    def build_page_analysis(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        
        lbl_title = Gtk.Label(xalign=0)
        lbl_title.set_text(tr("system_startup_analizi"))
        lbl_title.get_style_context().add_class("content-title")
        box.pack_start(lbl_title, False, False, 0)
        
        lbl_sub = Gtk.Label(xalign=0)
        lbl_sub.set_text(tr("analiz_sub_info"))
        lbl_sub.get_style_context().add_class("content-subtitle")
        box.pack_start(lbl_sub, False, False, 0)
        
        # Boot time: total plus one bar split into the boot phases
        self.card_boot = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=32)
        self.card_boot.get_style_context().add_class("card")
        box.pack_start(self.card_boot, False, False, 0)
        
        vbox_total = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox_total.set_valign(Gtk.Align.CENTER)
        self.card_boot.pack_start(vbox_total, False, False, 0)
        
        self.lbl_boot_val = Gtk.Label(xalign=0)
        self.lbl_boot_val.get_style_context().add_class("boot-time-value")
        self.lbl_boot_val.set_text("--")
        vbox_total.pack_start(self.lbl_boot_val, False, False, 0)
        
        lbl_total = Gtk.Label(xalign=0)
        lbl_total.get_style_context().add_class("dim-label")
        lbl_total.set_text(tr("toplam_boot"))
        vbox_total.pack_start(lbl_total, False, False, 0)
        
        vbox_phases = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        vbox_phases.set_valign(Gtk.Align.CENTER)
        self.card_boot.pack_start(vbox_phases, True, True, 0)
        
        self._phases = []
        self.phase_bar = Gtk.DrawingArea()
        self.phase_bar.set_size_request(-1, 14)
        self.phase_bar.set_has_tooltip(True)
        self.phase_bar.connect("draw", self._draw_phase_bar)
        self.phase_bar.connect("query-tooltip", self._on_phase_tooltip)
        vbox_phases.pack_start(self.phase_bar, False, False, 0)
        
        self.breakdown_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, homogeneous=True, spacing=12)
        vbox_phases.pack_start(self.breakdown_box, False, False, 0)
        
        h_split = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        box.pack_start(h_split, True, True, 0)
        
        # Side card - System Info & PDF Report
        self.card_sysinfo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.card_sysinfo.get_style_context().add_class("card")
        self.card_sysinfo.set_valign(Gtk.Align.START)
        h_split.pack_end(self.card_sysinfo, False, False, 0)
        
        lbl_sys_title = Gtk.Label(xalign=0)
        lbl_sys_title.set_text(tr("system_bilgileri"))
        lbl_sys_title.get_style_context().add_class("card-title")
        self.card_sysinfo.pack_start(lbl_sys_title, False, False, 0)
        
        self.sysinfo_grid = Gtk.Grid(column_spacing=12, row_spacing=6)
        self.card_sysinfo.pack_start(self.sysinfo_grid, False, False, 4)
        
        self.btn_pdf = Gtk.Button(label=tr("pdf_create"))
        self.btn_pdf.connect("clicked", self._on_pdf_clicked)
        self.card_sysinfo.pack_start(self.btn_pdf, False, False, 4)
        
        # Main card - Quick Optimization
        self.card_optimize = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.card_optimize.get_style_context().add_class("card")
        h_split.pack_start(self.card_optimize, True, True, 0)
        
        lbl_opt_title = Gtk.Label(xalign=0)
        lbl_opt_title.set_text(tr("startup_optimizasyonu"))
        lbl_opt_title.get_style_context().add_class("card-title")
        self.card_optimize.pack_start(lbl_opt_title, False, False, 0)
        
        lbl_opt_desc = Gtk.Label(xalign=0)
        lbl_opt_desc.set_text(tr('opt_sub_info'))
        lbl_opt_desc.get_style_context().add_class("dim-label")
        lbl_opt_desc.set_line_wrap(True)
        self.card_optimize.pack_start(lbl_opt_desc, False, False, 0)
        
        self.lbl_savings_val = Gtk.Label(xalign=0)
        self.lbl_savings_val.set_markup(f"{tr('savings_potansiyeli')}: <b>-- {tr('select_lbl')}</b>")
        self.card_optimize.pack_start(self.lbl_savings_val, False, False, 0)
        
        self.btn_quick_optimize = Gtk.Button(label=tr("tum_onerilenleri_disable"))
        self.btn_quick_optimize.get_style_context().add_class("suggested-action")
        self.btn_quick_optimize.connect("clicked", self._on_quick_optimize_clicked)
        self.card_optimize.pack_start(self.btn_quick_optimize, False, False, 4)
        
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.card_optimize.pack_start(scrolled, True, True, 0)
        
        self.opt_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        scrolled.add(self.opt_list_box)
        
        box.show_all()
        return box

    def _get_optimizable_services(self):
        try:
            enabled_map = self.manager.get_unit_file_states()
            blame_list, _ = self.manager.get_blame_data()
        except Exception:
            return [], 0.0
            
        optimizable_services = []
        total_savings_sec = 0.0
        
        for item in blame_list:
            name = item["name"]
            if name in SAFE_TO_DISABLE_SERVICES:
                enabled_state = enabled_map.get(name, "unknown")
                if enabled_state in ("enabled", "enabled-runtime"):
                    sec = parse_blame_time(item["time"])
                    desc, _service_type, suggestion = get_description(name)
                    optimizable_services.append({
                        "name": name,
                        "time_str": item["time"],
                        "seconds": sec,
                        "suggestion": (
                            suggestion or desc or tr("default_disable_suggestion")
                        )
                    })
                    total_savings_sec += sec
                    
        return optimizable_services, total_savings_sec

    def _boot_phases(self, full_text):
        """(index, name, time) of each phase in systemd-analyze output, in boot order."""
        names = {
            "firmware": tr("comp_firmware"),
            "loader": tr("comp_loader"),
            "kernel": tr("comp_kernel"),
            "initrd": tr("comp_initrd"),
            "userspace": tr("comp_userspace")
        }
        time_pattern = r"(\d+(?:\.\d+)?\s*(?:s|ms|min|m|h)(?:\s+\d+(?:\.\d+)?\s*(?:s|ms|min|m|h))*)"
        phases = []
        for i, (key, name) in enumerate(names.items()):
            match = re.search(time_pattern + r"\s*\(" + key + r"\)", full_text)
            if match:
                phases.append((i, name, match.group(1)))
        return phases

    def _phase_spans(self, width):
        """(index, name, time, x, w) of each phase on a bar of the given width."""
        total = sum(parse_blame_time(val) for _, _, val in self._phases)
        x = 0
        for i, name, val in self._phases:
            w = width * parse_blame_time(val) / total if total else 0
            yield i, name, val, x, w
            x += w

    def _draw_phase_bar(self, area, cr):
        width, height = area.get_allocated_width(), area.get_allocated_height()
        r = height / 2
        cr.arc(r, r, r, math.pi / 2, 3 * math.pi / 2)
        cr.arc(width - r, r, r, -math.pi / 2, math.pi / 2)
        cr.clip()
        for i, _name, _val, x, w in self._phase_spans(width):
            color = Gdk.RGBA()
            color.parse(theme.phase_colors()[i])
            Gdk.cairo_set_source_rgba(cr, color)
            gap = 2 if x + w < width - 1 else 0
            cr.rectangle(x, 0, max(w - gap, 1), height)
            cr.fill()

    def _on_phase_tooltip(self, area, px, _py, _keyboard, tooltip):
        width = area.get_allocated_width()
        for _i, name, val, x, w in self._phase_spans(width):
            if x <= px < x + w:
                tooltip.set_text(f"{name}: {self._format_time(val)} (%{100 * w / width:.0f})")
                return True
        return False

    def load_analysis_page(self):
        for child in self.breakdown_box.get_children():
            self.breakdown_box.remove(child)
            
        for child in self.sysinfo_grid.get_children():
            self.sysinfo_grid.remove(child)
            
        for child in self.opt_list_box.get_children():
            self.opt_list_box.remove(child)
            
        try:
            total_time, full_text = self.manager.get_total_boot_time()
            self.lbl_boot_val.set_text(self._format_time(total_time))
            
            self._phases = self._boot_phases(full_text)
            for i, name, val in self._phases:
                cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                lbl_name = Gtk.Label(xalign=0)
                lbl_name.set_markup(f"<span foreground='{theme.phase_colors()[i]}'>\u25cf</span> {GLib.markup_escape_text(name.split(' (')[0])}")
                lbl_name.set_ellipsize(Pango.EllipsizeMode.END)
                lbl_name.set_tooltip_text(name)
                cell.pack_start(lbl_name, False, False, 0)
                
                lbl_val = Gtk.Label(xalign=0, label=self._format_time(val))
                lbl_val.get_style_context().add_class("phase-value")
                cell.pack_start(lbl_val, False, False, 0)
                self.breakdown_box.pack_start(cell, True, True, 0)
            self.phase_bar.get_accessible().set_name(
                ", ".join(f"{name}: {self._format_time(val)}" for _, name, val in self._phases)
            )
            self.phase_bar.queue_draw()
            
            info = self.manager.get_system_info()
            sys_items = [
                (tr("sys_os"), info["os"]),
                (tr("sys_kernel"), info["kernel"]),
                (tr("sys_ram"), info["ram"]),
                (tr("sys_uptime"), info["uptime"])
            ]
            
            s_row = 0
            for label, value in sys_items:
                lbl_l = Gtk.Label(xalign=0)
                lbl_l.set_text(label)
                lbl_l.get_style_context().add_class("dim-label")
                self.sysinfo_grid.attach(lbl_l, 0, s_row, 1, 1)
                
                lbl_v = Gtk.Label(xalign=0, label=value)
                lbl_v.set_ellipsize(Pango.EllipsizeMode.END if hasattr(Pango, 'EllipsizeMode') else 3)
                self.sysinfo_grid.attach(lbl_v, 1, s_row, 1, 1)
                s_row += 1
                
            optimizable_services, total_savings_sec = self._get_optimizable_services()
            
            if total_savings_sec > 0:
                self.lbl_savings_val.set_markup(
                    f"{tr('savings_potansiyeli')}: <span foreground='{theme.color('success')}' weight='bold'>~{total_savings_sec:.2f} {tr('select_lbl')}</span>"
                )
                self.btn_quick_optimize.set_label(f"{tr('tum_onerilenleri_disable')} (+{total_savings_sec:.1f} {tr('seconds_gain')})")
                self.btn_quick_optimize.set_sensitive(True)
            else:
                self.lbl_savings_val.set_markup(f"{tr('savings_potansiyeli')}: <span color='{theme.color('muted')}'><b>0.00 {tr('select_lbl')}</b></span>")
                self.btn_quick_optimize.set_label(tr("system_optimize_edilmis"))
                self.btn_quick_optimize.set_sensitive(False)
                
            if optimizable_services:
                for item in optimizable_services:
                    name = item["name"]
                    time_str = item["time_str"]
                    suggestion_text = item["suggestion"]
                    
                    row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                    row_box.get_style_context().add_class("blame-row")
                    
                    vbox_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    row_box.pack_start(vbox_info, True, True, 0)
                    
                    btn_go = Gtk.Button(label=name)
                    btn_go.set_relief(Gtk.ReliefStyle.NONE)
                    btn_go.set_halign(Gtk.Align.START)
                    btn_go.get_style_context().add_class("service-link")
                    btn_go.connect("clicked", lambda b, n=name: self._go_to_service(n))
                    vbox_info.pack_start(btn_go, False, False, 0)
                    
                    lbl_suggestion = Gtk.Label(xalign=0)
                    lbl_suggestion.set_text(suggestion_text)
                    lbl_suggestion.get_style_context().add_class("dim-label")
                    lbl_suggestion.set_line_wrap(True)
                    vbox_info.pack_start(lbl_suggestion, False, False, 0)
                    
                    lbl_time = Gtk.Label(label=self._format_time(time_str))
                    lbl_time.get_style_context().add_class("badge-slow")
                    lbl_time.set_valign(Gtk.Align.CENTER)
                    row_box.pack_start(lbl_time, False, False, 0)
                    
                    btn_disable_one = Gtk.Button()
                    btn_disable_one.get_style_context().add_class("flat")
                    btn_disable_one.set_valign(Gtk.Align.CENTER)
                    img_dis = Gtk.Image.new_from_icon_name("system-shutdown-symbolic", Gtk.IconSize.BUTTON)
                    btn_disable_one.set_image(img_dis)
                    btn_disable_one.set_tooltip_text(tr("disable_single_tooltip"))
                    btn_disable_one.connect("clicked", lambda b, n=name: self._disable_single_service(n))
                    row_box.pack_start(btn_disable_one, False, False, 0)
                    
                    self.opt_list_box.pack_start(row_box, False, False, 0)

            else:
                lbl_empty = Gtk.Label()
                lbl_empty.set_text(tr("no_optimizable_services"))
                lbl_empty.get_style_context().add_class("dim-label")
                lbl_empty.set_line_wrap(True)
                lbl_empty.set_margin_top(16)
                self.opt_list_box.pack_start(lbl_empty, False, False, 0)
                
        except Exception as e:
            self.lbl_boot_val.set_text(tr("error"))
            lbl = Gtk.Label(label=tr("analysis_load_error").format(e))
            self.opt_list_box.pack_start(lbl, False, False, 0)
            
        self.card_boot.show_all()
        self.card_sysinfo.show_all()
        self.opt_list_box.show_all()

    def _go_to_service(self, service_name):
        self.controller.sidebar_listbox.select_row(self.controller.sidebar_listbox.get_row_at_index(2))
        self.controller.view_combo.set_active(0)
        self.controller.filter_combo.set_active(0)
        self.controller.service_type_combo.set_active(0)
        self.controller.search_entry.set_text("")
        
        def select_row():
            for i in range(len(self.controller.liststore)):
                if self.controller.liststore[i][0] == service_name:
                    self.controller.selection.select_path(Gtk.TreePath(i))
                    self.controller.treeview.scroll_to_cell(Gtk.TreePath(i), None, False, 0.5, 0.5)
                    break
            return False
            
        GLib.timeout_add(100, select_row)

    def _disable_single_service(self, name):
        dlg = Gtk.MessageDialog(
            parent=self.window, flags=Gtk.DialogFlags.MODAL,
            type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            message_format=tr("disable_single_confirm").format(name)
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        dlg.format_secondary_text(tr("disable_single_select"))
        
        self._add_command_expander(dlg, [
            (tr("action_boot_disable"), [f"disable {name}"]),
            (tr("action_simdi_stop"), [f"stop {name}"])
        ])
        
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        
        if resp == Gtk.ResponseType.YES:
            if not self._ensure_auth():
                self.set_status(tr("auth_cancel"))
                return
            self.set_status(tr("disable_single_doing").format(name))
            def task():
                ok1, msg1 = self.manager.disable_service(name)
                ok2, msg2 = self.manager.stop_service(name)
                msg = tr("disable_single_done").format(name) if ok1 and ok2 else tr("disable_single_err").format(msg1, msg2)
                GLib.idle_add(done, ok1 and ok2, msg)
                
            def done(ok, msg):
                self.set_status(msg)
                self.load_all()
                self.load_analysis_page()
                
            threading.Thread(target=task, daemon=True).start()

    def _on_quick_optimize_clicked(self, button):
        opt_svcs, _ = self._get_optimizable_services()
        services_to_disable = [s["name"] for s in opt_svcs]
                    
        if not services_to_disable:
            self.set_status(tr("kap_service_none"))
            return
            
        dlg = Gtk.MessageDialog(
            parent=self.window, flags=Gtk.DialogFlags.MODAL,
            type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            message_format=tr("quick_optimize_title")
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        
        svc_list_str = "\n".join(f"- {s}" for s in services_to_disable)
        dlg.format_secondary_text(tr("quick_optimize_select").format(svc_list_str))
        
        cmds = []
        for svc in services_to_disable:
            cmds.append(f"disable {svc}")
            cmds.append(f"stop {svc}")
        self._add_command_expander(dlg, [
            (tr("quick_optimize_title"), cmds)
        ])
        
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        
        if resp != Gtk.ResponseType.YES:
            return
            
        if not self._ensure_auth():
            self.set_status(tr("auth_cancel"))
            return
            
        self._run_quick_optimize_batch(services_to_disable)

    def _run_quick_optimize_batch(self, services_to_disable):
        loader = Gtk.Dialog(title=tr("quick_optimize_loader_title"), parent=self.window, flags=Gtk.DialogFlags.MODAL)
        loader.set_default_size(320, 140)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_start(18)
        box.set_margin_end(18)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        loader.get_content_area().add(box)
        
        lbl = Gtk.Label(label=tr("onerilenler_kapatiliyor_bekleyin"))
        box.pack_start(lbl, False, False, 0)
        
        spinner = Gtk.Spinner()
        box.pack_start(spinner, True, True, 0)
        spinner.start()
        
        loader.show_all()
        
        def task():
            self.manager.create_backup()
            ok, msg = self.manager.apply_profile_batch(enable_list=[], disable_list=services_to_disable)
            GLib.idle_add(done, ok, msg)
            
        def done(ok, msg):
            spinner.stop()
            loader.hide()
            GLib.idle_add(loader.destroy)
            self.set_status(msg)
            if ok:
                info = Gtk.MessageDialog(
                    parent=self.window, flags=Gtk.DialogFlags.MODAL,
                    type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                    message_format=tr("quick_optimize_done_title")
                )
                info.add_button(tr("ok"), Gtk.ResponseType.OK)
                info.format_secondary_text(tr("quick_optimize_done_select"))
                info.run()
                info.hide()
                GLib.idle_add(info.destroy)
                self.load_all()
                self.load_analysis_page()
            else:
                err = Gtk.MessageDialog(
                    parent=self.window, flags=Gtk.DialogFlags.MODAL,
                    type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.NONE,
                    message_format=tr("quick_optimize_err_title"),
                )
                err.add_button(tr("ok"), Gtk.ResponseType.OK)
                err.format_secondary_text(msg)
                err.run()
                err.hide()
                GLib.idle_add(err.destroy)
                
        threading.Thread(target=task, daemon=True).start()

    # --- PDF Report Generation (Cairo) ---
    def _on_pdf_clicked(self, button):
        dialog = Gtk.FileChooserDialog(
            title=tr("pdf_title"), parent=self.window,
            action=Gtk.FileChooserAction.SAVE,
            buttons=(tr("cancel"), Gtk.ResponseType.CANCEL, tr("save"), Gtk.ResponseType.ACCEPT)
        )
        dialog.get_widget_for_response(Gtk.ResponseType.ACCEPT).get_style_context().add_class("suggested-action")
        
        filter_pdf = Gtk.FileFilter()
        filter_pdf.set_name(tr("pdf_filter_name"))
        filter_pdf.add_mime_type("application/pdf")
        filter_pdf.add_pattern("*.pdf")
        dialog.add_filter(filter_pdf)
        
        dialog.set_current_folder(os.path.expanduser("~"))
        dialog.set_current_name(tr("pdf_default_filename"))
        dialog.set_do_overwrite_confirmation(True)
        
        resp = dialog.run()
        path = dialog.get_filename()
        dialog.hide()
        GLib.idle_add(dialog.destroy)
        
        if resp == Gtk.ResponseType.ACCEPT and path:
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            self.set_status(tr("pdf_olusturuluyor"))
            
            def task():
                try:
                    print_op = Gtk.PrintOperation()
                    print_op.set_export_filename(path)
                    print_op.connect("draw-page", self._draw_pdf_page)
                    print_op.set_n_pages(1)
                    GLib.idle_add(run_print_op, print_op)
                except Exception as e:
                    GLib.idle_add(self.set_status, f"{tr('pdf_hatasi')}{e}")
                    
            def run_print_op(print_op):
                try:
                    result = print_op.run(Gtk.PrintOperationAction.EXPORT, self.window)
                    if result == Gtk.PrintOperationResult.APPLY:
                        self.set_status(tr("pdf_saved").format(path))
                        info = Gtk.MessageDialog(
                            parent=self.window, flags=Gtk.DialogFlags.MODAL,
                            type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                            message_format=tr("pdf_done_title")
                        )
                        info.add_button(tr("ok"), Gtk.ResponseType.OK)
                        info.format_secondary_text(tr("pdf_done_select").format(path))
                        info.run()
                        info.hide()
                        GLib.idle_add(info.destroy)
                    else:
                        self.set_status(tr("pdf_tamamlanamadi"))
                except Exception as e:
                    self.set_status(f"{tr('pdf_hatasi')}{e}")
                    
            threading.Thread(target=task, daemon=True).start()

    def _draw_wrapped_text(self, cr, text, x, y, max_width, line_height):
        words = text.split(" ")
        lines = []
        current_line = []
        for word in words:
            test_line = " ".join(current_line + [word])
            extents = cr.text_extents(test_line)
            if extents.x_advance > max_width:
                if current_line:
                    lines.append(" ".join(current_line))
                    current_line = [word]
                else:
                    lines.append(word)
                    current_line = []
            else:
                current_line.append(word)
        if current_line:
            lines.append(" ".join(current_line))
            
        for line in lines:
            cr.move_to(x, y)
            cr.show_text(line)
            y += line_height
        return y

    def _draw_pdf_page(self, operation, context, page_nr):
        cr = context.get_cairo_context()
        
        cr.set_source_rgb(0.05, 0.5, 0.7)
        cr.rectangle(50, 50, 495, 45)
        cr.fill()
        
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(70, 78)
        cr.show_text(tr("pdf_baslik").upper())
        
        date_str = datetime.datetime.now().strftime("%d.%m.%Y %H:%M")
        cr.set_font_size(8)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.move_to(390, 76)
        cr.show_text(f"{tr('pdf_date')}: {date_str}")
        
        cr.set_source_rgb(0.2, 0.2, 0.2)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(50, 125)
        cr.show_text(tr("pdf_system_ozeti"))
        
        cr.set_source_rgb(0.8, 0.8, 0.8)
        cr.set_line_width(1)
        cr.move_to(50, 132)
        cr.line_to(545, 132)
        cr.stroke()
        
        info = self.manager.get_system_info()
        total_time, full_text = self.manager.get_total_boot_time()
        
        cr.set_source_rgb(0.3, 0.3, 0.3)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10)
        
        y = 150
        cr.move_to(60, y); cr.show_text(f"{tr('sys_os')} {info['os']}")
        cr.move_to(300, y); cr.show_text(f"{tr('sys_kernel')} {info['kernel']}")
        
        y = 170
        cr.move_to(60, y); cr.show_text(f"{tr('sys_ram')} {info['ram']}")
        cr.move_to(300, y); cr.show_text(f"{tr('sys_uptime')} {info['uptime']}")
        
        y = 190
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.move_to(60, y); cr.show_text(f"{tr('toplam_boot')}: {self._format_time(total_time)}")
        
        cr.set_source_rgb(0.2, 0.2, 0.2)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(50, 230)
        cr.show_text(tr("pdf_boot_asamalari"))
        
        cr.set_source_rgb(0.8, 0.8, 0.8)
        cr.move_to(50, 237)
        cr.line_to(545, 237)
        cr.stroke()
        
        y = 255
        cr.set_source_rgb(0.3, 0.3, 0.3)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10)
        
        for _i, name, val in self._boot_phases(full_text):
            cr.move_to(70, y); cr.show_text(f"•  {name}:")
            cr.move_to(250, y); cr.show_text(self._format_time(val))
            y += 18
            
        cr.set_source_rgb(0.2, 0.2, 0.2)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(50, y + 15)
        cr.show_text(tr("pdf_yavas_hizmetler"))
        
        cr.set_source_rgb(0.8, 0.8, 0.8)
        cr.move_to(50, y + 22)
        cr.line_to(545, y + 22)
        cr.stroke()
        
        enabled_map = self.manager.get_unit_file_states()
        blame_list, _ = self.manager.get_blame_data()
        
        y += 38
        cr.set_source_rgb(0.3, 0.3, 0.3)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10)
        
        for item in blame_list[:5]:
            cr.move_to(70, y); cr.show_text(f"•  {item['name']}:")
            cr.move_to(350, y); cr.show_text(self._format_time(item['time']))
            y += 16
            
        cr.set_source_rgb(0.2, 0.2, 0.2)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12)
        cr.move_to(50, y + 15)
        cr.show_text(tr("pdf_opt_onerileri"))
        
        cr.set_source_rgb(0.8, 0.8, 0.8)
        cr.move_to(50, y + 22)
        cr.line_to(545, y + 22)
        cr.stroke()
        
        optimizable_services, total_savings_sec = self._get_optimizable_services()
        y += 40
        cr.set_source_rgb(0.3, 0.3, 0.3)
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10)
        
        if total_savings_sec > 0:
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_source_rgb(0.1, 0.5, 0.3)
            cr.move_to(60, y)
            cr.show_text(f"{tr('savings_potansiyeli')}: ~{total_savings_sec:.2f} {tr('select_gained_lbl')}")
            cr.set_source_rgb(0.3, 0.3, 0.3)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            
            y += 20
            remaining = len(optimizable_services)
            for i, item in enumerate(optimizable_services):
                if y > 710:
                    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                    cr.move_to(70, y)
                    more_count = remaining - i
                    msg = tr("pdf_ve_other_oneriler").format(more_count)
                    cr.show_text(msg)
                    break
                
                cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
                cr.move_to(70, y); cr.show_text(f"- {item['name']} ({self._format_time(item['time_str'])})")
                cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
                y += 14
                
                # Draw wrapped suggestion text dynamically to prevent clipping and line overflow
                y = self._draw_wrapped_text(cr, item['suggestion'], 85, y, 440, 14)
                y += 8
        else:
            cr.move_to(60, y)
            cr.show_text(tr("pdf_no_opt"))
            y += 20
            
        cr.set_source_rgb(0.6, 0.6, 0.6)
        cr.set_font_size(8)
        cr.move_to(50, 780)
        cr.line_to(545, 780)
        cr.stroke()
        cr.move_to(50, 792)
        cr.show_text(tr("pdf_footer"))
        cr.move_to(480, 792)
        cr.show_text(tr("pdf_sayfa_1_1"))

    # --- Page 2: Autostart ---

    def _add_command_expander(self, dialog, options):
        expander = Gtk.Expander(label=tr("calistirilacak_komutlar"))
        expander.set_margin_start(12)
        expander.set_margin_end(12)
        expander.set_margin_bottom(12)
        
        cmd_lines = []
        for group_title, cmds in options:
            if len(options) > 1:
                cmd_lines.append(f"<b>• {group_title}:</b>")
                prefix = "  "
            else:
                prefix = ""
            for cmd in cmds:
                cmd_lines.append(f"{prefix}sudo systemctl {cmd}")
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
