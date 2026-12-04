#!/usr/bin/env bash
# =============================================================================
# Gera out/gvc-work_<versão>_all.deb: pacote Debian do GVC WORK (payload + instalador).
# Autor e direitos autorais: Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
# Uso: ./build/make-deb.sh        A versão do pacote vem de apps/version.json.
# O pacote guarda o payload em /usr/share/gvc-work/payload; o postinst roda o gvc-work-setup (instala apps,
# ícones, .desktop e associações) e o prerm remove tudo.
# =============================================================================
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["version"])' "$ROOT/apps/version.json")"
OUT="$ROOT/out"
PKG="$(mktemp -d)"
trap 'rm -rf "$PKG"' EXIT
command -v dpkg-deb >/dev/null 2>&1 || { echo "dpkg-deb não encontrado." >&2; exit 1; }
if [ ! -f "$ROOT/assets/work/hicolor/512x512/apps/gvc-work.png" ]; then
  bash "$ROOT/build/gen-assets.sh"
fi

PL="$PKG/usr/share/gvc-work/payload"
install -d "$PL/apps" "$PL/assets" "$PL/assets/icons/GVC" "$PL/config/applications" "$PL/tools" "$PKG/usr/share/gvc-os" "$PKG/DEBIAN"
cp -a "$ROOT/apps/gvc-work" "$PL/apps/"
install -m 644 "$ROOT/apps/gvc_version.py" "$PL/apps/gvc_version.py"
install -m 644 "$ROOT/apps/version.json" "$PL/apps/version.json"
cp -a "$ROOT/assets/work" "$PL/assets/"
cp -a "$ROOT/assets/icons/GVC/." "$PL/assets/icons/GVC/"
cp -a "$ROOT"/config/applications/gvc-{docs,sheets,slides,pdf,notes,songs,work}.desktop "$PL/config/applications/"
cp -a "$ROOT/config/mime" "$PL/config/"
cp -a "$ROOT"/tools/gvc-{docs,sheets,slides,pdf,notes,songs,work,work-setup,templates} "$PL/tools/"
find "$PL" -name __pycache__ -type d -prune -exec rm -rf {} +
# créditos: em /usr/share/gvc-work (o GVC OS mantém a sua cópia protegida em /usr/share/gvc-os)
install -m 644 "$ROOT/config/gvc-os/CREDITS" "$PKG/usr/share/gvc-work/CREDITS"
rmdir "$PKG/usr/share/gvc-os"

SIZE="$(du -sk "$PKG/usr" | cut -f1)"
cat > "$PKG/DEBIAN/control" <<CTL
Package: gvc-work
Version: $VERSION
Section: editors
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3, python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0, gir1.2-poppler-0.18, python3-openpyxl, fonts-liberation2, gir1.2-gstreamer-1.0, python3-gst-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good
Maintainer: Gustavo Vicente Cardoso (GVC Dev)
Homepage: https://www.instagram.com/gvc.dev/
Description: GVC WORK - suite de produtividade leve (DOCS, SHEETS, SLIDES, PDF, NOTES, SONGS)
 Seis aplicativos GTK3 independentes, com tema escuro do GVC OS e exportacao de PDF limpo.
 Copyright (c) 2026 Gustavo Vicente Cardoso (GVC Dev). Todos os direitos reservados.
CTL
cat > "$PKG/DEBIAN/postinst" <<'PI'
#!/bin/sh
set -e
if [ "$1" = "configure" ]; then
  /usr/share/gvc-work/payload/tools/gvc-work-setup install all --no-deps || true
fi
exit 0
PI
cat > "$PKG/DEBIAN/prerm" <<'PR'
#!/bin/sh
set -e
case "$1" in
  remove|purge) /usr/share/gvc-work/payload/tools/gvc-work-setup remove all || true ;;
esac
exit 0
PR
chmod 755 "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/prerm"
sh -n "$PKG/DEBIAN/postinst"; sh -n "$PKG/DEBIAN/prerm"

mkdir -p "$OUT"
dpkg-deb --root-owner-group --build "$PKG" "$OUT/gvc-work_${VERSION}_all.deb" >/dev/null
echo "Gerado: $OUT/gvc-work_${VERSION}_all.deb"
dpkg-deb -I "$OUT/gvc-work_${VERSION}_all.deb" | sed -n 1,12p
