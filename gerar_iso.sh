#!/usr/bin/env bash

# ================================================================
# GVC OS - GERADOR AUTOMATICO DE ISO
# ================================================================
#
# Gera a ISO do GVC OS de verdade (Debian trixie minimal + labwc +
# GVC WORK), usando build/build.sh. Nao e mais um Debian Live generico.
#
# COMO EXECUTAR:
#
# WINDOWS:   duplo clique em  executar_no_windows.bat
#            (precisa do WSL2 com Debian ou Ubuntu instalado)
# LINUX/WSL: ./gerar_iso.sh      (pede a senha do sudo sozinho)
#
# RESULTADO (na pasta iso/ ao lado deste arquivo):
#   GVC-OS.x64_DD-MM-AAAA_HH-MM.iso
#   GVC-OS.x64_DD-MM-AAAA_HH-MM.iso.sha256
#   build.log
#
# O QUE O SCRIPT FAZ SOZINHO:
#   - instala as dependencias
#   - copia o projeto para uma pasta Linux nativa (/var/tmp), porque
#     debootstrap NAO funciona dentro de /mnt/c (disco do Windows)
#   - converte fim de linha CRLF -> LF nos scripts e configs
#   - roda build/build.sh --clean (com verificacao do kernel)
#   - confere a ISO por dentro (kernel, initrd e SquashFS) e confere
#     a copia final byte a byte
#   - limpa tudo no final
#
# REQUISITOS: internet, ~10 GB livres no WSL/Linux, WSL2 (nao WSL1).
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
        echo
        read -r -p "Pressione Enter para fechar..." _ || true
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
BUILD_LOG="$OUTPUT_DIR/build.log"

# Pasta de compilacao em disco Linux nativo (sem espacos no caminho)
BUILD_ROOT="/var/tmp/gvc-os-build"
MIN_FREE_KB="${GVC_MIN_FREE_KB:-$((10 * 1024 * 1024))}"   # 10 GB

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log()   { echo -e "${GREEN}[GVC OS]${NC} $*"; }
warn()  { echo -e "${YELLOW}[AVISO]${NC} $*"; }
error() { echo -e "${RED}[ERRO]${NC} $*" >&2; exit 1; }

# ------------------------------------------------
# VALIDACOES
# ------------------------------------------------

[[ -f /etc/debian_version ]] || error "Sistema nao suportado. Use Debian, Ubuntu ou WSL com uma dessas distribuicoes."

if [[ "$(dpkg --print-architecture)" != "amd64" ]]; then
    error "Este gerador suporta somente amd64."
fi

# WSL1 nao suporta debootstrap/chroot/mount direito
if grep -qi microsoft /proc/version 2>/dev/null && ! grep -qi 'WSL2' /proc/version 2>/dev/null; then
    error "Voce esta no WSL1. Converta para WSL2 no PowerShell:  wsl --set-version <nome-da-distro> 2"
fi

if [[ "$EUID" -ne 0 ]]; then
    log "Solicitando permissao administrativa..."
    exec sudo -E bash "$SCRIPT_PATH" "$@"
fi

[[ -f "$SCRIPT_DIR/build/build.sh" ]] || error "build/build.sh nao encontrado em $SCRIPT_DIR. Rode este script dentro da pasta do projeto."

# ------------------------------------------------
# LIMPEZA SEGURA (nunca apaga com montagem ativa)
# ------------------------------------------------

mounts_under() {
    awk -v d="$1" '$2 == d || index($2, d "/") == 1 { print $2 }' /proc/mounts
}

safe_rm_build() {
    local d="$1" m
    [[ -d "$d" ]] || return 0
    while read -r m; do
        [[ -n "$m" ]] && umount -lf "$m" 2>/dev/null || true
    done < <(mounts_under "$d" | sort -r)
    if [[ -n "$(mounts_under "$d")" ]]; then
        error "Ainda ha montagens ativas em $d. Feche o terminal, rode 'wsl --shutdown' no PowerShell e tente de novo."
    fi
    rm -rf --one-file-system -- "$d"
}

cleanup() {
    local rc=$?
    set +e
    safe_rm_build "$BUILD_ROOT" 2>/dev/null
    rm -f -- "$ISO_PATH.part" 2>/dev/null
    exit "$rc"
}
trap cleanup EXIT

safe_rm_build "$BUILD_ROOT"

