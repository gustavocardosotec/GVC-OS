#!/usr/bin/env bash
# Gera config/themes/waybar-{dark,light}.css = tokens do tema + config/waybar/aurora.css.
set -euo pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
for t in dark light; do cat "$R/config/themes/tokens-$t.css" "$R/config/waybar/aurora.css" > "$R/config/themes/waybar-$t.css"; done
cp "$R/config/themes/waybar-dark.css" "$R/config/waybar/style.css"
