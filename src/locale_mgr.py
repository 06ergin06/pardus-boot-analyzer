import os
import json

from src import brand

CONFIG_DIR = brand.config_dir()
CONFIG_PATH = brand.config_path("config.json")

# Default: auto-detect language from system environment variables
LANG = "tr"
try:
    locale_value = (
        os.environ.get("LC_ALL")
        or os.environ.get("LC_MESSAGES")
        or os.environ.get("LANG")
        or "tr"
    )
    sys_lang = locale_value.split(".")[0].split("_")[0].lower()
    if sys_lang in ("en", "tr"):
        LANG = sys_lang
except Exception:
    pass

# Load saved language preference if exists
if os.path.exists(CONFIG_PATH):
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
            if cfg.get("lang") in ("en", "tr"):
                LANG = cfg["lang"]
    except Exception:
        pass

def save_lang_pref(lang):
    global LANG
    LANG = lang
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        data = {}
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    data = loaded
            except Exception:
                data = {}
        data["lang"] = lang
        import tempfile
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".json", dir=CONFIG_DIR)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, CONFIG_PATH)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
    except Exception:
        pass
    init_locale(lang)

FALLBACK_DICT = {   'en': {   'about': 'About',
              'about_comments': 'BootFN — Boot Faster Now. Analyze system boot time and optimize systemd services.',
              'contributors': 'Contributors',
              'source_code': 'Source Code',
              'description': 'Description',
              'description_none': 'No description available.',
              'boot_ayari': 'Boot Config',
              'boot_calisacak': 'Will Start at Boot',
              'boot_calismayacak': 'Will Not Start at Boot',
              'boot_calistir': 'Start at Boot',
              'boot_calistirma': "Don't Start",
              'boot_kapatma_dep': 'Disabling this service at boot might affect the following dependent services:\n'
                                    '\n'
                                    '{dep_list_str}\n'
                                    '\n'
                                    'Do you want to proceed?',
              'boot_kapatma_soru': 'Do you want to disable this service at boot?',
              'boot_suresi': 'Boot Time',
              'boot_suresi_ozeti': 'Boot Time Summary',
              'name': 'Name',
              'sub_state': 'Sub State',
              'analiz_sub_info': 'Analyze your system boot time and manage recommended services safely.',
              'analysis_load_error': 'An error occurred while loading the analysis:\n{}',
              'default_disable_suggestion': 'Recommended to disable to speed up boot.',
              'autostart_subtitle': 'Manage applications configured to start automatically when your session begins.',
              'avahi_desc': 'Local Network Discovery (Avahi)',
              'bagimliliklar': 'Dependencies',
              'basariyla_kapatildi': 'successfully disabled.',
              'startup_optimizasyonu': 'Boot Optimization',
              'baslangica_eklendi': 'added to startup applications.',
              'baslatma_sorusu': 'starting this service in the current session.\n'
                                 'This service is not configured to run at boot.\n'
                                 '\n'
                                 'Do you want to both start it now and enable it for future boots?',
              'memory': 'Memory',
              'info_tip': '<b>Info:</b> <i>Boot Setup</i> determines if the service runs automatically when the '
                             'computer starts; <i>Current State</i> indicates if it is currently active in the '
                             'background.',
              'bluetooth_desc': 'Bluetooth Support',
              'kernel_surumu': 'Kernel Version',
              'double_way_baslatma': 'Dual Action Suggestion (Start)',
              'double_way_durdurma': 'Dual Action Suggestion (Stop)',
              'double_way_etkinlestirme': 'Dual Action Suggestion (Enable)',
              'double_way_kapatma': 'Dual Action Suggestion (Disable)',
              'comp_firmware': 'Firmware',
              'comp_initrd': 'Initrd (Early Boot)',
              'comp_kernel': 'Kernel',
              'comp_loader': 'Loader',
              'comp_userspace': 'Userspace',
              'cups_browsed_desc': 'Network Printer Discoverer',
              'cups_service_desc': 'Printer Service (CUPS)',
              'docker_desc': 'Docker Container Engine',
              'degistirilemez': 'Immutable',
              'devices': 'Devices',
              'other_islemler': 'Other Operations',
              'dolayli_indirekt': 'Indirect',
              'durdurma_sorusu': 'stopping this service in the current session.\n'
                                 'This service is configured to run at boot.\n'
                                 '\n'
                                 'Do you want to both stop it now and disable it for future boots?',
              'state': 'State',
              'state_bilinmiyor': 'Unknown state',
              'etkinlestirme_sorusu': 'enabling autostart for this service.\n'
                                      'This service is not currently running.\n'
                                      '\n'
                                      'Do you want to both enable it and start it now?',
              'yes': 'Yes',
              'no': 'No',
              'filter_active': 'Active',
              'filter_all': 'All States',
              'filter_disabled': 'Disabled',
              'filter_inactive': 'Inactive',
              'filter_masked': 'Masked',
              'firmware': 'Hardware (Firmware)',
              'delay': 'Delay',
              'delay_guncellendi': 'Delay time updated.',
              'gecis_yapiyor': 'Transitioning',
              'restore_load': 'Restore',
              'restore_yukleme_basarili': 'Selected backup successfully restored. You may need to restart the system.',
              'goz_at': 'Browse',
              'guncelleme_check': 'Check for Updates',
              'gunluk_kaydi': 'Logs',
              'error': 'Error',
              'error_dosya_none': 'Error: Filename not specified.',
              'error_log_auth': 'Authentication required to view logs...',
              'savings_potansiyeli': 'Speed-up Potential',
              'service_name': 'Service Name',
              'service_kapatiliyor': 'service is disabling...',
              'service_kapatma_dep': 'Disabling this service might affect the following dependent services:\n'
                                    '\n'
                                    '{dep_list_str}\n'
                                    '\n'
                                    'Do you want to proceed?',
              'service_kapatma_soru': 'Do you want to disable this service?',
              'service_kurali': 'service rules',
              'service_kurallari_lbl': 'Service Rules:',
              'service_kurallari_sub': 'On = Enabled, Off = Disabled',
              'service_listesi_guncellendi': 'Service list updated.',
              'service_count': 'services',
              'service_secilmedi': 'No Service Selected',
              'service_secilmedi_desc': 'Select a service from the list to view details.',
              'hizmetin_yedegi': 'services backed up',
              'hizmetler_subtitle': 'Manage, enable, or disable system services and hardware units.',
              'hizmetler_yukleniyor': 'Loading services...',
              'continue_question': 'Do you want to continue?',
              'failed_state': 'Failed',
              'hizmetler_matching_detay': 'The services startup configuration already matches this profile.',
              'ikisini_de_disable': 'Close Both (Recommended)',
              'cancel': 'Cancel',
              'islemci': 'Processor',
              'os_sistemi': 'Operating System',
              'kap_service_none': 'No services to disable found.',
              'kapatma_sorusu': 'disabling autostart for this service.\n'
                                'This service is currently running in the background.\n'
                                '\n'
                                'Do you want to both disable it at boot and stop it now?',
              'save': 'Save',
              'kaydetme_hatasi': 'Saving error: ',
              'kernel': 'Kernel',
              'komut': 'Command',
              'critical_service': 'CRITICAL SERVICE',
              'critical_maske_uyarisi': '\n'
                                      '\n'
                                      'This service is marked as CRITICAL for the system. Masking it might lead to '
                                      'system instability or boot failure!',
              'critical_uyari': '\n'
                              '\n'
                              'This service is marked as CRITICAL for the system. Masking it might make your system '
                              'unstable or unbootable!',
              'user_onerisi': 'USER SUGGESTION',
              'user_custom_profilleri': 'User Custom Profiles',
              'lisans': 'License: GPLv3',
              'loader': 'Bootloader (Loader)',
              'log_not_found': 'No log records found for this service.',
              'maske_sorusu': 'Do you want to mask this service?',
              'maskele': 'Mask',
              'maskelenmis_kapali': 'Masked (Off)',
              'maskeyi_remove': 'Unmask',
              'mevcut_durumu_save': 'Save Current State as Profile',
              'modem_desc': 'Cellular Modem Controller',
              'mysql_desc': 'MySQL / MariaDB Database',
              'no_autostart_apps': 'No startup applications found.',
              'no_backups_found': 'No restore points found.',
              'no_custom_profiles': 'No custom profiles found.',
              'no_optimizable_services': 'No recommended services found to disable. Your system is in optimal state!',
              'suggestion': 'Suggestion',
              'onerilenler_kapatiliyor_bekleyin': 'Disabling recommended services, please wait...',
              'opt_sub_info': 'Speed up boot by disabling unnecessary services with a single click.',
              'calistirilacak_komutlar': 'Commands to be executed',
              'other': 'Other',
              'custom_profile_olusturuldu': "Custom profile '{}' successfully created.",
              'custom_profile_deleted': 'Custom profile deleted.',
              'delete_custom_profile_confirm': 'Do you want to delete this custom profile?',
              'custom_profilim': 'My Custom Profile',
              'pdf_boot_ozeti': '1. Boot Time Summary',
              'pdf_hardware_bilgileri': '2. System Hardware and Version Info',
              'pdf_hatasi': 'PDF Error: ',
              'pdf_kaydedildi': 'PDF Report successfully generated at:',
              'pdf_create': 'Generate PDF Report',
              'pdf_olusturuluyor': 'Generating PDF Report...',
              'postgresql_desc': 'PostgreSQL Database',
              'prof_dev_desc': 'Designed for software developers. Docker, SSH, and database services are automatically '
                               'enabled. Unnecessary services like printers are disabled.',
              'prof_dev_name': 'Developer Mode',
              'prof_min_desc': 'To boot the system as fast and lightweight as possible. Disables all additional '
                               'services except network and basic system security. Saves laptop battery.',
              'prof_min_name': 'Minimum Services',
              'prof_office_desc': 'Ideal settings for office tasks and daily use. Printer, Bluetooth, and network '
                                  'services remain enabled.',
              'prof_office_name': 'Office Mode',
              'profile_name_girin_error': 'Please enter a profile name.',
              'profile_name_lbl': 'Profile Name:',
              'profile_name_placeholder': 'e.g., Code & Office Mix',
              'profile_dependency_uyarisi': 'Profile Application Dependency Warning',
              'profile_basariyla_uygulandi': 'Profile Applied Successfully!',
              'profile_okuma_hatasi': 'Profile reading error: ',
              'profile_apply_description': 'This action will apply boot configuration presets to multiple system '
                                        'services.',
              'profile_apply_dependency_mesaji': 'Applying this profile might affect the following active and '
                                                 'dependent services:\n'
                                                 '\n',
              'profile_apply_soru': 'profile?',
              'profile_app_hatasi': 'Error Occurred While Applying Profile',
              'profile_uygulaniyor': 'Applying Profile',
              'profile_uygulaniyor_bekleyin': 'Applying service profile, please wait...',
              'profile_already_uygulanmis': 'Profile Already Applied',
              'profili_kaydedildi': 'profile saved.',
              'profili_save_title': 'Save Profile',
              'profili_apply': 'Apply Profile',
              'profiller_subtitle': 'Optimize your system with a single click based on specific usage scenarios.',
              'profiller_title': 'System Boot Profiles',
              'sadece_boot_etkinlestir': 'Only Enable at Boot',
              'sadece_startup_degistir': 'Only Change Boot Config',
              'sadece_simdi_start': 'Only Start Now',
              'sadece_simdi_stop': 'Only Stop Current Runtime',
              'seconds_gain': 'sec Gain',
              'search_placeholder': 'Search...',
              'select_lbl': 'seconds',
              'secilen_servis_none': 'Select a service.',
              'secileni_restore_load': 'Restore Selected',
              'secileni_delete': 'Delete Selected',
              'services': 'Services',
              'side_analiz': 'Boot Analysis',
              'side_autostart': 'Startup Applications',
              'side_hizmetler': 'System Services',
              'side_profiller': 'Service Profiles',
              'side_title_sub': 'Boot Manager',
              'password_placeholder': 'Administrator password',
              'sifreyi_show': 'Show Password',
              'delete_onay_app': 'Are you sure you want to delete the selected application?',
              'silme_hatasi': 'Deletion error: ',
              'simdi_start': 'Start Now',
              'simdi_start_ve_etkinlestir': 'Start Now & Enable at Boot',
              'simdi_stop': 'Stop Now',
              'simdiki_state': 'Current State',
              'system_startup_analizi': 'System Boot Analysis',
              'system_bilgileri': 'System Information',
              'system_restore_yukleme_noktalari': 'System Restore Points',
              'system_optimize_edilmis': 'Your System is Already Optimized',
              'system_matching_durumda': 'The system boot configuration already matches this profile.',
              'ssh_desc': 'SSH Remote Access',
              'statik_sabit': 'Static (Fixed)',
              'su_an_calisiyor': 'Running',
              'su_an_durduruldu': 'Stopped',
              'subtitle': 'System Boot Analysis and Optimization Tool',
              'time': 'Time',
              'sys_kernel': 'Kernel:',
              'sys_os': 'OS:',
              'sys_ram': 'RAM:',
              'sys_uptime': 'Uptime:',
              'tab_analiz': 'Boot Analysis',
              'tab_custom_command': 'Add Custom Command',
              'tab_desktop_apps': 'Desktop Applications',
              'tab_hizmetler': 'Service Management',
              'tab_uygulamalar': 'Startup Applications',
              'tab_backup': 'Restore Point',
              'tahmini_saving': 'Estimated Savings',
              'date_hour': 'Date / Time',
              'service_type_all': 'All Types',
              'service_type_critical': 'Do Not Disable',
              'service_type_required': 'Required',
              'service_type_suggestion': 'Can Be Disabled',
              'title': 'BootFN',
              'toplam_boot': 'Total Boot Time',
              'tum_onerilenleri_disable': 'Disable All Recommended',
              'type': 'Type',
              'userspace': 'Userspace',
              'uyg_add_ad_bos': 'Error: Application name cannot be empty.',
              'uyg_add_komut_bos': 'Error: Command field cannot be empty.',
              'add': 'Add',
              'startup_uygulamasi_add': 'Add Startup Application',
              'apply': 'Apply',
              'app_name': 'Application Name',
              'app_aktiflik_guncellendi': 'Application autostart state updated.',
              'app_duzenle': 'Edit Application',
              'app_kaldirildi': 'Application removed from list.',
              'app_search_placeholder': 'Search application...',
              've_daha_fazla_service': 'and {} more services...\n',
              'action_boot_disable': 'Disable at Boot',
              'action_boot_ac': 'Enable at Boot',
              'action_simdi_start': 'Start Now',
              'action_simdi_stop': 'Stop Now',
              'action_maskele': 'Mask',
              'action_maskeyi_remove': 'Unmask',
              'action_baslatildi': "'{}' action started for '{}'...",
              'action_batch_baslatildi': "'{}' actions started for '{}'...",
              'action_basarili': '{} successful',
              'action_error': '{} Error: {}',
              'action_bilinmiyor': 'Unknown action: {}',
              'action_dep_uyari': '⚠️ WARNING: Stopping this service might affect the following dependent services:\n{}',
              'disable_boot_running_select': "You are disabling '{}' from starting at boot.\nThis service is currently active in the background.\n\nDo you also want to stop the running process now?",
              'disable_boot_stopped_dep': "Disabling '{}' at boot might affect these dependent services:\n\n{}\n\nDo you want to proceed?",
              'disable_boot_stopped_title': "Disable '{}' at Boot?",
              'enable_boot_stopped_select': "You are enabling '{}' to start at boot.\nThis service is not currently running.\n\nDo you also want to start it now in this session?",
              'stop_enabled_select': "You are stopping '{}' in the current session.\nThis service is configured to start at boot.\n\nDo you also want to disable it for future boots?",
              'start_disabled_select': "You are starting '{}' in the current session.\nThis service is not configured to run at boot.\n\nDo you also want to enable it for future boots?",
              'log_dialog_title': 'Log: {}',
              'log_loading': 'Loading logs, please wait...',
              'log_no_perm': 'You do not have permission to read logs.\n\nYou must enter your administrator password to view logs.',
              'log_error': 'Error: {}',
              'dep_dialog_title': 'Dependencies: {}',
              'dep_info_lbl': '<b>{}</b> dependency tree with other system units:',
              'dep_loading': 'Loading dependency tree...',
              'dep_not_found': 'No dependency information found.',
              'dep_error': 'Error: {}',
              'dialog_close': 'Close',
              'select_service_first': 'Select a service first.',
              'restore_point_name': 'Restore Point ({})',
              'disable_single_confirm': "Do you want to disable '{}' service?",
              'disable_single_select': 'This will disable and stop the service.',
              'disable_single_tooltip': 'Disable and stop this service only',
              'disable_single_doing': "Disabling '{}' service...",
              'disable_single_done': "'{}' successfully disabled.",
              'disable_single_err': 'Error: {} {}',
              'quick_optimize_title': 'Disable All Recommended Services?',
              'quick_optimize_select': 'The following unnecessary services will be disabled and stopped:\n\n{}\n\nThis will speed up your system boot. Authorization will be required.',
              'quick_optimize_loader_title': 'Optimizing System',
              'quick_optimize_done_title': 'Optimization Complete!',
              'quick_optimize_done_select': 'All recommended unnecessary services have been successfully disabled.',
              'quick_optimize_err_title': 'Error During Optimization',
              'report_title': 'BootFN Boot Analysis Report',
              'report_longest_phase': 'Total boot time. Longest phase: {name}, {percent}.',
              'report_percent': '{}%',
              'report_slowest_title': 'Slowest services',
              'report_slowest_note': 'Services start in parallel, so these times overlap and do not add up to the boot time.',
              'report_suggestions_title': 'Services you can turn off',
              'report_suggestions_note': 'Their start times add up to {}. The real gain can be smaller, because services start in parallel.',
              'report_no_suggestions': 'None of the enabled services are on the list of services that are safe to turn off.',
              'pdf_title': 'Save PDF Report',
              'pdf_filter_name': 'PDF Files',
              'pdf_default_filename': 'BootFN_Boot_Report.pdf',
              'pdf_done_title': 'PDF Report Created!',
              'pdf_done_select': 'Your system boot report has been saved to:\n\n{}',
              'pdf_saved': 'PDF Report saved: {}',
              'yukleme_hatasi': 'Load error: ',
              'yetkilendiriliyor': 'Verifying...',
              'yetkilendir': 'Authorize',
              'hatali_password': 'Wrong password! Please try again.',
              'view_devices': 'Device Units (.device)',
              'view_others': 'Others (Socket, Target, Mount)',
              'view_services': 'Services (.service)',
              'printer_kullanimi': 'Can be disabled if you do not use a printer.',
              'software_guncelleme': 'Checking for software updates...',
              'backup_name_girin': 'Enter restore point name:',
              'backup_basarili': 'Restore point successfully created.',
              'backup_not_found': 'No backups found.',
              'backup_don_description': 'This action will restore the boot configuration and the running state of '
                                    'system services to the moment the backup was taken.',
              'backup_don_soru': 'Do you want to restore to this backup point?',
              'backup_restore_yukleniyor': 'Restoring Backup',
              'backup_noktalari': 'Restore Points',
              'backup_noktasi_deleted': 'Restore point deleted.',
              'backup_create': 'Create Restore Point',
              'backup_olusturuldu': 'Restore point created.',
              'backup_failed': 'Could not create a backup, operation cancelled: {}',
              'backup_delete_soru': 'Are you sure you want to delete this restore point?',
              'backup_deleted': 'Selected backup successfully deleted.',
              'backup_yukleniyor_bekleyin': 'Restoring system backup, please wait...',
              'yeni_custom_profile_btn': 'Create New Custom Profile',
              'yeni_profile_name_girin': 'Enter new profile name:',
              'yeni_app_add_btn': '+ Add Application',
              'yeni_uygulamalar': 'Add New Application',
              'yeni_backup_noktasi_btn': 'Create New Restore Point',
              'refresh': 'Refresh',
              'auth_sub_info': 'Please enter your administrator (sudo) password to manage system services.',
              'auth_gerekiyor': 'Administrator Privileges Required',
              'auth_cancel': 'Authorization cancelled.',
              'auth_none': 'You do not have permission to read logs.\n'
                           '\n'
                           'You must enter your administrator password to view logs.',
              'yetkilendirildi': 'Authorized, loading logs...',
              'err_timeout_service': 'Operation timed out (service not responding).',
              'success_operation': 'Operation successful.',
              'err_timeout_auth': 'Operation timed out (incorrect password or service not responding).',
              'unit_hours': 'hours',
              'unit_mins': 'min',
              'unknown': 'Unknown',
              'profile_no_changes': 'No changes needed.',
              'err_no_password': 'Administrator password not provided.',
              'profile_applied': 'Profile successfully applied.',
              'profile_already_matching_backup': 'System already matches this backup state.',
              'ok': 'OK',
              'tutorial_analysis_title': 'Boot time and phases',
              'tutorial_analysis_text': "This card shows the total boot time and the firmware, loader, kernel, initrd and userspace phases. The coloured bar shows each phase's share of the boot time.",
              'tutorial_optimize_title': 'Quick optimization',
              'tutorial_optimize_text': "Safe-to-disable services, the estimated gain and the 'Disable All Recommended' button are here. You are asked to confirm before anything is changed.",
              'tutorial_pdf_title': 'System info and PDF report',
              'tutorial_pdf_text': "See your system details and use 'Generate PDF Report' to save the boot analysis as a PDF file.",
              'tutorial_autostart_title': 'Startup Applications',
              'tutorial_autostart_text': 'Add, remove and configure startup applications and their delay from this page.',
              'tutorial_services_title': 'System Services',
              'tutorial_services_text': 'Search services and manage their boot configuration and current running state separately. Selecting a service shows its description, boot time, journal logs and dependencies in the panel below.',
              'tutorial_profiles_title': 'Service Profiles',
              'tutorial_profiles_text': 'Apply ready-made Office, Developer and Minimum Services profiles with one click, or create your own custom profile and restore points.',
              'tutorial_star_title': 'Would you star us on GitHub?',
              'tutorial_star_text': 'BootFN is an open-source and free project. If it is useful to you, please support it by starring the repository on GitHub.',
              'tutorial_star_button': 'Star on GitHub',
              'tutorial_back': 'Back',
              'tutorial_next': 'Next',
              'tutorial_finish': 'Finish',
              'tutorial_skip': 'Skip',
              'tutorial_dont_show': "Don't show again",
              'sudo_not_found': 'sudo was not found. Please make sure sudo is installed.',
              'auth_error_generic': 'An error occurred during authorization.',
              'backup_creating': 'Creating restore point...',
              'profile_saving': 'Saving profile...'},
    'tr': {   'about': 'Hakkında',
              'about_comments': 'BootFN — Boot Faster Now. Sistem başlangıç süresini analiz edin ve systemd servislerini optimize edin.',
              'contributors': 'Katkıda Bulunanlar',
              'source_code': 'Kaynak Kodu',
              'description': 'Açıklama',
              'description_none': 'Açıklama mevcut değil.',
              'boot_ayari': 'Açılış Ayarı',
              'boot_calisacak': 'Açılışta Çalışacak',
              'boot_calismayacak': 'Açılışta Çalışmayacak',
              'boot_calistir': 'Açılışta Çalıştır',
              'boot_calistirma': 'Açılışta Çalıştırma',
              'boot_kapatma_dep': 'Bu hizmeti açılışta kapatmak, ona bağımlı şu hizmetleri etkileyebilir:\n'
                                    '\n'
                                    '{dep_list_str}\n'
                                    '\n'
                                    'Devam etmek istiyor musunuz?',
              'boot_kapatma_soru': 'Hizmetini Açılışta Kapatmak İstiyor musunuz?',
              'boot_suresi': 'Açılış Süresi',
              'boot_suresi_ozeti': 'Açılış Süresi Özeti',
              'name': 'Adı',
              'sub_state': 'Alt Durum',
              'analiz_sub_info': 'Sisteminizin açılış süresini ve kapatılması güvenli olan önerilen hizmetleri '
                                  'yönetin.',
              'analysis_load_error': 'Analiz yüklenirken hata oluştu:\n{}',
              'default_disable_suggestion': 'Açılış süresini iyileştirmek için kapatılması önerilen gereksiz hizmet.',
              'autostart_subtitle': 'Kullanıcı oturumu başladığında otomatik olarak çalışacak uygulamaları yönetin.',
              'avahi_desc': 'Yerel Ağ Keşfi (Avahi)',
              'bagimliliklar': 'Bağımlılıklar',
              'basariyla_kapatildi': 'başarıyla kapatıldı.',
              'startup_optimizasyonu': 'Başlangıç Optimizasyonu',
              'baslangica_eklendi': 'başlangıç uygulamalarına eklendi.',
              'baslatma_sorusu': 'hizmetini şu anki oturumda başlatıyorsunuz.\n'
                                 'Bu hizmet başlangıçta otomatik çalışacak şekilde ayarlanmamış.\n'
                                 '\n'
                                 'Hem şimdi başlatıp hem de sonraki açılışlarda otomatik başlamasını '
                                 '(etkinleştirilmesini) ister misiniz?',
              'memory': 'Bellek',
              'info_tip': '<b>Bilgi:</b> <i>Açılış Ayarı</i> servisin bilgisayar açılırken otomatik çalışıp '
                             'çalışmayacağını; <i>Şimdiki Durum</i> ise servisin şu saniyede arka planda aktif '
                             '(RAM/İşlemci tüketiyor) olup olmadığını belirler.',
              'bluetooth_desc': 'Bluetooth Desteği',
              'kernel_surumu': 'Çekirdek Sürümü',
              'double_way_baslatma': 'Çift Yönlü İşlem Önerisi (Başlatma)',
              'double_way_durdurma': 'Çift Yönlü İşlem Önerisi (Durdurma)',
              'double_way_etkinlestirme': 'Çift Yönlü İşlem Önerisi (Etkinleştirme)',
              'double_way_kapatma': 'Çift Yönlü İşlem Önerisi (Kapatma)',
              'comp_firmware': 'Donanım (Firmware)',
              'comp_initrd': 'Başlangıç Arayüzü (Initrd)',
              'comp_kernel': 'Çekirdek (Kernel)',
              'comp_loader': 'Önyükleyici (Loader)',
              'comp_userspace': 'Kullanıcı Alanı (Userspace)',
              'cups_browsed_desc': 'Ağ Yazıcısı Bulucu',
              'cups_service_desc': 'Yazıcı Servisi (CUPS)',
              'docker_desc': 'Docker Konteyner Motoru',
              'degistirilemez': 'Değiştirilemez',
              'devices': 'Cihazlar',
              'other_islemler': 'Diğer İşlemler',
              'dolayli_indirekt': 'Dolaylı (İndirekt)',
              'durdurma_sorusu': 'hizmetini şu anki oturumda durduruyorsunuz.\n'
                                 'Bu hizmet başlangıçta otomatik çalışacak şekilde ayarlanmış.\n'
                                 '\n'
                                 'Hem şu an durdurup hem de bir sonraki açılışlarda çalışmamasını (devre dışı '
                                 'bırakılmasını) ister misiniz?',
              'state': 'Durum',
              'state_bilinmiyor': 'Durum bilinmiyor',
              'etkinlestirme_sorusu': 'hizmetinin açılışta otomatik başlamasını etkinleştiriyorsunuz.\n'
                                      'Bu hizmet şu an arka planda çalışmıyor.\n'
                                      '\n'
                                      'Açılışta etkinleştirirken aynı zamanda şu anki oturumda hemen başlatmak ister '
                                      'misiniz?',
              'yes': 'Evet',
              'no': 'Hayır',
              'filter_active': 'Aktif',
              'filter_all': 'Tüm Durumlar',
              'filter_disabled': 'Devre Dışı',
              'filter_inactive': 'Pasif',
              'filter_masked': 'Maskeli',
              'firmware': 'Donanım (Firmware)',
              'delay': 'Gecikme',
              'delay_guncellendi': 'Gecikme süresi güncellendi.',
              'gecis_yapiyor': 'Geçiş Yapıyor',
              'restore_load': 'Geri Yükle',
              'restore_yukleme_basarili': 'Seçilen yedek başarıyla geri yüklendi. Sistemi yeniden başlatmanız '
                                       'gerekebilir.',
              'goz_at': 'Göz At',
              'guncelleme_check': 'Güncelleştirmeleri Denetle',
              'gunluk_kaydi': 'Günlük Kaydı',
              'error': 'Hata',
              'error_dosya_none': 'Hata: Dosya adı belirtilmedi.',
              'error_log_auth': 'Logları görüntülemek için yetkilendirme gerekiyor...',
              'savings_potansiyeli': 'Hızlandırma Potansiyeli',
              'service_name': 'Hizmet Adı',
              'service_kapatiliyor': 'hizmeti kapatılıyor...',
              'service_kapatma_dep': 'Bu hizmeti kapatmak, ona bağımlı çalışan şu hizmetleri etkileyebilir:\n'
                                    '\n'
                                    '{dep_list_str}\n'
                                    '\n'
                                    'Devam etmek istiyor musunuz?',
              'service_kapatma_soru': 'Hizmetini Kapatmak İstiyor musunuz?',
              'service_kurali': 'hizmet kuralı',
              'service_kurallari_lbl': 'Hizmet Kuralları:',
              'service_kurallari_sub': 'Açık = Etkinleştirilir, Kapalı = Devre dışı bırakılır',
              'service_listesi_guncellendi': 'Hizmet listesi güncellendi.',
              'service_count': 'servis',
              'service_secilmedi': 'Hizmet Seçilmedi',
              'service_secilmedi_desc': 'Detayları görmek için listeden bir hizmet seçin.',
              'hizmetin_yedegi': 'hizmetin yedeği',
              'hizmetler_subtitle': 'Sistem servislerini ve donanım birimlerini yönetin, etkinleştirin veya devre dışı '
                                    'bırakın.',
              'hizmetler_yukleniyor': 'Hizmetler yükleniyor...',
              'continue_question': 'Devam etmek istiyor musunuz?',
              'failed_state': 'Başarısız',
              'hizmetler_matching_detay': 'Hizmetlerin başlangıç durumları zaten bu profile uygun.',
              'ikisini_de_disable': 'İkisini de Kapat (Önerilen)',
              'cancel': 'İptal',
              'islemci': 'İşlemci',
              'os_sistemi': 'İşletim Sistemi',
              'kap_service_none': 'Kapatılacak hizmet bulunamadı.',
              'kapatma_sorusu': 'hizmetinin açılışta otomatik başlamasını kapatıyorsunuz.\n'
                                'Bu hizmet şu an arka planda aktif/çalışır durumda.\n'
                                '\n'
                                'Hem açılış ayarını kapatıp hem de çalışan süreci şimdi durdurmak ister misiniz?',
              'save': 'Kaydet',
              'kaydetme_hatasi': 'Kaydetme hatası: ',
              'kernel': 'Çekirdek (Kernel)',
              'komut': 'Komut',
              'critical_service': 'KRİTİK HİZMET',
              'critical_maske_uyarisi': '\n'
                                      '\n'
                                      'Bu hizmet sistem için KRİTİK olarak işaretlenmiştir. Maskelemeniz sistemin '
                                      'kararsız çalışmasına veya açılmamasına yol açabilir!',
              'critical_uyari': '\n'
                              '\n'
                              'Bu hizmet sistem için KRİTİK olarak işaretlenmiştir. Maskelemeniz sistemin kararsız '
                              'çalışmasına veya açılmamasına yol açabilir!',
              'user_onerisi': 'KULLANICI ÖNERİSİ',
              'user_custom_profilleri': 'Kullanıcı Özel Profilleri',
              'lisans': 'Lisans: GPLv3',
              'loader': 'Önyükleyici (Loader)',
              'log_not_found': 'Bu hizmet için herhangi bir log kaydı bulunamadı.',
              'maske_sorusu': 'hizmetini maskelemek istiyor musunuz?',
              'maskele': 'Maskele',
              'maskelenmis_kapali': 'Maskelenmiş (Kapalı)',
              'maskeyi_remove': 'Maskeyi Kaldır',
              'mevcut_durumu_save': 'Mevcut Durumu Profil Olarak Kaydet',
              'modem_desc': 'Hücresel Modem Kontrolü',
              'mysql_desc': 'MySQL / MariaDB Veritabanı',
              'no_autostart_apps': 'Otomatik başlatılan uygulama bulunamadı.',
              'no_backups_found': 'Oluşturulmuş geri yükleme noktası bulunamadı.',
              'no_custom_profiles': 'Kayıtlı özel profil bulunamadı.',
              'no_optimizable_services': 'Kapatılması önerilen aktif bir hizmet bulunamadı. Sisteminiz en iyi durumda!',
              'suggestion': 'Öneri',
              'onerilenler_kapatiliyor_bekleyin': 'Önerilen hizmetler kapatılıyor, lütfen bekleyin...',
              'opt_sub_info': 'Açılışı geciktiren ve kapatılması güvenli olan hizmetleri tek tıkla kapatarak hız '
                               'kazanın.',
              'calistirilacak_komutlar': 'Çalıştırılacak Komutlar',
              'other': 'Diğer',
              'custom_profile_olusturuldu': "Özel profil '{}' başarıyla oluşturuldu.",
              'custom_profile_deleted': 'Özel profil silindi.',
              'delete_custom_profile_confirm': 'Bu özel profili silmek istiyor musunuz?',
              'custom_profilim': 'Özel Profilim',
              'pdf_boot_ozeti': '1. Açılış Süresi Özeti',
              'pdf_hardware_bilgileri': '2. Sistem Donanım ve Sürüm Bilgileri',
              'pdf_hatasi': 'PDF Hatası: ',
              'pdf_kaydedildi': 'PDF Raporu başarıyla oluşturuldu:',
              'pdf_create': 'PDF Raporu Oluştur',
              'pdf_olusturuluyor': 'PDF Raporu oluşturuluyor...',
              'postgresql_desc': 'PostgreSQL Veritabanı',
              'prof_dev_desc': 'Yazılım geliştiriciler için hazırlandı. Docker, SSH ve veritabanı servisleri otomatik '
                               'olarak etkinleştirilir. Yazıcı gibi gereksiz servisler kapatılır.',
              'prof_dev_name': 'Yazılımcı Modu',
              'prof_min_desc': 'Sistemi en hızlı ve hafif şekilde başlatmak için. Ağ ve temel sistem güvenliği '
                               'dışındaki tüm ek servisler kapatılır. Pil tasarrufu sağlar.',
              'prof_min_name': 'Minimum Servis Modu',
              'prof_office_desc': 'Ofis işleri ve günlük kullanım için ideal ayarlar. Yazıcı, bluetooth, ağ servisleri '
                                  'açık kalır.',
              'prof_office_name': 'Ofis Modu',
              'profile_name_girin_error': 'Lütfen profil adı girin.',
              'profile_name_lbl': 'Profil Adı:',
              'profile_name_placeholder': 'Örn: Yazılım & Ofis Karışık',
              'profile_dependency_uyarisi': 'Profil Uygulama Bağımlılık Uyarısı',
              'profile_basariyla_uygulandi': 'Profil Başarıyla Uygulandı!',
              'profile_okuma_hatasi': 'Profil okuma hatası: ',
              'profile_apply_description': 'Bu işlem sistem servislerinin başlangıç durumlarını toplu olarak '
                                        'düzenleyecektir.',
              'profile_apply_dependency_mesaji': 'Bu profili uygulamak aşağıdaki aktif hizmetleri ve onlara bağlı '
                                                 'servisleri etkileyebilir:\n'
                                                 '\n',
              'profile_apply_soru': 'profilini uygulamak istiyor musunuz?',
              'profile_app_hatasi': 'Profil Uygulanırken Hata Oluştu',
              'profile_uygulaniyor': 'Profil Uygulanıyor',
              'profile_uygulaniyor_bekleyin': 'Hizmet profili uygulanıyor, lütfen bekleyin...',
              'profile_already_uygulanmis': 'Profil Zaten Uygulanmış',
              'profili_kaydedildi': 'profili kaydedildi.',
              'profili_save_title': 'Profili Kaydet',
              'profili_apply': 'Profili Uygula',
              'profiller_subtitle': 'Sisteminizi tek tıkla belirli kullanım senaryolarına göre optimize edebilirsiniz.',
              'profiller_title': 'Sistem Başlangıç Profilleri',
              'sadece_boot_etkinlestir': 'Sadece Başlangıçta Etkinleştir',
              'sadece_startup_degistir': 'Sadece Başlangıç Ayarını Değiştir',
              'sadece_simdi_start': 'Sadece Şimdi Başlat',
              'sadece_simdi_stop': 'Sadece Şimdiki Süreci Durdur',
              'seconds_gain': 'sn Kazan',
              'search_placeholder': 'Ara...',
              'select_lbl': 'saniye',
              'secilen_servis_none': 'Bir servis seçin.',
              'secileni_restore_load': 'Seçileni Geri Yükle',
              'secileni_delete': 'Seçileni Sil',
              'services': 'Hizmetler',
              'side_analiz': 'Başlangıç Analizi',
              'side_autostart': 'Otomatik Uygulamalar',
              'side_hizmetler': 'Sistem Hizmetleri',
              'side_profiller': 'Hizmet Profilleri',
              'side_title_sub': 'Başlangıç Yöneticisi',
              'password_placeholder': 'Yönetici şifresi',
              'sifreyi_show': 'Şifreyi Göster',
              'delete_onay_app': 'Seçilen uygulamayı silmek istiyor musunuz?',
              'silme_hatasi': 'Silme hatası: ',
              'simdi_start': 'Şimdi Başlat',
              'simdi_start_ve_etkinlestir': 'Şimdi Başlat ve Açılışta Etkinleştir',
              'simdi_stop': 'Şimdi Durdur',
              'simdiki_state': 'Şimdiki Durum',
              'system_startup_analizi': 'Sistem Başlangıç Analizi',
              'system_bilgileri': 'Sistem Bilgileri',
              'system_restore_yukleme_noktalari': 'Sistem Geri Yükleme Noktaları',
              'system_optimize_edilmis': 'Sisteminiz Zaten Optimize Edilmiş',
              'system_matching_durumda': 'Sistem zaten bu profile uygun durumda.',
              'ssh_desc': 'SSH Uzaktan Erişim',
              'statik_sabit': 'Statik (Sabit Ayar)',
              'su_an_calisiyor': 'Şu An Çalışıyor',
              'su_an_durduruldu': 'Şu An Durduruldu',
              'subtitle': 'Sistem Açılış Analiz ve Optimizasyon Aracı',
              'time': 'Süre',
              'sys_kernel': 'Çekirdek:',
              'sys_os': 'Sistem:',
              'sys_ram': 'Bellek:',
              'sys_uptime': 'Çalışma:',
              'tab_analiz': 'Başlangıç Analizi',
              'tab_custom_command': 'Özel Komut Ekle',
              'tab_desktop_apps': 'Masaüstü Uygulamaları',
              'tab_hizmetler': 'Hizmet Yönetimi',
              'tab_uygulamalar': 'Uygulama Başlangıcı',
              'tab_backup': 'Geri Yükleme Noktası',
              'tahmini_saving': 'Tahmini Kazanç',
              'date_hour': 'Tarih / Saat',
              'service_type_all': 'Tüm Türler',
              'service_type_critical': 'Kapatılmamalı',
              'service_type_required': 'Gerekli',
              'service_type_suggestion': 'Kapatılabilir',
              'title': 'BootFN',
              'toplam_boot': 'Toplam Açılış Süresi',
              'tum_onerilenleri_disable': 'Tüm Önerilenleri Kapat',
              'type': 'Tür',
              'userspace': 'Kullanıcı Alanı (Userspace)',
              'uyg_add_ad_bos': 'Hata: Uygulama adı boş olamaz.',
              'uyg_add_komut_bos': 'Hata: Komut alanı boş olamaz.',
              'add': 'Ekle',
              'startup_uygulamasi_add': 'Başlangıç Uygulaması Ekle',
              'apply': 'Uygula',
              'app_name': 'Uygulama Adı',
              'app_aktiflik_guncellendi': 'Uygulama aktiflik durumu güncellendi.',
              'app_duzenle': 'Uygulama Düzenle',
              'app_kaldirildi': 'Uygulama listeden kaldırıldı.',
              've_daha_fazla_service': 've {} hizmet daha...\n',
              'view_devices': 'Aygıt Birimleri (.device)',
              'view_others': 'Diğerleri (Socket, Target, Mount)',
              'view_services': 'Servisler (.service)',
              'printer_kullanimi': 'Yazıcı kullanmıyorsanız kapatılabilir.',
              'software_guncelleme': 'Yazılım güncellemeleri kontrol ediliyor...',
              'backup_name_girin': 'Geri yükleme noktası adı girin:',
              'backup_basarili': 'Geri yükleme noktası başarıyla oluşturuldu.',
              'backup_not_found': 'Yedek bulunamadı.',
              'backup_don_description': 'Bu işlem sistem servislerinin başlangıç ayarlarını ve yedek alındığı andaki '
                                    'çalışma durumunu geri yükleyecektir.',
              'backup_don_soru': 'Yedek Noktasına Dönmek İstiyor musunuz?',
              'backup_restore_yukleniyor': 'Yedek Geri Yükleniyor',
              'backup_noktalari': 'Geri Yükleme Noktaları',
              'backup_noktasi_deleted': 'Yedek noktası silindi.',
              'backup_create': 'Geri Yükleme Noktası Oluştur',
              'backup_olusturuldu': 'Geri yükleme noktası oluşturuldu.',
              'backup_failed': 'Yedek oluşturulamadı, işlem iptal edildi: {}',
              'backup_delete_soru': 'Yedek Noktasını Silmek İstiyor musunuz?',
              'backup_deleted': 'Seçilen yedek başarıyla silindi.',
              'backup_yukleniyor_bekleyin': 'Sistem yedeği geri yükleniyor, lütfen bekleyin...',
              'app_search_placeholder': 'Uygulama ara...',
              'action_boot_disable': 'Açılışta Kapatma',
              'action_boot_ac': 'Açılışta Etkinleştirme',
              'action_simdi_start': 'Şimdi Başlatma',
              'action_simdi_stop': 'Şimdi Durdurma',
              'action_maskele': 'Maskeleme',
              'action_maskeyi_remove': 'Maske Kaldırma',
              'action_baslatildi': "'{}' için '{}' eylemi başlatıldı...",
              'action_batch_baslatildi': "'{}' için '{}' eylemleri başlatıldı...",
              'action_basarili': '{} başarılı',
              'action_error': '{} Hatası: {}',
              'action_bilinmiyor': 'Bilinmeyen eylem: {}',
              'action_dep_uyari': '⚠️ DİKKAT: Bu hizmeti kapatmak, bağımlı çalışan şu hizmetleri etkileyebilir:\n{}',
              'disable_boot_running_select': "'{}' hizmetinin açılışta otomatik başlamasını kapatıyorsunuz.\nBu hizmet şu an arka planda aktif/çalışır durumda.\n\nHem açılış ayarını kapatıp hem de çalışan süreci şimdi durdurmak ister misiniz?",
              'disable_boot_stopped_dep': "'{}' hizmetini açılışta kapatmak, bağımlı hizmetleri etkileyebilir:\n\n{}\n\nDevam etmek istiyor musunuz?",
              'disable_boot_stopped_title': "'{}' Hizmetini Açılışta Kapatmak İstiyor musunuz?",
              'enable_boot_stopped_select': "'{}' hizmetinin açılışta otomatik başlamasını etkinleştiriyorsunuz.\nBu hizmet şu an arka planda çalışmıyor.\n\nAçılışta etkinleştirirken aynı zamanda şu anki oturumda hemen başlatmak ister misiniz?",
              'stop_enabled_select': "'{}' hizmetini şu anki oturumda durduruyorsunuz.\nBu hizmet başlangıçta otomatik çalışacak şekilde ayarlanmış.\n\nHem şu an durdurup hem de bir sonraki açılışlarda çalışmamasını (devre dışı bırakılmasını) ister misiniz?",
              'start_disabled_select': "'{}' hizmetini şu anki oturumda başlatıyorsunuz.\nBu hizmet başlangıçta otomatik çalışacak şekilde ayarlanmamış.\n\nHem şimdi başlatıp hem de sonraki açılışlarda otomatik başlamasını (etkinleştirilmesini) ister misiniz?",
              'log_dialog_title': 'Log: {}',
              'log_loading': 'Loglar yükleniyor, lütfen bekleyin...',
              'log_no_perm': 'Logları okuma yetkiniz bulunmuyor.\n\nLogları görüntülemek için yönetici şifrenizi girmeniz gerekmektedir.',
              'log_error': 'Hata: {}',
              'dep_dialog_title': 'Bağımlılıklar: {}',
              'dep_info_lbl': '<b>{}</b> hizmetinin diğer sistem birimleriyle olan bağımlılık ilişkileri:',
              'dep_loading': 'Bağımlılık ağacı yükleniyor...',
              'dep_not_found': 'Bağımlılık bilgisi bulunamadı.',
              'dep_error': 'Hata: {}',
              'dialog_close': 'Kapat',
              'select_service_first': 'Bir servis seçin.',
              'restore_point_name': 'Geri Dönüş Noktası ({})',
              'disable_single_confirm': "'{}' hizmetini kapatmak istiyor musunuz?",
              'disable_single_select': 'Bu işlem hizmeti devre dışı bırakacak (disable) ve durduracaktır (stop).',
              'disable_single_tooltip': 'Sadece bu hizmeti devre dışı bırak ve durdur',
              'disable_single_doing': "'{}' hizmeti kapatılıyor...",
              'disable_single_done': "'{}' başarıyla kapatıldı.",
              'disable_single_err': 'Hata: {} {}',
              'quick_optimize_title': 'Önerilen Tüm Hizmetleri Kapatmak İstiyor musunuz?',
              'quick_optimize_select': 'Aşağıdaki gereksiz hizmetler devre dışı bırakılacak ve durdurulacaktır:\n\n{}\n\nBu işlem sisteminizin açılışını hızlandıracaktır. Yetkilendirme şifresi istenecektir.',
              'quick_optimize_loader_title': 'Sistem Optimize Ediliyor',
              'quick_optimize_done_title': 'Optimizasyon Tamamlandı!',
              'quick_optimize_done_select': 'Önerilen tüm gereksiz hizmetler başarıyla kapatıldı.',
              'quick_optimize_err_title': 'Optimizasyon Sırasında Hata Oluştu',
              'report_title': 'BootFN Açılış Analiz Raporu',
              'report_longest_phase': 'Toplam açılış süresi. En uzun aşama: {name}, {percent}.',
              'report_percent': '%{}',
              'report_slowest_title': 'En yavaş başlayan hizmetler',
              'report_slowest_note': 'Hizmetler paralel başlar; bu süreler üst üste biner ve toplamları açılış süresini vermez.',
              'report_suggestions_title': 'Kapatılabilecek hizmetler',
              'report_suggestions_note': 'Başlama sürelerinin toplamı {}. Hizmetler paralel başladığı için gerçek kazanç daha az olabilir.',
              'report_no_suggestions': 'Açık olan hizmetler arasında, kapatılması güvenli olanlar listesinden bir hizmet yok.',
              'pdf_title': 'PDF Raporu Kaydet',
              'pdf_filter_name': 'PDF Dosyaları',
              'pdf_default_filename': 'BootFN_Baslangic_Raporu.pdf',
              'pdf_done_title': 'PDF Raporu Oluşturuldu!',
              'pdf_done_select': 'Sistem başlangıç raporunuz başarıyla kaydedildi:\n\n{}',
              'pdf_saved': 'PDF Raporu kaydedildi: {}',
              'yukleme_hatasi': 'Yükleme hatası: ',
              'yetkilendiriliyor': 'Yetkilendiriliyor...',
              'hatali_password': 'Hatalı şifre! Lütfen tekrar deneyin.',
              'yeni_custom_profile_btn': 'Yeni Özel Profil Oluştur',
              'yeni_profile_name_girin': 'Yeni profil adı girin:',
              'yeni_app_add_btn': '+ Uygulama Ekle',
              'yeni_uygulamalar': 'Yeni Uygulama Ekle',
              'yeni_backup_noktasi_btn': 'Yeni Geri Yükleme Noktası Oluştur',
              'refresh': 'Yenile',
              'auth_sub_info': 'Sistem hizmetlerini yönetmek için yönetici (sudo) şifrenizi girin.',
              'auth_gerekiyor': 'Yönetici Yetkisi Gerekiyor',
              'auth_cancel': 'Yetkilendirme iptal edildi.',
              'auth_none': 'Logları okuma yetkiniz bulunmuyor.\n'
                           '\n'
                           'Logları görüntülemek için yönetici şifrenizi girmeniz gerekmektedir.',
              'yetkilendir': 'Yetkilendir',
              'yetkilendirildi': 'Yetkilendirildi, loglar yükleniyor...',
              'err_timeout_service': 'İşlem zaman aşımına uğradı (servis yanıt vermiyor).',
              'success_operation': 'İşlem başarılı.',
              'err_timeout_auth': 'İşlem zaman aşımına uğradı (şifre yanlış veya servis yanıt vermiyor).',
              'unit_hours': 'saat',
              'unit_mins': 'dk',
              'unknown': 'Bilinmiyor',
              'profile_no_changes': 'Herhangi bir değişiklik yapılması gerekmiyor.',
              'err_no_password': 'Yönetici şifresi girilmedi.',
              'profile_applied': 'Profil başarıyla uygulandı.',
              'profile_already_matching_backup': 'Sistem zaten bu yedek durumuna uygun.',
              'ok': 'Tamam',
              'tutorial_analysis_title': 'Açılış süresi ve aşamaları',
              'tutorial_analysis_text': "Toplam açılış süresi ve firmware, loader, kernel, initrd ve userspace aşamaları burada gösterilir. Renkli çubuk her aşamanın açılış süresindeki payını gösterir.",
              'tutorial_optimize_title': 'Hızlı optimizasyon',
              'tutorial_optimize_text': "Güvenli olduğu belirlenen servisler, tahmini kazanç ve 'Tüm Önerilenleri Kapat' butonu burada yer alır. Tek tıkla kapatmadan önce onay istenir.",
              'tutorial_pdf_title': 'Sistem bilgisi ve PDF raporu',
              'tutorial_pdf_text': "Sistem bilgilerini görebilir, 'PDF Raporu Oluştur' ile açılış analizini bir PDF dosyasına kaydedebilirsiniz.",
              'tutorial_autostart_title': 'Otomatik Uygulamalar',
              'tutorial_autostart_text': 'Oturum açıldığında otomatik başlayan uygulamaları buradan ekleyebilir, kaldırabilir ve gecikme sürelerini değiştirebilirsiniz.',
              'tutorial_services_title': 'Sistem Hizmetleri',
              'tutorial_services_text': 'Servisleri arayabilir; açılış ayarlarını ve anlık çalışma durumlarını ayrı ayrı yönetebilirsiniz. Bir servisi seçtiğinizde açıklaması, açılış süresi, günlük kayıtları ve bağımlılıkları alt panelde görünür.',
              'tutorial_profiles_title': 'Hizmet Profilleri',
              'tutorial_profiles_text': 'Ofis, Yazılımcı ve Minimum Servis gibi hazır profilleri tek tıkla uygulayabilir; kendi özel profilinizi ve geri yükleme noktanızı oluşturabilirsiniz.',
              'tutorial_star_title': "GitHub'da bize yıldız verir misiniz?",
              'tutorial_star_text': 'BootFN açık kaynak ve ücretsiz bir proje. İşinize yaradıysa GitHub deposuna yıldız vererek destek olabilirsiniz.',
              'tutorial_star_button': "GitHub'da yıldız ver",
              'tutorial_back': 'Geri',
              'tutorial_next': 'İleri',
              'tutorial_finish': 'Bitir',
              'tutorial_skip': 'Atla',
              'tutorial_dont_show': 'Bir daha gösterme',
              'sudo_not_found': 'sudo bulunamadı. Lütfen sudo kurulu olduğundan emin olun.',
              'auth_error_generic': 'Yetkilendirme sırasında bir hata oluştu.',
              'backup_creating': 'Geri yükleme noktası oluşturuluyor...',
              'profile_saving': 'Profil kaydediliyor...'}}
