<p align="center">
  <img src="bootfn-gui.svg" width="128" height="128" alt="BootFN Logosu">
</p>

# BootFN

**Boot Faster Now**

[English Version](README.md)

BootFN, sisteminizin açılış süresini analiz etmek ve başlangıçta çalışan gereksiz servisleri ve uygulamaları optimize etmek amacıyla geliştirilmiş bir masaüstü uygulamasıdır.

### Proje Hakkında
BootFN, bağımsız bir geliştirici tarafından 2026 TEKNOFEST Pardus Hata Yakalama ve Öneri Yarışması kapsamında Geliştirme Kategorisi için **Pardus Boot Analyzer** adıyla hazırlanmıştır.

### Geliştirici
* [**İbrahim Hakkı Ergin**](https://github.com/06ergin06)

### Ekran Görüntüleri

| Sayfa | Açık Tema | Koyu Tema |
| :---: | :---: | :---: |
| **Analiz (Dashboard)** | ![Dashboard Light](screenshots/shared/l1.png) | ![Dashboard Dark](screenshots/shared/d1.png) |
| **Başlangıç (Autostart)** | ![Autostart Light](screenshots/shared/l2.png) | ![Autostart Dark](screenshots/shared/d2.png) |
| **Hizmetler (Services)** | ![Services Light](screenshots/shared/l3.png) | ![Services Dark](screenshots/shared/d3.png) |
| **Profiller (Profiles)** | ![Profiles Light](screenshots/shared/l4.png) | ![Profiles Dark](screenshots/shared/d4.png) |

---

## Özellikler

* **Açılış Süresi Analizi:** Sisteminizin açılışındaki donanım, önyükleyici (loader), çekirdek (kernel), initrd (erken başlangıç) ve kullanıcı alanı (userspace) yüklenme sürelerini grafiksel olarak görüntüler.
* **Hizmet Optimizasyonu (systemd):** Sistem servislerinin açılış sürelerini sıralar ve tek tıkla kapatılabilecek güvenli servisleri tespit ederek hızlandırma potansiyeli sunar.
* **Açılış ve Anlık Durum Ayrımı:** Servislerin başlangıç ayarlarını (açılışta çalışsın/çalışmasın) ve o anki çalışma durumlarını (şimdi başlat/durdur) ayrı ayrı yönetebilmenizi sağlar. Çift yönlü işlem önerileri sunar.
* **Özel Profil Yönetimi:** Ofis, Yazılımcı ve Minimum Servis gibi hazır optimizasyon profillerini uygulayabilir veya kendi özel profilinizi oluşturup yedekleyebilirsiniz.
* **Başlangıç Uygulamaları:** Kullanıcı oturumu başladığında otomatik çalışan uygulamaları listeleyebilir, yenilerini ekleyebilir veya kaldırabilirsiniz.
* **PDF Raporlama:** Açılış aşamalarını, en yavaş başlayan 10 hizmeti ve kapatılabilecek hizmetleri içeren bir PDF raporu oluşturur.
* **Yerel Log İzleyici:** Yetki gerektiğinde otomatik olarak yönetici doğrulaması talep ederek servislerin systemd günlük kayıtlarını (journalctl) gösterir.
* **İlk Açılış Turu:** İlk açılışta ilgili bölümleri açarak arayüzün her parçasını oklarla gösteren bir tur başlar. "Bir daha gösterme" seçeneğiyle kapatılabilir; son sayfası GitHub'da yıldız ister.

## Gereksinimler

Uygulamanın çalışması için aşağıdaki paketlerin sisteminizde kurulu olması gerekmektedir:

* python3
* python3-gi (PyGObject)
* python3-gi-cairo
* gir1.2-gtk-3.0
* python3-cairo
* librsvg2-common (SVG ikon görüntüleme)
* systemd (`systemd-analyze`, `systemctl`, `journalctl`)
* sudo

Debian/Ubuntu üzerinde yüklemek için:
```bash
sudo apt install python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-cairo librsvg2-common systemd sudo
```

## Kurulum ve Çalıştırma

### Kaynak Koddan Çalıştırma

Depoyu klonladıktan sonra proje dizininde şu komutla uygulamayı çalıştırabilirsiniz:
```bash
python3 main.py
```

### Debian Paketi (.deb) Kurulumu

* **Arayüz ile Kurulum:** `.deb` paketine çift tıklayarak grafik paket yükleyici ile kolayca yükleyebilirsiniz.
* **Terminal ile Kurulum:**
  ```bash
  sudo dpkg -i bootfn-gui_2.0.0_all.deb
  sudo apt install -f
  ```
  Paket, eski `pardus-boot-analyzer` paketini devralabilmek için `Provides`, `Replaces` ve `Conflicts` alanlarını içerir.

### AppImage Taşınabilir Paket

Kurulum gerektirmeden taşınabilir AppImage olarak çalıştırmak için:
```bash
chmod +x BootFN-GUI-x86_64.AppImage
./BootFN-GUI-x86_64.AppImage
```

### Fedora / openSUSE (RPM) Kurulumu

RPM paketini paket yöneticisiyle kurabilirsiniz:
```bash
sudo dnf install ./bootfn-gui-2.0.0-1*.noarch.rpm
```
veya
```bash
sudo rpm -Uvh ./bootfn-gui-2.0.0-1*.noarch.rpm
```
Spec dosyası: `packaging/rpm/bootfn-gui.spec`.

### Arch Linux (AUR) Kurulumu

Uygulamayı Arch Linux veya tabanlı dağıtımlarda (Manjaro, EndeavourOS vb.) doğrudan AUR üzerinden kurabilirsiniz:
```bash
yay -S bootfn-gui-git
```
veya
```bash
paru -S bootfn-gui-git
```

### Debian ve AppImage Paketi Oluşturma

Yerel Debian paketi `debian/` dizini ve debhelper ile üretilir:
```bash
sudo apt install debhelper devscripts
dpkg-buildpackage -us -uc -b
# çıktı: ../bootfn-gui_2.0.0_all.deb
```

Hızlı fallback (debhelper olmayan sistemlerde):
```bash
./build_deb.sh
```

AppImage oluşturmak için:
```bash
./build_appimage.sh
```

RPM paketi oluşturmak için:
```bash
# Fedora / openSUSE
sudo dnf install rpm-build desktop-file-utils appstream
# openSUSE: sudo zypper install rpm-build desktop-file-utils AppStream

# Debian / Ubuntu
sudo apt install rpm desktop-file-utils appstream

./build_rpm.sh
```
Çıktı: `bootfn-gui-2.0.0-1*.noarch.rpm` (`%check` adımı desktop entry ve AppStream metadata'sını doğrular).

### Yapılandırma ve Veri Taşıma

BootFN ayarlarını `~/.config/bootfn-gui` altında saklar. İlk açılışta eski `~/.config/pardus-boot-analyzer` dizinindeki ayarlar ve özel profiller (`~/.config/boot-manager-profiles`) yeni konuma **kopyalanır**. Eski dosyalar korunur ve asla silinmez.

## Lisans
Bu proje [GPL-3.0 Lisansı](LICENSE) altında lisanslanmıştır.
