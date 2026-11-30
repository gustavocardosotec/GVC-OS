cat <<'EOF' > gerar_iso.sh && chmod +x gerar_iso.sh && ./gerar_iso.sh
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${SCRIPT_DIR}/iso"
mkdir -p "$OUT_DIR"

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

if command -v cmd.exe >/dev/null 2>&1; then
  WIN_USER="$(cmd.exe /c "echo %USERNAME%" 2>/dev/null | tr -d '\r' || true)"
  if [ -n "${WIN_USER}" ]; then
    if [ -d "/mnt/c/Users/${WIN_USER}/Desktop" ]; then
      cp "$ISO_PATH" "/mnt/c/Users/${WIN_USER}/Desktop/${ISO_NAME}"
    elif [ -d "/mnt/c/Users/${WIN_USER}/OneDrive/Desktop" ]; then
      cp "$ISO_PATH" "/mnt/c/Users/${WIN_USER}/OneDrive/Desktop/${ISO_NAME}"
    fi
  fi
fi

echo ""
echo "ISO gerada com sucesso:"
ls -lh "$ISO_PATH"
EOF