# Initialize gettext
import gettext
current_dir = os.path.dirname(os.path.abspath(__file__))
locale_dir = os.path.join(os.path.dirname(current_dir), "locale")
_tr = lambda x: x

def init_locale(lang=None):
    global LANG, _tr
    if lang:
        LANG = lang
    try:
        translation = gettext.translation("messages", localedir=locale_dir, languages=[LANG], fallback=True)
        _tr = translation.gettext
    except Exception:
        _tr = lambda x: x

init_locale()

def tr(key):
    try:
        val = _tr(key)
        # If translation key itself was returned, fallback to built-in static dictionary
        if val == key:
            lang_dict = FALLBACK_DICT.get(LANG, FALLBACK_DICT["tr"])
            return lang_dict.get(key, FALLBACK_DICT["tr"].get(key, key))
            
        # Restore the exact leading/trailing newlines of the source catalog.
        # PO entries cannot start/end with a newline when their msgid does
        # not, so the generated catalogs keep the text without those edges.
        orig_val = FALLBACK_DICT["tr"].get(key, "")
        if orig_val:
            leading = orig_val[:len(orig_val) - len(orig_val.lstrip("\n"))]
            trailing = orig_val[len(orig_val.rstrip("\n")):]
            if leading or trailing:
                val = leading + val.strip("\n") + trailing
        return val
    except Exception:
        lang_dict = FALLBACK_DICT.get(LANG, FALLBACK_DICT["tr"])
        return lang_dict.get(key, FALLBACK_DICT["tr"].get(key, key))
