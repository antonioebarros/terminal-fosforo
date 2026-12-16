Name: terminal-fosforo
Version: %{versao}
Release: 1
Summary: Emulador de terminal GTK com painéis e consultas do sistema
License: LicenseRef-All-Rights-Reserved
BuildArch: noarch
Requires: python3 >= 3.10
Requires: python3-gobject, python3-cairo, python3-pillow, gtk3, vte291
Requires: bash, librsvg2, dnf, rpm, util-linux, iproute
Suggests: pciutils, usbutils, kmod
AutoReqProv: no

%description
Terminal Fósforo oferece abas, divisão de painéis, temas e informações do sistema.

%install
mkdir -p "%{buildroot}"
cp -a "%{arvore}/usr" "%{buildroot}/"

%files
/usr/bin/terminal-fosforo
/usr/share/terminal-fosforo
/usr/share/applications/terminal-fosforo.desktop
/usr/share/icons/hicolor/*/apps/terminal-fosforo.*
/usr/share/doc/terminal-fosforo
