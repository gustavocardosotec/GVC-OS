#!/usr/bin/env bash
# GVC OS - gera variações otimizadas da logo, logo do Plymouth e papel de parede.
# Requer: ImageMagick (comando `convert` ou `magick`).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT_DIR/assets/logo/GVC_Logo.jpeg"
LOGO_DIR="$ROOT_DIR/assets/logo"
WALL_DIR="$ROOT_DIR/assets/wallpaper"
PLY_DIR="$ROOT_DIR/config/plymouth/gvc-os"

# Cor de fundo da logo original (azul-marinho) removida para gerar transparência.
BG_COLOR="#0F1B33"
FUZZ="14%"

if command -v magick >/dev/null 2>&1; then IM="magick"
elif command -v convert >/dev/null 2>&1; then IM="convert"
else echo "ERRO: ImageMagick não encontrado (apt install imagemagick)." >&2; exit 1
fi

[ -f "$SRC" ] || { echo "ERRO: logo original não encontrada em $SRC" >&2; exit 1; }
mkdir -p "$LOGO_DIR" "$WALL_DIR" "$PLY_DIR"

echo "[assets] logo com fundo transparente"
$IM "$SRC" -alpha set -fuzz "$FUZZ" -transparent "$BG_COLOR" "$LOGO_DIR/gvc-logo-transparent.png"

for s in 512 256 128 64; do
  echo "[assets] ícone ${s}px"
  $IM "$SRC" -resize "${s}x${s}" "$LOGO_DIR/gvc-logo-${s}.png"
done

echo "[assets] logo para Plymouth (fundo transparente, 320px)"
$IM "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 320x320 "$PLY_DIR/logo.png"

echo "[assets] papel de parede 1920x1080 (preto sólido + logo centralizada)"
$IM -size 1920x1080 xc:'#000000' \
  \( "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 360x360 \) \
  -gravity center -composite "$WALL_DIR/wallpaper.png"


echo "[assets] ícone do Menu Iniciar (logo transparente, 48px)"
$IM "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 48x48 -background none -gravity center -extent 48x48 "$LOGO_DIR/gvc-logo-start-48.png"

echo "[assets] ícones da dock (brancos, 64px)"
ICON_DIR="$ROOT_DIR/assets/icons"
mkdir -p "$ICON_DIR"
base() { $IM -size 256x256 xc:none -stroke white -strokewidth 14 -fill none "$@"; }

# apps (grade 3x3)
$IM -size 256x256 xc:none -fill white -stroke none \
  -draw "roundrectangle 46,46 86,86 8,8"   -draw "roundrectangle 108,46 148,86 8,8"   -draw "roundrectangle 170,46 210,86 8,8" \
  -draw "roundrectangle 46,108 86,148 8,8" -draw "roundrectangle 108,108 148,148 8,8" -draw "roundrectangle 170,108 210,148 8,8" \
  -draw "roundrectangle 46,170 86,210 8,8" -draw "roundrectangle 108,170 148,210 8,8" -draw "roundrectangle 170,170 210,210 8,8" \
  -resize 64x64 "$ICON_DIR/apps.png"

# terminal (GVC COMANDS)
base -draw "roundrectangle 28,48 228,208 24,24" -draw "polyline 72,100 112,130 72,160" -draw "line 128,164 180,164" -resize 64x64 "$ICON_DIR/terminal.png"
# arquivos
base -draw "polyline 28,64 100,64 120,88 228,88 228,200 28,200 28,64" -resize 64x64 "$ICON_DIR/files.png"
# configurações (controles deslizantes)
base -draw "line 40,72 216,72" -draw "line 40,128 216,128" -draw "line 40,184 216,184" \
  -fill white -draw "circle 160,72 160,92" -draw "circle 96,128 96,148" -draw "circle 150,184 150,204" -resize 64x64 "$ICON_DIR/settings.png"
# energia
base -draw "arc 56,64 200,208 -50,230" -draw "line 128,36 128,124" -resize 64x64 "$ICON_DIR/power.png"

echo "[assets] ícones do GVC WORK (hicolor 48..512, a partir de assets/work/GVC_*.png)"
WORK_DIR_ICONS="$ROOT_DIR/assets/work"
for app in Docs Sheets Slides PDF Notes Work; do
  src="$WORK_DIR_ICONS/GVC_${app}.png"
  [ -f "$src" ] || continue
  lower="$(printf '%s' "$app" | tr '[:upper:]' '[:lower:]')"
  for sz in 48 64 128 256 512; do
    mkdir -p "$WORK_DIR_ICONS/hicolor/${sz}x${sz}/apps"
    $IM "$src" -background none -resize "${sz}x${sz}" -gravity center -extent "${sz}x${sz}" "$WORK_DIR_ICONS/hicolor/${sz}x${sz}/apps/gvc-${lower}.png"
  done
done

echo "[assets] concluído."
