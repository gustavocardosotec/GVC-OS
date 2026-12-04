# GVC OS - inicia o compositor Wayland automaticamente no tty1
# (bash em modo login também carrega o .bashrc)
if [ -n "${BASH_VERSION:-}" ] && [ -f "$HOME/.bashrc" ]; then . "$HOME/.bashrc"; fi

if [ -z "${WAYLAND_DISPLAY:-}" ] && [ -z "${DISPLAY:-}" ] && [ "$(tty)" = "/dev/tty1" ]; then
  # Máquina virtual, modo seguro (nomodeset) ou gvc.safe=1: renderizador por software evita tela preta.
  # Em hardware real usa a GPU; se o compositor cair logo ao iniciar, tenta de novo por software.
  safe=0
  if command -v systemd-detect-virt >/dev/null 2>&1 && systemd-detect-virt -q; then safe=1; fi
  if grep -qwE 'nomodeset|gvc.safe=1' /proc/cmdline 2>/dev/null; then safe=1; fi
  export LANG=pt_BR.UTF-8 LC_TIME=pt_BR.UTF-8
  export XDG_CURRENT_DESKTOP=labwc XDG_SESSION_TYPE=wayland
  mkdir -p "$HOME/.cache"
  # Sem 'exec': se o compositor falhar, o terminal continua disponível (e o log fica em ~/.cache/labwc.log).
  # Reinício rápido da sessão gráfica: "gvc-dev-sync --session" cria ~/.cache/gvc-restart-session e sai do labwc;
  # o laço abaixo sobe o labwc de novo sem precisar de novo login.
  while :; do
    if [ "$safe" = "1" ]; then export WLR_RENDERER=pixman WLR_NO_HARDWARE_CURSORS=1; fi
    started="$(date +%s)"
    labwc >"$HOME/.cache/labwc.log" 2>&1
    status=$?
    if [ -f "$HOME/.cache/gvc-restart-session" ]; then rm -f "$HOME/.cache/gvc-restart-session"; continue; fi
    if [ "$status" -ne 0 ] && [ "$safe" = "0" ] && [ $(( $(date +%s) - started )) -lt 8 ]; then
      echo "labwc falhou ao iniciar com a GPU; tentando em modo de compatibilidade (software)..."
      cp "$HOME/.cache/labwc.log" "$HOME/.cache/labwc-gpu-falha.log" 2>/dev/null || true
      safe=1
      continue
    fi
    [ "$status" -eq 0 ] || echo "labwc terminou com erro; veja ~/.cache/labwc.log"
    break
  done
fi
