#!/usr/bin/env bash
# =============================================================================
# GVC OS - script principal de build
# Gera out/gvc-os-amd64.iso (BIOS + UEFI) a partir de um Debian minimal.
#
# Uso:  sudo ./build/build.sh [--clean]
#   --clean   remove work/ e out/ antes de começar (rebuild do zero)
# Variáveis opcionais:
#   DEBIAN_SUITE   (padrão: trixie)
#   DEBIAN_MIRROR  (padrão: http://deb.debian.org/debian)
#   EXTRA_PACKAGES pacotes extras separados por espaço
# =============================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK_DIR="$ROOT_DIR/work"
CHROOT_DIR="$WORK_DIR/chroot"
STAGING_DIR="$WORK_DIR/staging"
OUT_DIR="$ROOT_DIR/out"
ISO_PATH="$OUT_DIR/gvc-os-amd64.iso"

DEBIAN_SUITE="${DEBIAN_SUITE:-trixie}"
DEBIAN_MIRROR="${DEBIAN_MIRROR:-http://deb.debian.org/debian}"
EXTRA_PACKAGES="${EXTRA_PACKAGES:-}"
GVC_VERSION="0.1.0"
GVC_LIVE_USER="gvc"

log()  { printf '\n\e[1;33m[GVC OS]\e[0m %s\n' "$*"; }
die()  { printf '\n\e[1;31m[ERRO]\e[0m %s\n' "$*" >&2; exit 1; }

# --- Montagens do chroot: sempre desmontadas, mesmo em caso de erro ---------
umount_chroot() {
  local m
  for m in dev/pts dev proc sys; do
    if mountpoint -q "$CHROOT_DIR/$m" 2>/dev/null; then
      umount -lf "$CHROOT_DIR/$m" || true
    fi
  done
}
mount_chroot() {
  mount --bind /dev "$CHROOT_DIR/dev"
  mount -t devpts devpts "$CHROOT_DIR/dev/pts"
  mount -t proc proc "$CHROOT_DIR/proc"
  mount -t sysfs sysfs "$CHROOT_DIR/sys"
}
trap umount_chroot EXIT

# --- Verificações ------------------------------------------------------------
check_env() {
  [ "$(id -u)" -eq 0 ] || die "Execute como root: sudo ./build/build.sh"
  local dep missing=()
  for dep in debootstrap mksquashfs xorriso grub-mkrescue mtools; do
    command -v "$dep" >/dev/null 2>&1 || missing+=("$dep")
  done
  [ -d /usr/lib/grub/i386-pc ]    || missing+=("grub-pc-bin")
  [ -d /usr/lib/grub/x86_64-efi ] || missing+=("grub-efi-amd64-bin")
  if [ "${#missing[@]}" -gt 0 ]; then
    die "Dependências ausentes: ${missing[*]}
Instale com: sudo apt install debootstrap squashfs-tools xorriso grub-common grub-pc-bin grub-efi-amd64-bin mtools imagemagick"
  fi
}

clean_work() {
  umount_chroot
  if grep -q " $WORK_DIR" /proc/mounts; then
    die "Ainda há montagens ativas em $WORK_DIR; abortando limpeza por segurança."
  fi
  log "Limpando work/ e out/"
  rm -rf "$WORK_DIR" "$OUT_DIR"
}

# --- Etapa 0: assets ---------------------------------------------------------
stage_assets() {
  if [ ! -f "$ROOT_DIR/assets/wallpaper/wallpaper.png" ] || [ ! -f "$ROOT_DIR/config/plymouth/gvc-os/logo.png" ]; then
    log "Gerando assets (logo, Plymouth, wallpaper)"
    bash "$ROOT_DIR/build/gen-assets.sh"
  fi
}

# --- Etapa 1: debootstrap ----------------------------------------------------
stage_debootstrap() {
  if [ -f "$CHROOT_DIR/.gvc-debootstrap-done" ]; then
    log "debootstrap já concluído (use --clean para refazer)"
    return
  fi
  log "debootstrap: Debian $DEBIAN_SUITE (amd64, minbase)"
  mkdir -p "$CHROOT_DIR"
  debootstrap --arch=amd64 --variant=minbase "$DEBIAN_SUITE" "$CHROOT_DIR" "$DEBIAN_MIRROR"
  touch "$CHROOT_DIR/.gvc-debootstrap-done"
}

