#!/usr/bin/env bash

# Como executar:
#   1) Clique duas vezes neste arquivo no Windows (detecta Git Bash e repassa para o WSL), OU
#   2) No terminal (WSL) do VS Code dentro desta pasta, rode: ./gerar_iso.sh

# Se abriu pelo Git Bash / MSYS2 / Cygwin no Windows, redireciona para o WSL e mantém a janela aberta
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*)
    SCRIPT_DIR_WIN="$(cd "$(dirname "$0")" && pwd -W)"
    SCRIPT_NAME="$(basename "$0")"
    if command -v wsl.exe >/dev/null 2>&1; then
      wsl.exe -e bash -lc "p=\$(wslpath -u '${SCRIPT_DIR_WIN}'); cd \"\$p\" && chmod +x '${SCRIPT_NAME}' && ./'${SCRIPT_NAME}'"
    else
      echo "Erro: wsl.exe nao encontrado."
    fi
    echo ""
    read -r -p "Pressione Enter para fechar..."
    exit 0
    ;;
esac

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${SCRIPT_DIR}/iso"
mkdir -p "$OUT_DIR"

for cmd in grub-mkrescue xorriso; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Erro: '$cmd' nao encontrado neste sistema."
    echo "Instale com: sudo apt update && sudo apt install -y xorriso grub-pc-bin grub-efi-amd64-bin mtools"
    exit 1
  fi
done

TIMESTAMP="$(date '+%d-%m-%Y_%H-%M')"
ISO_NAME="GVC-OS.x64_${TIMESTAMP}.iso"
ISO_PATH="${OUT_DIR}/${ISO_NAME}"

STAGING_DIR="$(mktemp -d /tmp/gvc_iso_staging.XXXXXX)"
trap 'rm -rf "$STAGING_DIR"' EXIT

EXCLUDES=(
  "iso"
  "out"
  "dist"
  "target"
  "tmp"
  "temp"
  ".cache"
  "__pycache__"
  ".pytest_cache"
  "node_modules"
  "*.tmp"
  "*.temp"
  "*.bak"
  "*.log"
  "*.iso"
  "*.swp"
  "*~"
  ".DS_Store"
  "Thumbs.db"
  ".git"
  ".gitignore"
  ".gitattributes"
  ".github"
  ".gitlab"
  ".svn"
  ".hg"
  "CLAUDE.md"
  ".claude"
  "README.md"
  "README*"
  "CHANGELOG.md"
  "CHANGELOG*"
  "CREDITS"
  "NOTICE"
  "LICENSE*"
  "docs"
  "doc"
  "tests"
  "test"
  ".vscode"
  ".idea"
  ".cursor"
  ".aider"
  ".continue"
  "gerar_iso.sh"
)

FIND_PRUNES=()
for item in "${EXCLUDES[@]}"; do
  if [ ${#FIND_PRUNES[@]} -gt 0 ]; then
    FIND_PRUNES+=("-o")
  fi
  FIND_PRUNES+=("-name" "$item")
done

if [ -d "${SCRIPT_DIR}/build/iso" ]; then
  SOURCE_ROOT="${SCRIPT_DIR}/build/iso"
else
  SOURCE_ROOT="$SCRIPT_DIR"
fi

(
  cd "$SOURCE_ROOT"
  find . \( "${FIND_PRUNES[@]}" \) -prune -o -exec cp -a --parents {} "$STAGING_DIR/" \;
)

if [ ! -f "${STAGING_DIR}/boot/grub/grub.cfg" ]; then
  mkdir -p "${STAGING_DIR}/boot/grub"
  cat > "${STAGING_DIR}/boot/grub/grub.cfg" <<'EOF_GRUB'
set default=0
set timeout=5

menuentry "GVC OS (x64)" {
  echo "Carregando GVC OS..."
}
EOF_GRUB
fi

grub-mkrescue -o "$ISO_PATH" "$STAGING_DIR"

echo ""
echo "ISO gerada em: $ISO_PATH"
ls -lh "$ISO_PATH"