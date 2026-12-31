Name:           bootfn-gui
Version:        2.0.0
Release:        1%{?dist}
Summary:        BootFN boot time analyzer and service optimizer
License:        GPL-3.0-only AND CC0-1.0
URL:            https://bootfn.ihakkiergin.com
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch

BuildRequires:  desktop-file-utils
%if 0%{?suse_version}
BuildRequires:  AppStream
Requires:       python3-gobject-cairo
Requires:       gdk-pixbuf-loader-rsvg
%else
BuildRequires:  appstream
%endif

Requires:       python3
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       gtk3
Requires:       librsvg2
Requires:       systemd
Requires:       sudo

%description
BootFN ("Boot Faster Now") analyzes your system's boot time, breaks it
down into boot phases and system services, and helps you manage services
and startup applications. It also provides optimization profiles, PDF boot
reports and a journal log viewer.

%prep
%autosetup -n %{name}-%{version}

%build

%install
install -d %{buildroot}%{_datadir}/%{name}
install -d %{buildroot}%{_bindir}
install -d %{buildroot}%{_datadir}/applications
install -d %{buildroot}%{_datadir}/metainfo
install -d %{buildroot}%{_datadir}/pixmaps
install -d %{buildroot}%{_datadir}/icons/hicolor/scalable/apps
install -d %{buildroot}%{_mandir}/man1
install -d %{buildroot}%{_licensedir}/%{name}

cp -a main.py VERSION src ui locale %{buildroot}%{_datadir}/%{name}/
install -m 0644 bootfn-gui.svg %{buildroot}%{_datadir}/%{name}/bootfn-gui.svg
install -m 0644 bootfn-gui.svg %{buildroot}%{_datadir}/pixmaps/bootfn-gui.svg
install -m 0644 bootfn-gui.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/bootfn-gui.svg
install -m 0644 bootfn-gui.desktop %{buildroot}%{_datadir}/applications/bootfn-gui.desktop
install -m 0644 io.github.06ergin06.BootFN.metainfo.xml %{buildroot}%{_datadir}/metainfo/io.github.06ergin06.BootFN.metainfo.xml
install -m 0644 debian/bootfn-gui.1 %{buildroot}%{_mandir}/man1/bootfn-gui.1
install -m 0644 LICENSE %{buildroot}%{_licensedir}/%{name}/LICENSE
install -D -m 0755 debian/launcher/bootfn-gui %{buildroot}%{_bindir}/bootfn-gui

find %{buildroot} -type d -name __pycache__ -prune -exec rm -rf {} +
find %{buildroot} -type f -name '*.py[co]' -delete

%check
desktop-file-validate bootfn-gui.desktop
appstreamcli validate --no-net io.github.06ergin06.BootFN.metainfo.xml

%files
%license %{_licensedir}/%{name}/LICENSE
%{_bindir}/bootfn-gui
%{_datadir}/%{name}
%{_datadir}/applications/bootfn-gui.desktop
%{_datadir}/metainfo/io.github.06ergin06.BootFN.metainfo.xml
%{_datadir}/pixmaps/bootfn-gui.svg
%{_datadir}/icons/hicolor/scalable/apps/bootfn-gui.svg
%{_mandir}/man1/bootfn-gui.1*

%changelog
* Thu Dec 31 2026 İbrahim Hakkı Ergin <ibrahimh.ergin@gmail.com> - 2.0.0-1
- Initial BootFN RPM package
