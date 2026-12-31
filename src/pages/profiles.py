import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib
import os
import json
import tempfile
import threading

from src import brand
from src import locale_mgr
from src.locale_mgr import tr
from src.dialogs import ProfileCreatorDialog
from src import theme
from src.utils import profile_service_labels, _config_data
from src.unit_states import is_enableable, is_disableable


def _write_unique_json(directory, base_name, data, indent=2):
    """Atomically write data to a new uniquely named JSON file.

    The content is written to a temporary file and then linked into place;
    os.link fails if another worker or process already picked the same name,
    in which case the next suffix is tried.  No partially written file is
    ever visible and existing profiles are never overwritten.
    """
    os.makedirs(directory, exist_ok=True)
    base = base_name or "custom"
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        counter = 0
        while True:
            filename = f"{base}.json" if counter == 0 else f"{base}-{counter}.json"
            fpath = os.path.join(directory, filename)
            try:
                os.link(tmp_path, fpath)
                return fpath
            except FileExistsError:
                counter += 1
            except OSError:
                try:
                    fd_dst = os.open(fpath, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                except FileExistsError:
                    counter += 1
                    continue
                os.close(fd_dst)
                try:
                    os.replace(tmp_path, fpath)
                except Exception:
                    try:
                        os.unlink(fpath)
                    except OSError:
                        pass
                    raise
                return fpath
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

class ProfilesPage:
    def __init__(self, controller):
        self.controller = controller
        self.window = controller.window
        self.manager = controller.manager
        self.set_status = controller.set_status
        self._ensure_auth = controller._ensure_auth
        self._calculate_profile_savings = controller._calculate_profile_savings
        self.load_all = controller.load_all
        self._alive = True
        self._savings_generation = 0
        self._savings_labels = {}

    def shutdown(self):
        self._alive = False
        self._savings_generation += 1

    def load_profile_savings(self):
        self._savings_generation += 1
        generation = self._savings_generation
        profiles = dict(self.profiles_data)

        def task():
            try:
                savings = {p_id: self._calculate_profile_savings(info)
                           for p_id, info in profiles.items()}
                error = None
            except Exception as e:
                savings, error = {}, e
            GLib.idle_add(self._apply_profile_savings, generation, savings, error)

        threading.Thread(target=task, daemon=True).start()

    def _apply_profile_savings(self, generation, savings, error):
        if not self._alive or generation != self._savings_generation:
            return False
        if error is not None:
            return False
        for p_id, value in savings.items():
            lbl = self._savings_labels.get(p_id)
            if lbl is None:
                continue
            if value > 0.05:
                lbl.set_markup(f"{tr('tahmini_saving')}: <span foreground='{theme.color('success')}' weight='bold'>~{value:.1f}s</span>")
            else:
                lbl.set_text(f"{tr('tahmini_saving')}: < 0.1s")
        return False

    def build_page_profiles(self):
        main_scrolled = Gtk.ScrolledWindow()
        main_scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        main_scrolled.add(box)
        
        lbl_title = Gtk.Label(xalign=0)
        lbl_title.set_text(tr("profiller_title"))
        lbl_title.get_style_context().add_class("content-title")
        self.title_label = lbl_title
        box.pack_start(lbl_title, False, False, 0)
        
        lbl_sub = Gtk.Label(xalign=0)
        lbl_sub.set_text(tr("profiller_subtitle"))
        lbl_sub.get_style_context().add_class("content-subtitle")
        box.pack_start(lbl_sub, False, False, 0)
        
        grid = Gtk.Grid(column_spacing=16, row_spacing=16, column_homogeneous=True)
        self.profiles_grid = grid
        box.pack_start(grid, False, False, 0)
        
        lang = locale_mgr.LANG
        labels = profile_service_labels()
        self.profiles_data = {}
        for p_id, p_info in _config_data.get("profiles", {}).items():
            self.profiles_data[p_id] = {
                "name": p_info.get(f"name_{lang}", p_info.get("name_tr", p_id)),
                "icon": p_info["icon"],
                "desc": p_info.get(f"description_{lang}", p_info.get("description_tr", "")),
                "services": p_info["services"]
            }
        
        col = 0
        for p_id, p_info in self.profiles_data.items():
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("profile-card")
            card.set_hexpand(True)
            
            h_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            img = Gtk.Image.new_from_icon_name(p_info["icon"] + "-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
            img.set_pixel_size(20)
            img.get_style_context().add_class("profile-icon")
            h_box.pack_start(img, False, False, 0)
            
            lbl_pname = Gtk.Label(xalign=0)
            lbl_pname.set_text(p_info["name"])
            lbl_pname.get_style_context().add_class("profile-title")
            h_box.pack_start(lbl_pname, True, True, 0)
            card.pack_start(h_box, False, False, 0)
            
            vbox_checklist = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            vbox_checklist.set_margin_top(6)
            vbox_checklist.set_margin_bottom(6)
            
            for svc_name, action in p_info["services"].items():
                friendly_name = labels.get(svc_name) or svc_name
                safe_label = GLib.markup_escape_text(friendly_name)
                lbl_item = Gtk.Label(xalign=0)
                lbl_item.get_style_context().add_class("profile-desc")
                if action == "enable":
                    lbl_item.set_markup(f"<span foreground='{theme.color('success')}'>✔</span>  {safe_label}")
                else:
                    lbl_item.set_markup(f"<span foreground='{theme.color('muted')}'>✘</span>  {safe_label}")
                vbox_checklist.pack_start(lbl_item, False, False, 0)
            
            card.pack_start(vbox_checklist, True, True, 0)
            
            # Estimated savings are calculated in a background thread
            lbl_saving = Gtk.Label(xalign=0)
            lbl_saving.get_style_context().add_class("dim-label")
            lbl_saving.set_text(f"{tr('tahmini_saving')}: ...")
            lbl_saving.set_margin_bottom(4)
            self._savings_labels[p_id] = lbl_saving
            card.pack_start(lbl_saving, False, False, 0)
            
            btn_apply = Gtk.Button(label=tr("profili_apply"))
            btn_apply.connect("clicked", self._on_apply_profile_clicked, p_id)
            card.pack_start(btn_apply, False, False, 0)
            
            grid.attach(card, col, 0, 1, 1)
            col += 1
            
        lbl_custom_title = Gtk.Label(xalign=0)
        lbl_custom_title.set_text(tr("user_custom_profilleri"))
        lbl_custom_title.get_style_context().add_class("card-title")
        h_custom_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        h_custom_bar.set_margin_top(20)
        h_custom_bar.pack_start(lbl_custom_title, True, True, 0)
        box.pack_start(h_custom_bar, False, False, 0)
        
        btn_save_curr = Gtk.Button(label=tr("mevcut_durumu_save"))
        self.btn_save_current = btn_save_curr
        btn_save_curr.connect("clicked", self._on_save_custom_profile_clicked)
        h_custom_bar.pack_start(btn_save_curr, False, False, 0)
        
        btn_create_custom = Gtk.Button(label=tr("yeni_custom_profile_btn"))
        btn_create_custom.connect("clicked", self._on_create_custom_profile_clicked)
        h_custom_bar.pack_start(btn_create_custom, False, False, 0)
        
        self.custom_profiles_listbox = Gtk.ListBox()
        self.custom_profiles_listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.custom_profiles_listbox.get_style_context().add_class("boxed-list")
        box.pack_start(self.custom_profiles_listbox, False, False, 0)
        
        # Restore Points (Backups)
        lbl_backup_title = Gtk.Label(xalign=0)
        lbl_backup_title.set_text(tr("system_restore_yukleme_noktalari"))
        lbl_backup_title.get_style_context().add_class("card-title")
        h_backup_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        h_backup_bar.set_margin_top(20)
        h_backup_bar.pack_start(lbl_backup_title, True, True, 0)
        box.pack_start(h_backup_bar, False, False, 0)
        
        btn_create_backup = Gtk.Button(label=tr("yeni_backup_noktasi_btn"))
        self.btn_create_backup = btn_create_backup
        btn_create_backup.connect("clicked", self._on_create_backup_clicked)
        h_backup_bar.pack_start(btn_create_backup, False, False, 0)
        
        self.backups_listbox = Gtk.ListBox()
        self.backups_listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.backups_listbox.get_style_context().add_class("boxed-list")
        box.pack_start(self.backups_listbox, False, False, 0)
        
        main_scrolled.show_all()
        return main_scrolled

    def get_custom_profiles_dir(self):
        new_path = brand.config_path("profiles")
        os.makedirs(new_path, exist_ok=True)
        return new_path

    def load_profiles_page(self):
        for child in self.custom_profiles_listbox.get_children():
            self.custom_profiles_listbox.remove(child)
            
        p_dir = self.get_custom_profiles_dir()
        files = [f for f in os.listdir(p_dir) if f.endswith(".json")]
        
        if not files:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label()
            lbl.set_text(tr('no_custom_profiles'))
            lbl.get_style_context().add_class("dim-label")
            lbl.set_margin_top(16)
            lbl.set_margin_bottom(16)
            row.add(lbl)
            self.custom_profiles_listbox.add(row)
        else:
            for fname in files:
                fpath = os.path.join(p_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        p_info = json.load(f)
                    
                    row = Gtk.ListBoxRow()
                    
                    h_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                    row.add(h_box)
                    
                    img = Gtk.Image.new_from_icon_name("view-list-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
                    h_box.pack_start(img, False, False, 0)
                    
                    v_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    lbl_name = Gtk.Label(xalign=0)
                    lbl_name.set_text(p_info['name'])
                    lbl_name.get_style_context().add_class("row-title")
                    v_box.pack_start(lbl_name, False, False, 0)
                    
                    count = len(p_info["services"])
                    lbl_desc = Gtk.Label(xalign=0)
                    lbl_desc.set_text(f"{count} {tr('service_kurali')}")
                    lbl_desc.get_style_context().add_class("dim-label")
                    v_box.pack_start(lbl_desc, False, False, 0)
                    
                    h_box.pack_start(v_box, True, True, 0)
                    
                    btn_apply = Gtk.Button(label=tr("apply"))
                    btn_apply.set_valign(Gtk.Align.CENTER)
                    btn_apply.connect("clicked", self._on_apply_custom_profile_clicked, fpath)
                    h_box.pack_start(btn_apply, False, False, 6)
                    
                    btn_del = Gtk.Button()
                    btn_del.get_style_context().add_class("flat")
                    btn_del.set_valign(Gtk.Align.CENTER)
                    img_del = Gtk.Image.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.BUTTON)
                    btn_del.set_image(img_del)
                    btn_del.connect("clicked", self._on_delete_custom_profile_clicked, fpath)
                    h_box.pack_start(btn_del, False, False, 0)
                    
                    self.custom_profiles_listbox.add(row)
                except Exception:
                    pass
        self.custom_profiles_listbox.show_all()
        
        # Load backups
        for child in self.backups_listbox.get_children():
            self.backups_listbox.remove(child)
            
        backups = self.manager.get_backups()
        if not backups:
            row = Gtk.ListBoxRow()
            lbl = Gtk.Label()
            lbl.set_text(tr('no_backups_found'))
            lbl.get_style_context().add_class("dim-label")
            lbl.set_margin_top(16)
            lbl.set_margin_bottom(16)
            row.add(lbl)
            self.backups_listbox.add(row)
        else:
            for b in backups:
                fpath = b["filepath"]
                row = Gtk.ListBoxRow()
                
                h_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                row.add(h_box)
                
                img = Gtk.Image.new_from_icon_name("document-open-recent-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
                h_box.pack_start(img, False, False, 0)
                
                v_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                lbl_name = Gtk.Label(xalign=0)
                lbl_name.set_text(b['name'])
                lbl_name.get_style_context().add_class("row-title")
                v_box.pack_start(lbl_name, False, False, 0)
                
                count = len(b["services"])
                lbl_desc = Gtk.Label(xalign=0)
                lbl_desc.set_text(f"{count} {tr('hizmetin_yedegi')}")
                lbl_desc.get_style_context().add_class("dim-label")
                v_box.pack_start(lbl_desc, False, False, 0)
                
                h_box.pack_start(v_box, True, True, 0)
                
                btn_restore = Gtk.Button(label=tr("restore_load"))
                btn_restore.set_valign(Gtk.Align.CENTER)
                btn_restore.connect("clicked", self._on_restore_backup_clicked, fpath)
                h_box.pack_start(btn_restore, False, False, 6)
                
                btn_del = Gtk.Button()
                btn_del.set_valign(Gtk.Align.CENTER)
                btn_del.get_style_context().add_class("flat")
                img_del = Gtk.Image.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.BUTTON)
                btn_del.set_image(img_del)
                btn_del.connect("clicked", self._on_delete_backup_clicked, fpath)
                h_box.pack_start(btn_del, False, False, 0)
                
                self.backups_listbox.add(row)
        self.backups_listbox.show_all()
        self.load_profile_savings()

    def _on_create_backup_clicked(self, button):
        btn = getattr(self, "btn_create_backup", None)
        if btn is not None:
            btn.set_sensitive(False)
        self.set_status(tr("backup_creating"))

        def task():
            try:
                ok, msg = self.manager.create_backup()
            except Exception as e:
                ok, msg = False, str(e)
            GLib.idle_add(done, ok, msg)

        def done(ok, msg):
            current = getattr(self.controller, "profiles_page", None)
            if self is current:
                if btn is not None:
                    btn.set_sensitive(True)
                if ok:
                    self.load_profiles_page()
            elif ok and current is not None:
                current.load_profiles_page()
            if ok:
                self.set_status(tr("backup_olusturuldu"))
            else:
                self.set_status(f"{tr('error')}: {msg}")
            return False

        threading.Thread(target=task, daemon=True).start()

    def _on_restore_backup_clicked(self, button, fpath):
        dlg = Gtk.MessageDialog(
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=tr("backup_don_soru")
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        dlg.format_secondary_text(tr("backup_don_description"))
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        if resp != Gtk.ResponseType.YES:
            return
            
        if not self._ensure_auth():
            self.set_status(tr("auth_cancel"))
            return
            
        loader = Gtk.Dialog(title=tr("backup_restore_yukleniyor"), transient_for=self.window, modal=True)
        loader.set_default_size(320, 140)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_start(18)
        box.set_margin_end(18)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        loader.get_content_area().add(box)
        
        lbl = Gtk.Label(label=tr("backup_yukleniyor_bekleyin"))
        box.pack_start(lbl, False, False, 0)
        
        spinner = Gtk.Spinner()
        box.pack_start(spinner, True, True, 0)
        spinner.start()
        loader.show_all()
        
        def task():
            try:
                ok, msg = self.manager.restore_backup(fpath)
            except Exception as e:
                ok, msg = False, str(e)
            GLib.idle_add(done, ok, msg)

        def done(ok, msg):
            spinner.stop()
            loader.destroy()
            self.set_status(msg)
            if ok:
                self.load_all()
                self.load_profiles_page()
            else:
                err = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.NONE,
                    text=tr("error"),
                )
                err.add_button(tr("ok"), Gtk.ResponseType.OK)
                err.format_secondary_text(msg)
                err.run()
                err.hide()
                GLib.idle_add(err.destroy)

        threading.Thread(target=task, daemon=True).start()

    def _on_delete_backup_clicked(self, button, fpath):
        dlg = Gtk.MessageDialog(
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=tr("backup_delete_soru")
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        if resp == Gtk.ResponseType.YES:
            try:
                os.remove(fpath)
                self.set_status(tr("backup_noktasi_deleted"))
                self.load_profiles_page()
            except Exception as e:
                self.set_status(f"{tr('error')}: {e}")

    def _on_apply_profile_clicked(self, button, p_id):
        p_info = self.profiles_data.get(p_id)
        if not p_info:
            return

        dlg = Gtk.MessageDialog(
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text=f"'{p_info['name']}' " + tr("profile_apply_soru")
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        dlg.format_secondary_text(tr("profile_apply_description"))
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        if resp != Gtk.ResponseType.YES:
            return

        self._start_profile_apply(p_info, show_already_dialog=True)

    def _on_apply_custom_profile_clicked(self, button, fpath):
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                p_info = json.load(f)
        except Exception as e:
            self.set_status(f"{tr('profile_okuma_hatasi')}{e}")
            return
        if (
            not isinstance(p_info, dict)
            or not isinstance(p_info.get("name"), str)
            or not isinstance(p_info.get("services"), dict)
        ):
            self.set_status(tr("profile_okuma_hatasi"))
            return

        dlg = Gtk.MessageDialog(
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text=f"'{p_info['name']}' " + tr("profile_apply_soru")
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        if resp != Gtk.ResponseType.YES:
            return

        self._start_profile_apply(p_info, show_already_dialog=False)

    def _start_profile_apply(self, p_info, show_already_dialog):
        services = dict(p_info.get("services", {}))

        def task():
            try:
                enabled_map = self.manager.get_unit_file_states()
                enable_list = []
                disable_list = []
                for svc, action in services.items():
                    if svc not in enabled_map:
                        continue
                    curr = enabled_map[svc]
                    if action == "enable" and is_enableable(curr):
                        enable_list.append(svc)
                    elif action == "disable" and is_disableable(curr):
                        disable_list.append(svc)

                all_deps = {}
                for svc in disable_list:
                    deps = self.manager.get_reverse_dependencies(svc)
                    filtered = [d for d in deps if d not in disable_list]
                    if filtered:
                        all_deps[svc] = filtered
                error = None
            except Exception as e:
                enable_list, disable_list, all_deps, error = [], [], {}, e
            GLib.idle_add(
                self._finish_profile_scan,
                enable_list, disable_list, all_deps, error, show_already_dialog
            )

        threading.Thread(target=task, daemon=True).start()

    def _finish_profile_scan(self, enable_list, disable_list, all_deps, error, show_already_dialog):
        if not self._alive:
            return False
        if error is not None:
            self.set_status(f"{tr('error')}: {error}")
            return False

        if not enable_list and not disable_list:
            self.set_status(tr("system_matching_durumda"))
            if show_already_dialog:
                info = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                    text=tr("profile_already_uygulanmis")
                )
                info.add_button(tr("ok"), Gtk.ResponseType.OK)
                info.format_secondary_text(tr("hizmetler_matching_detay"))
                info.run()
                info.hide()
                GLib.idle_add(info.destroy)
            return False

        if all_deps:
            dep_msg = tr("profile_apply_dependency_mesaji")
            for parent, kids in list(all_deps.items())[:5]:
                dep_msg += f"• {parent} ➔ {', '.join(kids[:3])}\n"
            if len(all_deps) > 5:
                dep_msg += tr("ve_daha_fazla_service").format(len(all_deps) - 5)

            dep_dlg = Gtk.MessageDialog(
                transient_for=self.window, modal=True,
                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE,
                text=tr("profile_dependency_uyarisi")
            )
            dep_dlg.add_button(tr("no"), Gtk.ResponseType.NO)
            dep_dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
            dep_dlg.format_secondary_text(dep_msg + "\n" + tr("continue_question"))
            dep_resp = dep_dlg.run()
            dep_dlg.hide()
            GLib.idle_add(dep_dlg.destroy)
            if dep_resp != Gtk.ResponseType.YES:
                return False

        if not self._ensure_auth():
            self.set_status(tr("auth_cancel"))
            return False

        self._run_profile_batch(enable_list, disable_list)
        return False

    def _run_profile_batch(self, enable_list, disable_list):
        loader = Gtk.Dialog(title=tr("profile_uygulaniyor"), transient_for=self.window, modal=True)
        loader.set_default_size(320, 140)
        
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_start(18)
        box.set_margin_end(18)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        loader.get_content_area().add(box)
        
        lbl = Gtk.Label(label=tr("profile_uygulaniyor_bekleyin"))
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
                    ok, msg = self.manager.apply_profile_batch(enable_list, disable_list)
            except Exception as e:
                ok, msg = False, str(e)
            GLib.idle_add(done, ok, msg)
            
        def done(ok, msg):
            spinner.stop()
            loader.destroy()
            self.set_status(msg)
            if ok:
                info = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                    text=tr("profile_basariyla_uygulandi")
                )
                info.add_button(tr("ok"), Gtk.ResponseType.OK)
                info.run()
                info.hide()
                GLib.idle_add(info.destroy)
                self.load_all()
            else:
                err = Gtk.MessageDialog(
                    transient_for=self.window, modal=True,
                    message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.NONE,
                    text=tr("profile_app_hatasi"),
                )
                err.add_button(tr("ok"), Gtk.ResponseType.OK)
                err.format_secondary_text(msg)
                err.run()
                err.hide()
                GLib.idle_add(err.destroy)
                
        threading.Thread(target=task, daemon=True).start()

    def _on_save_custom_profile_clicked(self, button):
        dialog = Gtk.Dialog(title=tr("profili_save_title"), transient_for=self.window, modal=True)
        dialog.add_button(tr("cancel"), Gtk.ResponseType.CANCEL)
        btn_save = dialog.add_button(tr("save"), Gtk.ResponseType.OK)
        btn_save.get_style_context().add_class("suggested-action")
        
        content = dialog.get_content_area()
        content.set_margin_start(12)
        content.set_margin_end(12)
        content.set_margin_top(12)
        content.set_margin_bottom(12)
        
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.pack_start(vbox, True, True, 0)
        
        lbl = Gtk.Label(label=tr("yeni_profile_name_girin"), xalign=0)
        vbox.pack_start(lbl, False, False, 0)
        
        entry = Gtk.Entry()
        entry.set_text(tr("custom_profilim"))
        vbox.pack_start(entry, False, False, 0)
        
        dialog.show_all()
        resp = dialog.run()
        p_name = entry.get_text().strip()
        dialog.destroy()
        
        if resp != Gtk.ResponseType.OK or not p_name:
            return
        if getattr(self, "_saving_profile", False):
            self.set_status(tr("profile_saving"))
            return
        self._saving_profile = True
        btn_save = getattr(self, "btn_save_current", None)
        if btn_save is not None:
            btn_save.set_sensitive(False)

        self.set_status(tr("profile_saving"))

        def task():
            try:
                enabled_map = self.manager.get_unit_file_states()
                from src.service_db import DESCRIPTIONS
                profile_services = {}
                for name, state in enabled_map.items():
                    if name in DESCRIPTIONS:
                        if state in ("enabled", "enabled-runtime"):
                            profile_services[name] = "enable"
                        elif state in ("disabled", "disabled-runtime"):
                            profile_services[name] = "disable"

                p_dir = self.get_custom_profiles_dir()
                safe_fname = "".join(c for c in p_name if c.isalnum() or c in ("-", "_")).lower()
                profile_data = {
                    "name": p_name,
                    "services": profile_services
                }
                _write_unique_json(p_dir, safe_fname, profile_data)
                error = None
            except Exception as e:
                error = e
            GLib.idle_add(done, error)

        def done(error):
            self._saving_profile = False
            current = getattr(self.controller, "profiles_page", None)
            if self is current:
                if btn_save is not None:
                    btn_save.set_sensitive(True)
                if error is None:
                    self.load_profiles_page()
            elif error is None and current is not None:
                current.load_profiles_page()
            if error is not None:
                self.set_status(f"{tr('kaydetme_hatasi')}{error}")
            else:
                self.set_status(f"'{p_name}' " + tr("profili_kaydedildi"))
            return False

        threading.Thread(target=task, daemon=True).start()

    def _on_delete_custom_profile_clicked(self, button, fpath):
        dlg = Gtk.MessageDialog(
            transient_for=self.window, modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=tr("delete_custom_profile_confirm")
        )
        dlg.add_button(tr("no"), Gtk.ResponseType.NO)
        dlg.add_button(tr("yes"), Gtk.ResponseType.YES)
        resp = dlg.run()
        dlg.hide()
        GLib.idle_add(dlg.destroy)
        if resp != Gtk.ResponseType.YES:
            return
        try:
            if os.path.exists(fpath):
                os.remove(fpath)
                self.set_status(tr("custom_profile_deleted"))
                self.load_profiles_page()
        except Exception as e:
            self.set_status(f"{tr('silme_hatasi')}{e}")

    def _on_create_custom_profile_clicked(self, button):
        dlg = ProfileCreatorDialog(self.window)
        response = dlg.run()
        
        if response == Gtk.ResponseType.OK:
            data, err = dlg.get_profile_data()
            dlg.hide()
            GLib.idle_add(dlg.destroy)
            
            if err:
                self.set_status(f"{tr('error')}: {err}")
                return
                
            p_dir = self.get_custom_profiles_dir()
            clean_name = "".join(c for c in data["name"] if c.isalnum() or c in (" ", "_", "-")).strip()
            base_name = clean_name.replace(" ", "_").lower()
            try:
                _write_unique_json(p_dir, base_name, data, indent=4)
                self.set_status(tr("custom_profile_olusturuldu").format(data['name']))
                self.load_profiles_page()
            except Exception as e:
                self.set_status(f"{tr('error')}: {e}")
        else:
            dlg.hide()
            GLib.idle_add(dlg.destroy)

    # --- Sidebar Row Selected ---
