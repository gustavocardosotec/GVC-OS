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

echo "[assets] concluído."
