#!/usr/bin/env bash
# Tira prints da sessão (grim) para conferir o visual: dock/desktop, GVC Menu aberto e uma janela de app.
# Uso (dentro da sessão gráfica do GVC OS): bash build/capture-ui.sh   -> ~/gvc-prints/*.png
set -euo pipefail
OUT="$HOME/gvc-prints"; mkdir -p "$OUT"
command -v grim >/dev/null || { echo "grim não encontrado" >&2; exit 1; }
echo "1/3 desktop em 5s: deixe a área de trabalho limpa"; sleep 5; grim "$OUT/1-desktop.png"
echo "2/3 abrindo o GVC Menu"; (gvc-menu >/dev/null 2>&1 &); sleep 3; grim "$OUT/2-menu.png"; gvc-menu >/dev/null 2>&1 || true; sleep 1
echo "3/3 abrindo o GVC DOCS"; (gvc-docs >/dev/null 2>&1 &); sleep 5; grim "$OUT/3-janela.png"
echo "Pronto: envie os arquivos de $OUT"
