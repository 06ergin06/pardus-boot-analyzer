import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib
import threading
import math
import os
import re

from src import theme
from src.locale_mgr import tr
from src.report import write_report
from src.utils import parse_blame_time, SAFE_TO_DISABLE_SERVICES, add_command_expander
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
        self._load_generation = 0
        self._phases = []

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
        enabled_map = self.manager.get_unit_file_states()
        blame_list, _ = self.manager.get_blame_data()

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
        if width <= 0:
            return False
        for _i, name, val, x, w in self._phase_spans(width):
            if x <= px < x + w:
                tooltip.set_text(f"{name}: {self._format_time(val)} (%{100 * w / width:.0f})")
                return True
        return False

    def shutdown(self):
        self._load_generation += 1

    def _collect_data(self):
        total_time, full_text = self.manager.get_total_boot_time()
        info = self.manager.get_system_info()
        optimizable_error = None
        try:
            optimizable_services, total_savings_sec = self._get_optimizable_services()
        except Exception as e:
            optimizable_services, total_savings_sec = [], 0.0
            optimizable_error = str(e)
        return {
            "total_time": total_time,
            "phases": self._boot_phases(full_text),
            "info": info,
            "optimizable_services": optimizable_services,
            "total_savings_sec": total_savings_sec,
            "optimizable_error": optimizable_error,
        }

    def load_analysis_page(self):
        self._load_generation += 1
        generation = self._load_generation

        def task():
            try:
                data = self._collect_data()
                error = None
            except Exception as e:
                data, error = None, e
            GLib.idle_add(self._apply_data, generation, data, error)

        threading.Thread(target=task, daemon=True).start()

    def _apply_data(self, generation, data, error):
        if generation != self._load_generation:
            return False

        for child in self.breakdown_box.get_children():
            self.breakdown_box.remove(child)

        for child in self.sysinfo_grid.get_children():
            self.sysinfo_grid.remove(child)

        for child in self.opt_list_box.get_children():
            self.opt_list_box.remove(child)

        if error is not None:
            self.lbl_boot_val.set_text(tr("error"))
            self._phases = []
            self.phase_bar.get_accessible().set_name("")
            self.phase_bar.queue_draw()
            self.lbl_savings_val.set_markup(f"{tr('savings_potansiyeli')}: <b>-- {tr('select_lbl')}</b>")
            self.btn_quick_optimize.set_label(tr("error"))
            self.btn_quick_optimize.set_sensitive(False)
            lbl = Gtk.Label(label=tr("analysis_load_error").format(error))
            self.opt_list_box.pack_start(lbl, False, False, 0)
        else:
            self.lbl_boot_val.set_text(self._format_time(data["total_time"]))

            self._phases = data["phases"]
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

            info = data["info"]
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

            optimizable_services = data["optimizable_services"]
            total_savings_sec = data["total_savings_sec"]
            optimizable_error = data.get("optimizable_error")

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
                if optimizable_error is not None:
                    self.btn_quick_optimize.set_label(tr("error"))

            if optimizable_error is not None:
                lbl_empty = Gtk.Label(label=tr("analysis_load_error").format(optimizable_error))
                lbl_empty.get_style_context().add_class("error-text")
                lbl_empty.set_line_wrap(True)
                lbl_empty.set_margin_top(16)
                self.opt_list_box.pack_start(lbl_empty, False, False, 0)
            elif optimizable_services:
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

        self.card_boot.show_all()
        self.card_sysinfo.show_all()
        self.opt_list_box.show_all()
        return False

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
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=tr("disable_single_confirm").format(name)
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
                try:
                    ok1, msg1 = self.manager.disable_service(name)
                    ok2, msg2 = self.manager.stop_service(name)
                    msg = tr("disable_single_done").format(name) if ok1 and ok2 else tr("disable_single_err").format(msg1, msg2)
                except Exception as e:
                    ok1, ok2, msg = False, False, str(e)
                GLib.idle_add(done, ok1 and ok2, msg)

            def done(ok, msg):
                self.set_status(msg)
                self.load_all()
                
            threading.Thread(target=task, daemon=True).start()

    def _on_quick_optimize_clicked(self, button):
        self.btn_quick_optimize.set_sensitive(False)

        def task():
            try:
                opt_svcs, _ = self._get_optimizable_services()
                error = None
            except Exception as e:
                opt_svcs, error = [], e
            GLib.idle_add(self._show_quick_optimize_dialog, opt_svcs, error)

        threading.Thread(target=task, daemon=True).start()

    def _show_quick_optimize_dialog(self, opt_svcs, error):
        if self is not getattr(self.controller, "analysis_page", None):
            return False
        self.btn_quick_optimize.set_sensitive(True)
        if error is not None:
            self.set_status(f"{tr('error')}: {error}")
            return False
        services_to_disable = [s["name"] for s in opt_svcs]

        if not services_to_disable:
            self.set_status(tr("kap_service_none"))
            self.btn_quick_optimize.set_sensitive(False)
            return False

        dlg = Gtk.MessageDialog(
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=tr("quick_optimize_title")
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
            return False

        if not self._ensure_auth():
            self.set_status(tr("auth_cancel"))
            return False

        self._run_quick_optimize_batch(services_to_disable)
        return False

    def _run_quick_optimize_batch(self, services_to_disable):
        loader = Gtk.Dialog(title=tr("quick_optimize_loader_title"), transient_for=self.window, modal=True)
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
            try:
                backup_ok, backup_msg = self.manager.create_backup()
                if not backup_ok:
                    ok, msg = False, tr("backup_failed").format(backup_msg)
                else:
                    ok, msg = self.manager.apply_profile_batch(
                        enable_list=[], disable_list=services_to_disable, stop_disabled=True
                    )
            except Exception as e:
                ok, msg = False, str(e)
            GLib.idle_add(done, ok, msg)
            
        def done(ok, msg):
            spinner.stop()
            loader.hide()
            GLib.idle_add(loader.destroy)
            self.set_status(msg)
            if ok:
                info = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                    text=tr("quick_optimize_done_title")
                )
                info.add_button(tr("ok"), Gtk.ResponseType.OK)
                info.format_secondary_text(tr("quick_optimize_done_select"))
                info.run()
                info.hide()
                GLib.idle_add(info.destroy)
                self.load_all()
            else:
                err = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.NONE,
                    text=tr("quick_optimize_err_title"),
                )
                err.add_button(tr("ok"), Gtk.ResponseType.OK)
                err.format_secondary_text(msg)
                err.run()
                err.hide()
                GLib.idle_add(err.destroy)
                
        threading.Thread(target=task, daemon=True).start()

    # --- PDF Report ---
    def _on_pdf_clicked(self, button):
        dialog = Gtk.FileChooserDialog(
            title=tr("pdf_title"), transient_for=self.window,
            action=Gtk.FileChooserAction.SAVE
        )
        dialog.add_buttons(tr("cancel"), Gtk.ResponseType.CANCEL,
                            tr("save"), Gtk.ResponseType.ACCEPT)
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
                    write_report(path, self._report_data())
                    GLib.idle_add(done)
                except Exception as e:
                    GLib.idle_add(self.set_status, f"{tr('pdf_hatasi')}{e}")
                    
            def done():
                self.set_status(tr("pdf_saved").format(path))
                info = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                    text=tr("pdf_done_title")
                )
                info.add_button(tr("ok"), Gtk.ResponseType.OK)
                info.format_secondary_text(tr("pdf_done_select").format(path))
                info.run()
                info.hide()
                GLib.idle_add(info.destroy)
                    
            threading.Thread(target=task, daemon=True).start()

    def _report_data(self):
        total_time, full_text = self.manager.get_total_boot_time()
        optimizable, savings = self._get_optimizable_services()
        return {
            "info": self.manager.get_system_info(),
            "total_time": total_time,
            "phases": self._boot_phases(full_text),
            "blame": self.manager.get_blame_data()[0],
            "optimizable": optimizable,
            "savings": savings,
            "format_time": self._format_time,
        }

    # --- Page 2: Autostart ---

    def _add_command_expander(self, dialog, options):
        add_command_expander(dialog, options)
