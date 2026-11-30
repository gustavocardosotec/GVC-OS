#!/usr/bin/env bash

# ============================================================
# GVC OS - GERADOR DE ISO
# ============================================================
#
# COMO EXECUTAR:
#
# 1. Abra o terminal dentro da pasta build.
#
# 2. Dê permissão de execução:
#    chmod +x gerar_iso.sh
#
# 3. Execute o gerador:
#    sudo ./gerar_iso.sh
#
# SAÍDA:
#    build/iso/GVC-OS.x64.iso
#
# REQUISITOS:
#    Debian ou Ubuntu (incluindo WSL).
#    Conexão com a internet.
#    Permissão de administrador (sudo).
#
# OBSERVAÇÃO:
#    O processo baixa os pacotes necessários e constrói
#    uma ISO Debian Live com suporte a BIOS e UEFI.
#
# ============================================================

#!/usr/bin/env bash
set -Eeuo pipefail

# GVC OS - Gerador de ISO Debian Live
# Local: build/gerar_iso.sh
# Saída: build/iso/GVC-OS.x64.iso

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
OUTPUT_DIR="$SCRIPT_DIR/iso"
WORK_DIR="$SCRIPT_DIR/.live-build"
ISO_NAME="GVC-OS.x64.iso"

RED='\033[0;31m'
GREEN='\033[0;32m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[GVC OS]${NC} $*"
}

error() {
    echo -e "${RED}[ERRO]${NC} $*" >&2
    exit 1
}

trap 'error "Falha na linha $LINENO."' ERR

# Verificações
[[ -f /etc/debian_version ]] || error "Execute no Debian, Ubuntu ou WSL Ubuntu."
[[ "$(dpkg --print-architecture)" == "amd64" ]] || error "Somente arquitetura amd64."
[[ "$EUID" -eq 0 ]] || error "Execute com sudo."

mkdir -p "$OUTPUT_DIR"

# Dependências
log "Instalando dependências..."

apt-get update

apt-get install -y \
    live-build \
    debootstrap \
    xorriso \
    squashfs-tools \
    grub-pc-bin \
    grub-efi-amd64-bin \
    grub-efi-amd64-signed \
    shim-signed \
    mtools \
    dosfstools \
    ca-certificates

# Preparar build
mkdir -p "$WORK_DIR"
cd "$WORK_DIR"

log "Configurando Debian Live..."

lb clean --purge || true

lb config \
    --mode debian \
    --distribution stable \
    --architectures amd64 \
    --binary-images iso-hybrid \
    --bootloaders "grub-efi,grub-pc" \
    --archive-areas "main contrib non-free non-free-firmware" \
    --debian-installer none \
    --apt-recommends true \
    --iso-application "GVC OS" \
    --iso-publisher "GVC OS" \
    --iso-volume "GVC_OS"

# Pacotes
mkdir -p config/package-lists

cat > config/package-lists/gvc-os.list.chroot <<'EOF'
linux-image-amd64
live-boot
systemd
systemd-sysv
sudo
network-manager
locales
keyboard-configuration
ca-certificates
curl
wget
git
nano
vim
xorg
lightdm
xfce4
xfce4-terminal
firefox-esr
gparted
parted
ntfs-3g
dosfstools
EOF

# Personalização
mkdir -p config/includes.chroot/etc

cat > config/includes.chroot/etc/os-release <<'EOF'
NAME="GVC OS"
PRETTY_NAME="GVC OS - Debian Linux"
ID=gvc-os
ID_LIKE=debian
VERSION="1.0"
VERSION_ID="1.0"
EOF

echo "gvc-os" > config/includes.chroot/etc/hostname

mkdir -p config/includes.chroot/etc/skel

cat > config/includes.chroot/etc/skel/README-GVC.txt <<'EOF'
Bem-vindo ao GVC OS!
Sistema operacional baseado no Debian GNU/Linux.
Ambiente gráfico XFCE.
EOF

# Construção
log "Construindo ISO. Isso pode demorar..."

lb build

# Localizar ISO
GENERATED_ISO=""

for file in "$WORK_DIR"/*.iso; do
    if [[ -f "$file" ]]; then
        GENERATED_ISO="$file"
        break
    fi
done

[[ -n "$GENERATED_ISO" ]] || error "Nenhuma ISO foi gerada."

# Validar
log "Validando ISO..."

xorriso -indev "$GENERATED_ISO" -report_el_torito plain

# Copiar resultado
cp -f "$GENERATED_ISO" "$OUTPUT_DIR/$ISO_NAME"

# SHA256
sha256sum "$OUTPUT_DIR/$ISO_NAME" \
    > "$OUTPUT_DIR/$ISO_NAME.sha256"

log "ISO gerada com sucesso!"

echo
echo "======================================"
echo " GVC OS - BUILD FINALIZADO"
echo "======================================"
echo
echo "ISO: $OUTPUT_DIR/$ISO_NAME"
echo "Tamanho:"
ls -lh "$OUTPUT_DIR/$ISO_NAME"
echo