# --- Etapa 2: pacotes e configuração dentro do chroot --------------------------
stage_chroot() {
  log "Configurando o chroot"
  cp /etc/resolv.conf "$CHROOT_DIR/etc/resolv.conf"
  mount_chroot

  cat > "$CHROOT_DIR/tmp/gvc-setup.sh" <<CHROOT_EOF
#!/bin/bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C

echo "deb $DEBIAN_MIRROR $DEBIAN_SUITE main" > /etc/apt/sources.list
apt-get update

apt-get install -y --no-install-recommends \\
  linux-image-amd64 initramfs-tools live-boot systemd-sysv dbus libpam-systemd \\
  network-manager pipewire pipewire-pulse wireplumber \\
  plymouth \\
  labwc waybar foot wofi swaybg \\
  mesa-vulkan-drivers libgl1-mesa-dri \\
  fonts-dejavu-core locales sudo ca-certificates curl nano less procps \\
  iproute2 iputils-ping pciutils usbutils kmod $EXTRA_PACKAGES

# Locale
sed -i 's/^# *\\(pt_BR.UTF-8\\)/\\1/; s/^# *\\(en_US.UTF-8\\)/\\1/' /etc/locale.gen
grep -q '^pt_BR.UTF-8' /etc/locale.gen || echo 'pt_BR.UTF-8 UTF-8' >> /etc/locale.gen
locale-gen
echo 'LANG=pt_BR.UTF-8' > /etc/default/locale

# Usuário live (sem senha de root)
useradd -m -s /bin/bash -G sudo,audio,video,netdev,input $GVC_LIVE_USER || true
echo '$GVC_LIVE_USER:$GVC_LIVE_USER' | chpasswd
passwd -l root

# Login automático no tty1
mkdir -p /etc/systemd/system/getty@tty1.service.d
cat > /etc/systemd/system/getty@tty1.service.d/autologin.conf <<'AUTO'
[Service]
ExecStart=
ExecStart=-/sbin/agetty --autologin $GVC_LIVE_USER --noclear %I \$TERM
AUTO

# Plymouth: tema GVC OS
plymouth-set-default-theme gvc-os

# Initramfs (inclui live-boot + plymouth)
update-initramfs -u -k all

# Limpeza
apt-get clean
rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*
: > /etc/machine-id
CHROOT_EOF
  chmod +x "$CHROOT_DIR/tmp/gvc-setup.sh"

  # Tema Plymouth precisa estar no chroot ANTES de plymouth-set-default-theme
  install -d "$CHROOT_DIR/usr/share/plymouth/themes/gvc-os"
  cp "$ROOT_DIR"/config/plymouth/gvc-os/* "$CHROOT_DIR/usr/share/plymouth/themes/gvc-os/"

  chroot "$CHROOT_DIR" /tmp/gvc-setup.sh
  umount_chroot
}

# --- Etapa 3: identidade do GVC OS --------------------------------------------
stage_identity() {
  log "Aplicando identidade GVC OS"
  echo "gvc-os" > "$CHROOT_DIR/etc/hostname"
  printf '127.0.0.1\tlocalhost\n127.0.1.1\tgvc-os\n' > "$CHROOT_DIR/etc/hosts"

  rm -f "$CHROOT_DIR/etc/os-release"
  cat > "$CHROOT_DIR/etc/os-release" <<OSR
PRETTY_NAME="GVC OS"
NAME="GVC OS"
VERSION_ID="$GVC_VERSION"
VERSION="$GVC_VERSION"
ID=gvc-os
ID_LIKE=debian
ANSI_COLOR="1;38;5;214"
OSR

  printf 'GVC OS \\n \\l\n\n' > "$CHROOT_DIR/etc/issue"
  printf 'GVC OS\n' > "$CHROOT_DIR/etc/issue.net"
  printf '\nGVC OS - leve, rápido, minimalista.\nDigite gvc-fetch para ver informações do sistema.\n\n' > "$CHROOT_DIR/etc/motd"
}

# --- Etapa 4: arquivos de config e ferramentas --------------------------------
stage_files() {
  log "Copiando config/ e tools/"
  local skel="$CHROOT_DIR/etc/skel" home="$CHROOT_DIR/home/$GVC_LIVE_USER"

  install -d "$skel/.config"/{labwc,waybar,foot,wofi}
  cp "$ROOT_DIR"/config/labwc/*  "$skel/.config/labwc/"
  cp "$ROOT_DIR"/config/waybar/* "$skel/.config/waybar/"
  cp "$ROOT_DIR"/config/foot/*   "$skel/.config/foot/"
  cp "$ROOT_DIR"/config/wofi/*   "$skel/.config/wofi/"
  cp "$ROOT_DIR/config/skel/.profile" "$ROOT_DIR/config/skel/.bashrc" "$skel/"

  # O usuário live já foi criado: replica o skel nele
  cp -a "$skel/." "$home/"
  chroot "$CHROOT_DIR" chown -R "$GVC_LIVE_USER:$GVC_LIVE_USER" "/home/$GVC_LIVE_USER"

  install -d "$CHROOT_DIR/usr/share/backgrounds/gvc-os"
  cp "$ROOT_DIR/assets/wallpaper/wallpaper.png" "$CHROOT_DIR/usr/share/backgrounds/gvc-os/wallpaper.png"
  install -d "$CHROOT_DIR/usr/share/gvc-os"
  cp "$ROOT_DIR"/assets/logo/gvc-logo-*.png "$CHROOT_DIR/usr/share/gvc-os/"

  install -m 755 "$ROOT_DIR/tools/gvc-fetch" "$CHROOT_DIR/usr/local/bin/gvc-fetch"
}

# --- Etapa 5: SquashFS e ISO ---------------------------------------------------
stage_iso() {
  log "Preparando staging da ISO"
  umount_chroot
  if grep -q " $CHROOT_DIR" /proc/mounts; then
    die "Montagens ativas em $CHROOT_DIR; abortando antes do SquashFS."
  fi

  rm -rf "$STAGING_DIR"
  mkdir -p "$STAGING_DIR/live" "$STAGING_DIR/boot/grub" "$OUT_DIR"

  local kernel initrd
  kernel="$(ls "$CHROOT_DIR"/boot/vmlinuz-*   | sort -V | tail -n1)"
  initrd="$(ls "$CHROOT_DIR"/boot/initrd.img-* | sort -V | tail -n1)"
  [ -f "$kernel" ] && [ -f "$initrd" ] || die "Kernel/initrd não encontrados no chroot."
  cp "$kernel" "$STAGING_DIR/live/vmlinuz"
  cp "$initrd" "$STAGING_DIR/live/initrd.img"

  log "Gerando SquashFS (xz) - pode demorar"
  mksquashfs "$CHROOT_DIR" "$STAGING_DIR/live/filesystem.squashfs" \
    -comp xz -b 1M -noappend \
    -e .gvc-debootstrap-done

  cat > "$STAGING_DIR/boot/grub/grub.cfg" <<'GRUBCFG'
set default=0
set timeout=3
set color_normal=white/black
set color_highlight=black/yellow

menuentry "GVC OS" {
  linux  /live/vmlinuz boot=live components quiet splash
  initrd /live/initrd.img
}
menuentry "GVC OS (modo seguro - nomodeset)" {
  linux  /live/vmlinuz boot=live components nomodeset
  initrd /live/initrd.img
}
GRUBCFG

  log "Gerando ISO híbrida BIOS + UEFI"
  rm -f "$ISO_PATH"
  grub-mkrescue -o "$ISO_PATH" "$STAGING_DIR" -- -volid GVC_OS
}

main() {
  [ "${1:-}" = "--clean" ] && { check_env; clean_work; }
  check_env
  stage_assets
  stage_debootstrap
  stage_chroot
  stage_identity
  stage_files
  stage_iso
  log "Concluído: $ISO_PATH ($(du -h "$ISO_PATH" | cut -f1))"
  log "Teste com: ./build/run-vm.sh"
}
main "$@"
