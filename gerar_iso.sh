#!/usr/bin/env bash

# Se estiver rodando fora do WSL (ex.: Git Bash no Windows ao clicar no .sh), relança dentro do WSL
if ! grep -qi microsoft /proc/version 2>/dev/null; then
  if command -v wsl.exe >/dev/null 2>&1; then
    WIN_PATH="$(cd "$(dirname "$0")" && pwd -W 2>/dev/null || pwd)"
    WSL_PATH="$(wsl.exe wslpath -u "$WIN_PATH" 2>/dev/null | tr -d '\r')"
    exec wsl.exe -e bash -lc "cd '$WSL_PATH' && bash ./gerar_iso.sh"
  else
    echo "Erro: este script precisa do WSL (Debian) para rodar grub-mkrescue."
    read -r -p "Pressione Enter para sair..."
    exit 1
  fi
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${SCRIPT_DIR}/iso"
mkdir -p "$OUT_DIR"

TIMESTAMP="$(date '+%d-%m-%Y_%H-%M')"
ISO_NAME="GVC-OS.x64_${TIMESTAMP}.iso"
ISO_PATH="${OUT_DIR}/${ISO_NAME}"

STAGING_DIR="$(mktemp -d /tmp/gvc_iso_staging.XXXXXX)"
trap 'rm -rf "$STAGING_DIR"' EXIT

EXCLUDES=(
  "iso" "out" "dist" "target" "tmp" "temp" ".cache" "__pycache__" ".pytest_cache"
  "node_modules" "*.tmp" "*.temp" "*.bak" "*.log" "*.iso" "*.swp" "*~"
  ".DS_Store" "Thumbs.db" ".git" ".gitignore" ".gitattributes" ".github"
  ".gitlab" ".svn" ".hg" "CLAUDE.md" ".claude" "README.md" "README*"
  "CHANGELOG.md" "CHANGELOG*" "CREDITS" "NOTICE" "LICENSE*" "docs" "doc"
  "tests" "test" ".vscode" ".idea" ".cursor" ".aider" ".continue" "gerar_iso.sh"
)

FIND_PRUNES=()
for item in "${EXCLUDES[@]}"; do
  [ ${#FIND_PRUNES[@]} -gt 0 ] && FIND_PRUNES+=("-o")
  FIND_PRUNES+=("-name" "$item")
done

if [ -d "${SCRIPT_DIR}/build/iso" ]; then
  SOURCE_ROOT="${SCRIPT_DIR}/build/iso"
else
  SOURCE_ROOT="$SCRIPT_DIR"
fi

(
  cd "$SOURCE_ROOT" && find . \( "${FIND_PRUNES[@]}" \) -prune -o -exec cp -a --parents {} "$STAGING_DIR/" \;
)

if [ ! -f "${STAGING_DIR}/boot/grub/grub.cfg" ]; then
  mkdir -p "${STAGING_DIR}/boot/grub"
  printf 'set default=0\nset timeout=5\n\nmenuentry "GVC OS (x64)" {\n  echo "Carregando GVC OS..."\n}\n' > "${STAGING_DIR}/boot/grub/grub.cfg"
fi

grub-mkrescue -o "$ISO_PATH" "$STAGING_DIR"

if [ -f "$ISO_PATH" ] && command -v cmd.exe >/dev/null 2>&1; then
  WIN_USER="$(cmd.exe /c "echo %USERNAME%" 2>/dev/null | tr -d '\r' || true)"
  if [ -n "$WIN_USER" ]; then
    cp "$ISO_PATH" "/mnt/c/Users/${WIN_USER}/Desktop/${ISO_NAME}" 2>/dev/null || \
    cp "$ISO_PATH" "/mnt/c/Users/${WIN_USER}/OneDrive/Desktop/${ISO_NAME}" 2>/dev/null || true
  fi
fi

echo "--- RESULTADO ---"
ls -la "$OUT_DIR"