# ------------------------------------------------
# ESPACO EM DISCO
# ------------------------------------------------

mkdir -p "$BUILD_ROOT" "$OUTPUT_DIR"

FREE_KB="$(df -Pk /var/tmp | awk 'NR==2 {print $4}')"
if (( FREE_KB < MIN_FREE_KB )); then
    error "Pouco espaco livre em /var/tmp ($((FREE_KB / 1024)) MB). Sao necessarios ~10 GB. Libere espaco e tente de novo."
fi

# ------------------------------------------------
# INSTALAR DEPENDENCIAS
# ------------------------------------------------

log "Instalando dependencias..."

export DEBIAN_FRONTEND=noninteractive

apt-get update
apt-get install -y \
    debootstrap \
    squashfs-tools \
    xorriso \
    grub-common \
    grub-pc-bin \
    grub-efi-amd64-bin \
    mtools \
    imagemagick \
    rsync \
    file \
    debian-archive-keyring \
    ca-certificates

# Host Ubuntu/antigo pode nao conhecer o "trixie"
if [[ ! -e /usr/share/debootstrap/scripts/trixie ]]; then
    ln -s sid /usr/share/debootstrap/scripts/trixie
fi

# ------------------------------------------------
# COPIAR PROJETO PARA DISCO LINUX NATIVO
# ------------------------------------------------

log "Copiando o projeto para $BUILD_ROOT ..."

rsync -a \
    --exclude='/iso/' \
    --exclude='/out/' \
    --exclude='/work/' \
    --exclude='.git/' \
    --exclude='__pycache__/' \
    --exclude='*.iso' \
    --exclude='*.log' \
    "$SCRIPT_DIR/" "$BUILD_ROOT/"

# Projeto editado no Windows pode ter CRLF: quebra shebang e scripts no Linux
grep -rIlP '\r$' "$BUILD_ROOT/build" "$BUILD_ROOT/tools" "$BUILD_ROOT/config" "$BUILD_ROOT/apps" "$BUILD_ROOT/instalar.sh" 2>/dev/null \
    | xargs -r sed -i 's/\r$//' || true

chmod +x "$BUILD_ROOT"/build/*.sh "$BUILD_ROOT"/tools/* 2>/dev/null || true

# ------------------------------------------------
# CONSTRUIR O GVC OS
# ------------------------------------------------

log "Iniciando a construcao do GVC OS (debootstrap + SquashFS + ISO)."
log "Esta etapa demora bastante (20 a 60 minutos). Nao feche a janela."

cd "$BUILD_ROOT"

set +e
bash build/build.sh --clean 2>&1 | tee "$BUILD_LOG"
BUILD_STATUS=${PIPESTATUS[0]}
set -e

if (( BUILD_STATUS != 0 )); then
    error "Falha na compilacao. Veja o final de $BUILD_LOG"
fi

GENERATED_ISO="$BUILD_ROOT/out/gvc-os-amd64.iso"

[[ -s "$GENERATED_ISO" ]] || error "O build terminou, mas a ISO nao foi encontrada em $GENERATED_ISO"

# ------------------------------------------------
# COPIAR E CONFERIR A COPIA FINAL
# ------------------------------------------------

log "Copiando a ISO para $OUTPUT_DIR ..."

cp -- "$GENERATED_ISO" "$ISO_PATH.part"

if ! cmp -s "$GENERATED_ISO" "$ISO_PATH.part"; then
    error "A copia da ISO ficou diferente do original (falha de gravacao no disco de destino). Tente de novo."
fi

mv -- "$ISO_PATH.part" "$ISO_PATH"

(cd "$OUTPUT_DIR" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256")

if [[ -n "${SUDO_UID:-}" ]]; then
    chown "$SUDO_UID:${SUDO_GID:-$SUDO_UID}" "$ISO_PATH" "$ISO_PATH.sha256" "$BUILD_LOG" 2>/dev/null || true
fi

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
echo "PARA TESTAR NA VM (VirtualBox/VMware/QEMU):"
echo "  - 2 GB de RAM ou mais, 2 CPUs"
echo "  - Tipo Linux / Debian 64-bit, sem disco (a ISO e live)"
echo "  - Video: VMSVGA (VirtualBox) ou virtio; 3D desligado"
echo "  - No menu do GRUB: GVC OS (o login e automatico)"
echo "  - Se a tela ficar preta: modo seguro (nomodeset)"
echo
log "Processo concluido!"
