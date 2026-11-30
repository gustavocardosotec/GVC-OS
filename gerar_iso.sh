
#!/usr/bin/env bash

# ================================================================
# GVC OS - GERADOR AUTOMATICO DE ISO
# ================================================================
#
# COMO EXECUTAR:
#
# LINUX (DEBIAN / UBUNTU):
#   1. Abra um terminal nesta pasta.
#   2. Execute:
#        chmod +x gerar_iso.sh
#        sudo ./gerar_iso.sh
#
# WINDOWS:
#   1. Tenha o WSL instalado com Debian ou Ubuntu.
#   2. Se tiver Git Bash associado a arquivos .sh, basta
#      clicar duas vezes neste arquivo.
#   3. Ou execute pelo Git Bash:
#        ./gerar_iso.sh
#
# WSL:
#   Abra o terminal Debian/Ubuntu na pasta do projeto e execute:
#        chmod +x gerar_iso.sh
#        sudo ./gerar_iso.sh
#
# RESULTADO:
#   A ISO será criada automaticamente em:
#
#        ./iso/GVC-OS.x64_DD-MM-AAAA_HH-MM.iso
#
#   Também será criado:
#        ./iso/GVC-OS.x64_DD-MM-AAAA_HH-MM.iso.sha256
#
# CARACTERISTICAS:
#   - Debian Live
#   - Kernel Linux real
#   - Initramfs
#   - Sistema de arquivos SquashFS
#   - Boot BIOS e UEFI
#   - GRUB
#   - Ambiente gráfico XFCE
#   - Arquivos do projeto em /opt/gvc-os
#
# EXCLUSOES:
#   Documentação, arquivos Git, arquivos de IDE, caches,
#   testes, temporários, backups, logs e ISOs anteriores.
#
# IMPORTANTE:
#   É necessário ter internet e um WSL Debian/Ubuntu ou
#   sistema Debian/Ubuntu instalado.
#
#   No Windows, clicar duas vezes em .sh depende de uma
#   associação com Git Bash. O Windows não executa .sh
#   nativamente. Para duplo clique garantido, use também
#   o arquivo executar_no_windows.bat.
#
# ================================================================

set -Eeuo pipefail

# ------------------------------------------------
# DETECTAR WINDOWS / GIT BASH / MSYS2
# ------------------------------------------------

case "$(uname -s 2>/dev/null || true)" in
    MINGW*|MSYS*|CYGWIN*)

        echo "[GVC OS] Windows detectado."

        if ! command -v wsl.exe >/dev/null 2>&1; then
            echo "[ERRO] WSL nao encontrado."
            echo "Instale o WSL com Debian ou Ubuntu."
            exit 1
        fi

        SCRIPT_DIR_WIN="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -W)"

        echo "[GVC OS] Encaminhando execucao para o WSL..."

        set +e

        MSYS_NO_PATHCONV=1 wsl.exe -e bash -lc '
            set -e
            PROJECT_DIR="$(wslpath -u "$1")"
            exec bash "$PROJECT_DIR/gerar_iso.sh" "${@:2}"
        ' _ "$SCRIPT_DIR_WIN" "$@"

        STATUS=$?

        set -e
        exit "$STATUS"
        ;;
esac

# ------------------------------------------------
# CONFIGURACOES
# ------------------------------------------------

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(cd -- "$(dirname -- "$SCRIPT_PATH")" && pwd -P)"

OUTPUT_DIR="$SCRIPT_DIR/iso"
ISO_NAME="GVC-OS.x64_$(date '+%d-%m-%Y_%H-%M').iso"

ISO_PATH="$OUTPUT_DIR/$ISO_NAME"
BUILD_DIR=""

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[GVC OS]${NC} $*"
}

warn() {
    echo -e "${YELLOW}[AVISO]${NC} $*"
}

error() {
    echo -e "${RED}[ERRO]${NC} $*" >&2
    exit 1
}

# ------------------------------------------------
# VALIDACOES
# ------------------------------------------------

if [[ ! -f /etc/debian_version ]]; then
    error "Sistema nao suportado. Use Debian, Ubuntu ou WSL com uma dessas distribuicoes."
fi

if [[ "$(dpkg --print-architecture)" != "amd64" ]]; then
    error "Este gerador atualmente suporta somente amd64."
fi

if [[ "$EUID" -ne 0 ]]; then
    log "Solicitando permissao administrativa..."
    exec sudo -E bash "$SCRIPT_PATH" "$@"
fi

# ------------------------------------------------
# PREPARAR DIRETORIOS
# ------------------------------------------------

mkdir -p "$OUTPUT_DIR"

# O live-build nao aceita caminhos com espacos.
# A compilacao acontece em /var/tmp.
# A ISO final continua na pasta original do script.

BUILD_DIR="$(mktemp -d /var/tmp/gvc-os-build.XXXXXX)"

BUILD_LOG="$OUTPUT_DIR/build.log"

cleanup() {
    if [[ -n "${BUILD_DIR:-}" && -d "$BUILD_DIR" ]]; then
        rm -rf -- "$BUILD_DIR"
    fi
}

trap cleanup EXIT

# ------------------------------------------------
# INSTALAR DEPENDENCIAS
# ------------------------------------------------

log "Instalando dependencias..."

export DEBIAN_FRONTEND=noninteractive

apt-get update

