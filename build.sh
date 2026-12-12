#!/bin/sh
# Gera o pacote kloja_<versão>_all.deb. Uso: ./build.sh
set -eu
cd "$(dirname "$0")"
VERSAO=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' kloja/__init__.py)
RAIZ=$(mktemp -d)
trap 'rm -rf "$RAIZ"' EXIT
chmod 755 "$RAIZ"
umask 022

for modulo in kloja/*.py; do
    install -Dm644 "$modulo" "$RAIZ/usr/share/kloja/$modulo"
done
install -Dm755 dados/kloja        "$RAIZ/usr/bin/kloja"
install -Dm755 dados/kloja-helper "$RAIZ/usr/libexec/kloja-helper"
install -Dm644 dados/org.kloja.Store.desktop \
    "$RAIZ/usr/share/applications/org.kloja.Store.desktop"
install -Dm644 dados/org.kloja.Store.policy \
    "$RAIZ/usr/share/polkit-1/actions/org.kloja.Store.policy"
install -Dm644 dados/org.kloja.Store.svg \
    "$RAIZ/usr/share/icons/hicolor/scalable/apps/org.kloja.Store.svg"
install -Dm644 dados/org.kloja.Store.metainfo.xml \
    "$RAIZ/usr/share/metainfo/org.kloja.Store.metainfo.xml"

DOC="$RAIZ/usr/share/doc/kloja"
mkdir -p "$DOC"
cat > "$DOC/copyright" <<FIM
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: kloja

Files: *
Copyright: 2026 Miguel
License: Expat
 Permission is hereby granted, free of charge, to any person obtaining a
 copy of this software and associated documentation files (the "Software"),
 to deal in the Software without restriction, including without limitation
 the rights to use, copy, modify, merge, publish, distribute, sublicense,
 and/or sell copies of the Software, and to permit persons to whom the
 Software is furnished to do so, subject to the following conditions:
 .
 The above copyright notice and this permission notice shall be included in
 all copies or substantial portions of the Software.
 .
 THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.
FIM
printf 'kloja (%s) unstable; urgency=low\n\n  * Primeira versão.\n\n -- Miguel <miguel@example.org>  %s\n' \
    "$VERSAO" "$(LC_ALL=C date -R)" | gzip -9n > "$DOC/changelog.gz"

mkdir -p "$RAIZ/DEBIAN"
cat > "$RAIZ/DEBIAN/control" <<FIM
Package: kloja
Version: $VERSAO
Section: admin
Priority: optional
Architecture: all
Depends: python3 (>= 3.11), python3-pyqt6, libqt6svg6, python3-gi, gir1.2-appstream-1.0, appstream, apt, pkexec
Recommends: polkit-kde-agent-1, plasma-integration, breeze-icon-theme, kde-cli-tools, libnotify-bin
Installed-Size: $(du -sk "$RAIZ/usr" | cut -f1)
Maintainer: Miguel <miguel@example.org>
Description: Loja de aplicativos simples para o KDE
 Interface em Python e Qt 6 para encontrar, instalar, atualizar e remover
 aplicativos dos repositórios APT, usando o catálogo AppStream.
FIM

dpkg-deb --root-owner-group --build "$RAIZ" "kloja_${VERSAO}_all.deb"
