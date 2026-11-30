#!/usr/bin/env bash
# GVC OS - gera wallpaper, logos e ícones do sistema a partir das fontes oficiais.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOGO_SRC="$ROOT_DIR/assets/logo/GVC_Logo.jpeg"
LOGO_DIR="$ROOT_DIR/assets/logo"
WALL_DIR="$ROOT_DIR/assets/wallpaper"
WALL_SRC="$WALL_DIR/gvc-wallpaper.svg"
PLY_DIR="$ROOT_DIR/config/plymouth/gvc-os"
APP_ICON_DIR="$ROOT_DIR/assets/icons/apps"
ICON_DIR="$ROOT_DIR/assets/icons"

if command -v magick >/dev/null 2>&1; then IM=magick
elif command -v convert >/dev/null 2>&1; then IM=convert
else echo "ERRO: ImageMagick não encontrado (apt install imagemagick)." >&2; exit 1
fi
[ -f "$LOGO_SRC" ] || { echo "ERRO: logo original não encontrada em $LOGO_SRC" >&2; exit 1; }
mkdir -p "$LOGO_DIR" "$WALL_DIR" "$PLY_DIR" "$ICON_DIR" "$APP_ICON_DIR"
WORK_ICON_DIR="$ROOT_DIR/assets/work"
mkdir -p "$WORK_ICON_DIR"

echo "[assets] logo, wallpaper e ícones"
$IM "$LOGO_SRC" -alpha set -fuzz 14% -transparent "#0F1B33" "$LOGO_DIR/gvc-logo-transparent.png"
for size in 512 256 128 64; do
  $IM "$LOGO_SRC" -resize "$size"x"$size" "$LOGO_DIR/gvc-logo-$size.png"
done
$IM "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 320x320 "$PLY_DIR/logo.png"

if [ -f "$WALL_SRC" ]; then
  $IM -background none "$WALL_SRC" -resize '1920x1080!' -strip "$WALL_DIR/wallpaper.png"
else
  $IM -size 1920x1080 xc:'#000000' \
    \( "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 360x360 \) \
    -gravity center -composite "$WALL_DIR/wallpaper.png"
fi
$IM "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 48x48 -background none -gravity center -extent 48x48 "$LOGO_DIR/gvc-logo-start-48.png"

icon_from_app() {
  local source="$1" dest="$2" size="64"
  if [ "$#" -ge 3 ]; then size="$3"; fi
  [ -f "$APP_ICON_DIR/$source.png" ] || return 0
  $IM "$APP_ICON_DIR/$source.png" -background none -trim +repage -resize "$size"x"$size" -gravity center -extent "$size"x"$size" "$ICON_DIR/$dest.png"
}
icon_from_app GVC_COMANDS terminal
icon_from_app GVC_Explorer files
icon_from_app GVC_Settings settings
icon_from_app GVC_Menu start
if [ -f "$APP_ICON_DIR/GVC_Menu.png" ]; then
  $IM "$APP_ICON_DIR/GVC_Menu.png" -background none -trim +repage -resize 48x48 -gravity center -extent 48x48 "$ICON_DIR/start.png"
fi

while IFS=: read -r icon_name source; do
  [ -f "$APP_ICON_DIR/$source.png" ] || continue
  for size in 48 64 128 256 512; do
    target="$ICON_DIR/hicolor/${size}x${size}/apps/$icon_name.png"
    mkdir -p "$(dirname "$target")"
    $IM "$APP_ICON_DIR/$source.png" -background none -trim +repage -resize "$size"x"$size" -gravity center -extent "$size"x"$size" "$target"
  done
done <<'ICON_MAP'
gvc-comands:GVC_COMANDS
gvc-explorer:GVC_Explorer
pcmanfm:GVC_Explorer
gvc-settings:GVC_Settings
gvc-menu:GVC_Menu
imv:GVC_Images
gvc-songs:GVC_Songs
gvc-power:GVC_Power
ICON_MAP

for app in Docs Sheets Slides PDF Notes Work Songs; do
  source="$WORK_ICON_DIR/GVC_$app.png"
  if [ ! -f "$source" ] && [ -f "$APP_ICON_DIR/GVC_$app.png" ]; then
    cp "$APP_ICON_DIR/GVC_$app.png" "$source"
  fi
  [ -f "$source" ] || continue
  lower="$(printf '%s' "$app" | tr '[:upper:]' '[:lower:]')"
  for size in 48 64 128 256 512; do
    target="$ROOT_DIR/assets/work/hicolor/${size}x${size}/apps/gvc-$lower.png"
    mkdir -p "$(dirname "$target")"
    $IM "$source" -background none -trim +repage -resize "$size"x"$size" -gravity center -extent "$size"x"$size" "$target"
  done
done

echo "[assets] concluído."