apt-get install -y \
    live-build \
    debootstrap \
    xorriso \
    squashfs-tools \
    grub-pc-bin \
    grub-efi-amd64-bin \
    mtools \
    dosfstools \
    rsync \
    ca-certificates

# ------------------------------------------------
# CONFIGURAR DEBIAN LIVE
# ------------------------------------------------

log "Preparando ambiente de compilacao..."

cd "$BUILD_DIR"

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
    --iso-volume "GVC_OS" \
    --memtest none

# ------------------------------------------------
# PACOTES DO SISTEMA
# ------------------------------------------------

mkdir -p config/package-lists

cat > config/package-lists/gvc-os.list.chroot <<'PACKAGES'
linux-image-amd64
live-boot
live-config
live-config-systemd
systemd
systemd-sysv
sudo
network-manager
network-manager-gnome
locales
keyboard-configuration
console-setup
ca-certificates
curl
wget
git
nano
vim
less
bash-completion
pciutils
usbutils
lshw
dosfstools
ntfs-3g
parted
gparted
xorg
xserver-xorg
lightdm
xfce4
xfce4-terminal
firefox-esr
PACKAGES

# ------------------------------------------------
# EXCLUIR ARQUIVOS DESNECESSARIOS
# ------------------------------------------------

log "Preparando arquivos do projeto..."

PROJECT_PAYLOAD="$BUILD_DIR/config/includes.chroot/opt/gvc-os"

mkdir -p "$PROJECT_PAYLOAD"

rsync -a \
    --exclude='iso/' \
    --exclude='out/' \
    --exclude='dist/' \
    --exclude='target/' \
    --exclude='tmp/' \
    --exclude='temp/' \
    --exclude='.live-build/' \
    --exclude='.cache/' \
    --exclude='__pycache__/' \
    --exclude='.pytest_cache/' \
    --exclude='node_modules/' \
    --exclude='.git/' \
    --exclude='.github/' \
    --exclude='.gitlab/' \
    --exclude='.svn/' \
    --exclude='.hg/' \
    --exclude='.claude/' \
    --exclude='.vscode/' \
    --exclude='.idea/' \
    --exclude='.cursor/' \
    --exclude='.aider/' \
    --exclude='.continue/' \
    --exclude='docs/' \
    --exclude='doc/' \
    --exclude='tests/' \
    --exclude='test/' \
    --exclude='CLAUDE.md' \
    --exclude='README*' \
    --exclude='CHANGELOG*' \
    --exclude='CREDITS' \
    --exclude='NOTICE' \
    --exclude='LICENSE*' \
    --exclude='.gitignore' \
    --exclude='.gitattributes' \
    --exclude='gerar_iso.sh' \
    --exclude='*.tmp' \
    --exclude='*.temp' \
    --exclude='*.bak' \
    --exclude='*.log' \
    --exclude='*.iso' \
    --exclude='*.swp' \
    --exclude='*~' \
    --exclude='.DS_Store' \
    --exclude='Thumbs.db' \
    "$SCRIPT_DIR/" \
    "$PROJECT_PAYLOAD/"

cat > "$PROJECT_PAYLOAD/LEIA-ME-GVC.txt" <<'EOF'
GVC OS

Arquivos originais do projeto GVC OS.
Os arquivos foram preservados em /opt/gvc-os.

Sistema base: Debian GNU/Linux.
Ambiente gráfico: XFCE.
Modo de inicializacao: Debian Live.
EOF

# ------------------------------------------------
# IDENTIDADE DO SISTEMA
# ------------------------------------------------

mkdir -p config/includes.chroot/etc

echo "gvc-os" > config/includes.chroot/etc/hostname

# ------------------------------------------------
# CONSTRUIR ISO
# ------------------------------------------------

log "Iniciando construcao do GVC OS..."
log "Esta etapa pode demorar bastante."

if ! lb build 2>&1 | tee "$BUILD_LOG"; then
    error "Falha na compilacao. Consulte $BUILD_LOG"
fi

# ------------------------------------------------
# LOCALIZAR ISO
# ------------------------------------------------

GENERATED_ISO=""

for file in "$BUILD_DIR"/*.iso; do
    if [[ -f "$file" ]]; then
        GENERATED_ISO="$file"
        break
    fi
done

if [[ -z "$GENERATED_ISO" ]]; then
    error "O processo terminou, mas nenhuma ISO foi encontrada."
fi

# ------------------------------------------------
# VALIDAR ISO
# ------------------------------------------------

log "Validando imagem ISO..."

if ! xorriso -indev "$GENERATED_ISO" -report_el_torito plain; then
    error "A ISO nao passou pela verificacao do xorriso."
fi

# ------------------------------------------------
# COPIAR RESULTADO
# ------------------------------------------------

log "Copiando ISO para a pasta do projeto..."

cp -- "$GENERATED_ISO" "$ISO_PATH.part"
mv -- "$ISO_PATH.part" "$ISO_PATH"

# ------------------------------------------------
# CHECKSUM
# ------------------------------------------------

sha256sum "$ISO_PATH" > "$ISO_PATH.sha256"

# ------------------------------------------------
# FINALIZACAO
# ------------------------------------------------

echo
echo "=================================================="
echo "             GVC OS - BUILD FINALIZADO"
echo "=================================================="
echo
echo "ISO:"
echo "$ISO_PATH"
echo
echo "CHECKSUM:"
echo "$ISO_PATH.sha256"
echo
echo "TAMANHO:"
ls -lh "$ISO_PATH"
echo
log "Processo concluido!"
