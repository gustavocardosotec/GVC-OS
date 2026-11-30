# GVC OS - inicia o compositor Wayland automaticamente no tty1
# (bash em modo login também carrega o .bashrc)
if [ -n "${BASH_VERSION:-}" ] && [ -f "$HOME/.bashrc" ]; then . "$HOME/.bashrc"; fi

if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${DISPLAY:-}" ] && [ "$(tty)" = "/dev/tty1" ]; then
  # Em máquina virtual sem 3D o renderizador por software evita tela preta; em hardware real usa a GPU.
  if command -v systemd-detect-virt >/dev/null 2>&1 && systemd-detect-virt -q; then
    export WLR_RENDERER=pixman WLR_NO_HARDWARE_CURSORS=1
  fi
  export XDG_CURRENT_DESKTOP=labwc XDG_SESSION_TYPE=wayland
  mkdir -p "$HOME/.cache"
  # Sem 'exec': se o compositor falhar, o terminal continua disponível (e o log fica em ~/.cache/labwc.log).
  # Reinício rápido da sessão gráfica: "gvc-dev-sync --session" cria ~/.cache/gvc-restart-session e sai do labwc;
  # o laço abaixo sobe o labwc de novo sem precisar de novo login.
  while :; do
    labwc >"$HOME/.cache/labwc.log" 2>&1 || echo "labwc terminou com erro; veja ~/.cache/labwc.log"
    if [ -f "$HOME/.cache/gvc-restart-session" ]; then rm -f "$HOME/.cache/gvc-restart-session"; continue; fi
    break
  done
fi
