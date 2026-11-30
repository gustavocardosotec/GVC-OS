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
$IM "$LOGO_DIR/gvc-logo-transparent.png" -trim +repage -resize 300x300 "$PLY_DIR/logo.png"
# Barra de progresso do boot (Aurora): trilho 230x6 e preenchimento branco, cantos de 3px
$IM -size 230x6 xc:none -fill 'rgba(255,255,255,0.20)' -draw 'roundrectangle 0,0 229,5 3,3' "$PLY_DIR/bar-track.png"
$IM -size 230x6 xc:none -fill white -draw 'roundrectangle 0,0 229,5 3,3' "$PLY_DIR/bar-fill.png"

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

# Tema de ícones GVC: os ícones dos tipos de arquivo aparecem com a marca da suíte
# no PCManFM, enquanto os demais ícones continuam herdando do Adwaita.
GVC_THEME_DIR="$ICON_DIR/GVC"
mkdir -p "$GVC_THEME_DIR"
cat > "$GVC_THEME_DIR/index.theme" <<'THEME'
[Icon Theme]
Name=GVC
Comment=Ícones GVC com compatibilidade Adwaita
Inherits=Adwaita,hicolor
Directories=48x48/mimetypes,64x64/mimetypes,128x128/mimetypes,256x256/mimetypes,512x512/mimetypes

[48x48/mimetypes]
Size=48
Context=MimeTypes
Type=Fixed

[64x64/mimetypes]
Size=64
Context=MimeTypes
Type=Fixed

[128x128/mimetypes]
Size=128
Context=MimeTypes
Type=Fixed

[256x256/mimetypes]
Size=256
Context=MimeTypes
Type=Fixed

[512x512/mimetypes]
Size=512
Context=MimeTypes
Type=Fixed
THEME

while IFS=: read -r mime_name app_id; do
  for size in 48 64 128 256 512; do
    source="$WORK_ICON_DIR/hicolor/${size}x${size}/apps/gvc-$app_id.png"
    target="$GVC_THEME_DIR/${size}x${size}/mimetypes/$mime_name.png"
    [ -f "$source" ] || continue
    mkdir -p "$(dirname "$target")"
    cp "$source" "$target"
  done
done <<'MIME_ICON_MAP'
application-x-gvcdoc:docs
application-vnd.openxmlformats-officedocument.wordprocessingml.document:docs
text-html:docs
application-vnd.ms-excel:sheets
application-vnd.openxmlformats-officedocument.spreadsheetml.sheet:sheets
text-csv:sheets
application-x-gvcslides:slides
application-vnd.openxmlformats-officedocument.presentationml.presentation:slides
application-pdf:pdf
text-plain:notes
text-markdown:notes
text-x-python:notes
application-x-shellscript:notes
application-json:notes
audio-mpeg:songs
audio-flac:songs
audio-ogg:songs
audio-opus:songs
audio-x-opus+ogg:songs
audio-wav:songs
audio-x-wav:songs
MIME_ICON_MAP

echo "[assets] concluído."
