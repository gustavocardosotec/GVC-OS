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
#   GVC_WORK_PREINSTALL  1 (padrão) = GVC WORK já instalado de fábrica; 0 = só o instalador (gvc-work-setup + payload
#                        + hub) fica na ISO e cada app é instalado depois pelo usuário
#   GVC_FIRMWARE   0 (padrão) = ISO enxuta; 1 = inclui firmware não livre (Wi-Fi, GPU AMD, Realtek...) para
#                  hardware real. Aumenta a ISO em algumas centenas de MB.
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
GVC_WORK_PREINSTALL="${GVC_WORK_PREINSTALL:-1}"
GVC_FIRMWARE="${GVC_FIRMWARE:-0}"
GVC_VERSION="0.4.0"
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
  if [ ! -f "$ROOT_DIR/assets/wallpaper/wallpaper.png" ] || \
     [ ! -f "$ROOT_DIR/config/plymouth/gvc-os/logo.png" ] || \
     [ ! -f "$ROOT_DIR/assets/work/hicolor/512x512/apps/gvc-work.png" ] || \
     [ ! -f "$ROOT_DIR/assets/icons/hicolor/48x48/apps/gvc-explorer.png" ] || \
     [ ! -f "$ROOT_DIR/assets/icons/GVC/index.theme" ]; then
    log "Gerando assets oficiais (logo, papel de parede e ícones)"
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

echo "deb $DEBIAN_MIRROR $DEBIAN_SUITE main non-free-firmware" > /etc/apt/sources.list
apt-get update

# Base do initramfs primeiro: zstd (initrd comprimido em zstd) e plymouth-label (texto/fonte)
apt-get install -y --no-install-recommends zstd initramfs-tools plymouth plymouth-label
echo 'COMPRESS=zstd' > /etc/initramfs-tools/conf.d/gvc-compress

# GVC WORK (custo aproximado, valores a medir na ISO real): python3-gi + gir1.2-gtk-3.0 + python3-gi-cairo ~15 MB,
# gir1.2-poppler-0.18 ~1 MB (libpoppler ja vem com outras libs), python3-openpyxl ~2 MB, fonts-liberation2 ~3 MB.
apt-get install -y --no-install-recommends \\
  linux-image-amd64 live-boot systemd-sysv dbus libpam-systemd systemd-timesyncd tzdata \\
  network-manager pipewire pipewire-pulse wireplumber pavucontrol \\
  labwc waybar foot wofi swaybg wlr-randr grim slurp wl-clipboard xkb-data dbus-user-session dbus-bin polkitd \\
  pcmanfm gvfs udisks2 libglib2.0-bin imv \\
  adwaita-icon-theme librsvg2-common shared-mime-info desktop-file-utils libgtk-3-bin gsettings-desktop-schemas xdg-utils \\
  flatpak libfuse2t64 \\
  mesa-vulkan-drivers libgl1-mesa-dri \\
  fonts-dejavu-core locales sudo ca-certificates curl nano less procps \\
  python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-poppler-0.18 python3-openpyxl fonts-liberation2 \\
  gir1.2-gstreamer-1.0 python3-gst-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good \\
  iproute2 iputils-ping pciutils usbutils kmod $EXTRA_PACKAGES

# Firmware não livre opcional (hardware real)
if [ "$GVC_FIRMWARE" = "1" ]; then
  apt-get install -y --no-install-recommends firmware-linux firmware-iwlwifi firmware-realtek firmware-atheros firmware-amd-graphics
fi

# Teclado do console (TTY) em português do Brasil
printf 'XKBMODEL="pc105"\\nXKBLAYOUT="br"\\nXKBVARIANT=""\\nXKBOPTIONS=""\\nBACKSPACE="guess"\\n' > /etc/default/keyboard

# Locale
sed -i 's/^# *\\(pt_BR.UTF-8\\)/\\1/; s/^# *\\(en_US.UTF-8\\)/\\1/' /etc/locale.gen
grep -q '^pt_BR.UTF-8' /etc/locale.gen || echo 'pt_BR.UTF-8 UTF-8' >> /etc/locale.gen
locale-gen
echo 'LANG=pt_BR.UTF-8' > /etc/default/locale

# Hora sincronizada automaticamente (NTP) quando houver rede
systemctl enable systemd-timesyncd || true

# Fuso horário padrão (America/Sao_Paulo); pode ser trocado em gvc-config
ln -sf /usr/share/zoneinfo/America/Sao_Paulo /etc/localtime
echo 'America/Sao_Paulo' > /etc/timezone

# Usuário live (sem senha de root). Cria os grupos que faltarem: se um deles não existir o useradd falha e a
# sessão não inicia.
for g in sudo audio video netdev input render plugdev; do
  getent group "\$g" >/dev/null || groupadd -r "\$g"
done
id $GVC_LIVE_USER >/dev/null 2>&1 || useradd -m -s /bin/bash -G sudo,audio,video,netdev,input,render,plugdev $GVC_LIVE_USER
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

  # Créditos de autoria: arquivo root:root 0444 + hash SHA-256 (gvc-about verifica; SquashFS é somente leitura)
  install -d -m 755 "$CHROOT_DIR/usr/share/gvc-os"
  install -m 444 "$ROOT_DIR/config/gvc-os/CREDITS" "$CHROOT_DIR/usr/share/gvc-os/CREDITS"
  local credits_sha
  credits_sha="$(sha256sum "$ROOT_DIR/config/gvc-os/CREDITS" | cut -d' ' -f1)"
  printf '%s  CREDITS\n' "$credits_sha" > "$CHROOT_DIR/usr/share/gvc-os/.credits.sha256"
  chmod 444 "$CHROOT_DIR/usr/share/gvc-os/.credits.sha256"

  rm -f "$CHROOT_DIR/etc/os-release"
  cat > "$CHROOT_DIR/etc/os-release" <<OSR
PRETTY_NAME="GVC OS"
NAME="GVC OS"
VERSION_ID="$GVC_VERSION"
VERSION="$GVC_VERSION"
ID=gvc-os
ID_LIKE=debian
ANSI_COLOR="1;38;5;214"
HOME_URL="https://www.instagram.com/gvc.dev/"
VENDOR_NAME="Gustavo Vicente Cardoso (GVC Dev)"
VENDOR_URL="https://www.instagram.com/gvc.dev/"
GVC_CREDITS_SHA256="$credits_sha"
OSR
  chmod 444 "$CHROOT_DIR/etc/os-release"

  printf 'GVC OS \\n \\l\nPor Gustavo Vicente Cardoso (GVC Dev) - instagram.com/gvc.dev\n\n' > "$CHROOT_DIR/etc/issue"
  printf 'GVC OS - Gustavo Vicente Cardoso (GVC Dev)\n' > "$CHROOT_DIR/etc/issue.net"
  printf '\nGVC OS - leve, rápido, minimalista.\nAutor: Gustavo Vicente Cardoso (GVC Dev) - instagram.com/gvc.dev\nTerminal: GVC COMANDS. Digite gvc-fetch, gvc-config ou gvc-about para ver o sistema.\n\n' > "$CHROOT_DIR/etc/motd"
}

# --- Etapa 4: arquivos de config e ferramentas --------------------------------
stage_files() {
  log "Copiando config/, tools/ e assets/"
  local skel="$CHROOT_DIR/etc/skel" home="$CHROOT_DIR/home/$GVC_LIVE_USER" t

  install -d "$skel/.config"/{labwc,waybar,foot,wofi,gtk-3.0}
  cp "$ROOT_DIR"/config/labwc/*  "$skel/.config/labwc/"
  cp "$ROOT_DIR/config/waybar/style.css" "$skel/.config/waybar/"
  install -d "$CHROOT_DIR/usr/share/gvc-os/waybar"
  cp "$ROOT_DIR/config/waybar/config.template.jsonc" "$CHROOT_DIR/usr/share/gvc-os/waybar/"
  cp "$ROOT_DIR"/config/foot/*   "$skel/.config/foot/"
  cp "$ROOT_DIR"/config/wofi/*   "$skel/.config/wofi/"
  cp -a "$ROOT_DIR/config/skel/." "$skel/"

  # O usuário live já foi criado: replica o skel nele
  cp -a "$skel/." "$home/"
  chroot "$CHROOT_DIR" chown -R "$GVC_LIVE_USER:$GVC_LIVE_USER" "/home/$GVC_LIVE_USER"

  # Wallpaper, logos e ícones oficiais do GVC Menu e dos aplicativos
  install -d "$CHROOT_DIR/usr/share/backgrounds/gvc-os" "$CHROOT_DIR/usr/share/gvc-os/icons/apps" \
    "$CHROOT_DIR/usr/share/gvc-os/themes" "$CHROOT_DIR/usr/share/icons/hicolor" \
    "$CHROOT_DIR/usr/share/icons/GVC"
  cp "$ROOT_DIR/assets/wallpaper/wallpaper.png" "$CHROOT_DIR/usr/share/backgrounds/gvc-os/wallpaper.png"
  cp "$ROOT_DIR"/assets/logo/gvc-logo-*.png "$CHROOT_DIR/usr/share/gvc-os/"
  cp "$ROOT_DIR"/assets/icons/*.png "$CHROOT_DIR/usr/share/gvc-os/icons/"
  cp -a "$ROOT_DIR/assets/icons/apps/." "$CHROOT_DIR/usr/share/gvc-os/icons/apps/"
  cp -a "$ROOT_DIR/assets/icons/menubar-dark" "$ROOT_DIR/assets/icons/menubar-light" "$CHROOT_DIR/usr/share/gvc-os/icons/"
  cp -a "$ROOT_DIR/assets/icons/hicolor/." "$CHROOT_DIR/usr/share/icons/hicolor/"
  cp -a "$ROOT_DIR/assets/icons/GVC/." "$CHROOT_DIR/usr/share/icons/GVC/"
  cp -a "$ROOT_DIR"/config/themes/. "$CHROOT_DIR/usr/share/gvc-os/themes/"

  # Fonte Inter hospedada localmente (OFL 1.1): o sistema não depende de internet nem de fontes externas
  install -d "$CHROOT_DIR/usr/share/fonts/opentype/gvc-os"
  cp "$ROOT_DIR"/assets/fonts/inter/*.otf "$ROOT_DIR/assets/fonts/inter/LICENSE-Inter.txt" \
    "$CHROOT_DIR/usr/share/fonts/opentype/gvc-os/"
  chroot "$CHROOT_DIR" fc-cache -f >/dev/null 2>&1 || true

  # Entradas .desktop (aparecem no wofi --show drun)
  install -d "$CHROOT_DIR/usr/share/applications"
  cp "$ROOT_DIR"/config/applications/*.desktop "$CHROOT_DIR/usr/share/applications/"

  # Ícones GVC são opcionais para os utilitários Debian; enquanto faltarem, vale o fallback Adwaita.
  apply_optional_icon() {
    local source="$1" pattern="$2" icon_name="$3" display_name="${4:-}" desktop
    [ -f "$ROOT_DIR/assets/icons/apps/$source.png" ] || return 0
    for desktop in "$CHROOT_DIR/usr/share/applications"/$pattern; do
      [ -f "$desktop" ] || continue
      sed -i "s|^Icon=.*|Icon=$icon_name|" "$desktop"
      if [ -n "$display_name" ]; then
        sed -i -e '/^Name\[[^]]*\]=/d' -e "s|^Name=.*|Name=$display_name|" "$desktop"
      fi
    done
  }
  apply_optional_icon GVC_Images "imv*.desktop" imv "GVC Images"
  apply_optional_icon GVC_Power "gvc-power.desktop" gvc-power

  # Entradas genéricas dos programas-base não aparecem no GVC Menu (o sistema usa as próprias: GVC COMANDS, GVC Explorer)
  local hide
  for hide in foot foot-server footclient pcmanfm-desktop-pref libfm-pref-apps mousepad mousepad-settings \
      org.xfce.mousepad-settings pavucontrol; do
    if [ -f "$CHROOT_DIR/usr/share/applications/$hide.desktop" ]; then
      # NoDisplay precisa ficar dentro de [Desktop Entry] (e não depois dos grupos [Desktop Action ...])
      grep -q '^NoDisplay=' "$CHROOT_DIR/usr/share/applications/$hide.desktop" || \
        sed -i '0,/^\[Desktop Entry\]/s//[Desktop Entry]\nNoDisplay=true/' "$CHROOT_DIR/usr/share/applications/$hide.desktop"
    fi
  done

  # Ferramentas próprias em /usr/local/bin
  for t in "$ROOT_DIR"/tools/*; do
    install -m 755 "$t" "$CHROOT_DIR/usr/local/bin/$(basename "$t")"
  done

  # Permissões da sessão live (hora e energia sem senha)
  install -d -m 755 "$CHROOT_DIR/etc/sudoers.d"
  install -m 440 "$ROOT_DIR/config/sudoers.d/gvc-live" "$CHROOT_DIR/etc/sudoers.d/gvc-live"
  chroot "$CHROOT_DIR" visudo -cf /etc/sudoers.d/gvc-live
}

# --- Etapa 4b: GVC WORK (suíte de produtividade) ---------------------------------
stage_work() {
  log "Instalando GVC WORK (payload + apps + ícones + MIME)"
  # a identidade de usuário/arquivos já está no chroot; o instalador usa DESTDIR (sem apt: pacotes vieram em stage_chroot)
  if [ "$GVC_WORK_PREINSTALL" = "1" ]; then
    DESTDIR="$CHROOT_DIR" bash "$ROOT_DIR/tools/gvc-work-setup" install all --no-deps
  else
    log "GVC_WORK_PREINSTALL=0: só o hub e o instalador (payload guardado em /usr/share/gvc-work/payload)"
    DESTDIR="$CHROOT_DIR" bash "$ROOT_DIR/tools/gvc-work-setup" install work --no-deps
  fi
  # defaults de arquivos do usuário live vêm de config/skel/.config/mimeapps.list; o do sistema é /etc/xdg
  mkdir -p "$CHROOT_DIR/usr/share/mime/packages"
  chroot "$CHROOT_DIR" update-mime-database /usr/share/mime || true
  chroot "$CHROOT_DIR" gtk-update-icon-cache -q -f /usr/share/icons/hicolor || true
  chroot "$CHROOT_DIR" gtk-update-icon-cache -q -f /usr/share/icons/GVC || true
  # o usuário live pode instalar/remover apps do GVC WORK sem senha
  chroot "$CHROOT_DIR" visudo -cf /etc/sudoers.d/gvc-live
}

# --- Verificações de integridade (evitam ISO que abre o menu mas não carrega o kernel) ------
# "error: invalid magic number" no GRUB = vmlinuz inválido, truncado ou corrompido.
verify_kernel() {
  local k="$1" size magic
  [ -f "$k" ] || die "Kernel não encontrado: $k"
  size="$(stat -c %s "$k")"
  [ "$size" -gt 3000000 ] || die "Kernel suspeito ($size bytes): $k"
  magic="$(dd if="$k" bs=1 skip=514 count=4 2>/dev/null || true)"
  [ "$magic" = "HdrS" ] || die "Kernel sem assinatura de boot Linux (HdrS): $k"
}

verify_iso() {
  local tmp f
  log "Verificando a ISO (kernel, initrd e SquashFS lidos de dentro dela)"
  [ -s "$ISO_PATH" ] || die "ISO não foi gerada: $ISO_PATH"
  xorriso -indev "$ISO_PATH" -report_el_torito plain >/dev/null 2>&1 || die "A ISO não passou na verificação do xorriso."
  tmp="$(mktemp -d /var/tmp/gvc-verify.XXXXXX)"
  xorriso -osirrox on -indev "$ISO_PATH" \
    -extract /live/vmlinuz "$tmp/vmlinuz" \
    -extract /live/initrd.img "$tmp/initrd.img" >/dev/null 2>&1 \
    || { rm -rf "$tmp"; die "Não foi possível ler /live/vmlinuz e /live/initrd.img dentro da ISO."; }
  for f in vmlinuz initrd.img; do
    cmp -s "$tmp/$f" "$STAGING_DIR/live/$f" || { rm -rf "$tmp"; die "$f dentro da ISO difere do original (ISO corrompida)."; }
  done
  verify_kernel "$tmp/vmlinuz"
  # Confere o SquashFS inteiro lido de dentro da ISO contra o original
  xorriso -osirrox on -indev "$ISO_PATH" -extract /live/filesystem.squashfs "$tmp/filesystem.squashfs" >/dev/null 2>&1 \
    || { rm -rf "$tmp"; die "filesystem.squashfs ausente ou ilegível na ISO."; }
  cmp -s "$tmp/filesystem.squashfs" "$STAGING_DIR/live/filesystem.squashfs" \
    || { rm -rf "$tmp"; die "filesystem.squashfs dentro da ISO difere do original."; }
  rm -rf "$tmp"
  log "ISO verificada: kernel, initrd e SquashFS íntegros"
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
  verify_kernel "$kernel"
  [ "$(stat -c %s "$initrd")" -gt 1000000 ] || die "initrd suspeito: $initrd"
  cp "$kernel" "$STAGING_DIR/live/vmlinuz"
  cp "$initrd" "$STAGING_DIR/live/initrd.img"
  verify_kernel "$STAGING_DIR/live/vmlinuz"

  log "Gerando SquashFS (xz) - pode demorar"
  mksquashfs "$CHROOT_DIR" "$STAGING_DIR/live/filesystem.squashfs" \
    -comp xz -b 1M -noappend \
    -e .gvc-debootstrap-done

  cat > "$STAGING_DIR/boot/grub/grub.cfg" <<'GRUBCFG'
set default=0
set timeout=3
set color_normal=white/black
set color_highlight=black/yellow

set gfxpayload=keep

menuentry "GVC OS" {
  linux  /live/vmlinuz boot=live components quiet splash
  initrd /live/initrd.img
}
menuentry "GVC OS (modo seguro - nomodeset)" {
  linux  /live/vmlinuz boot=live components nomodeset
  initrd /live/initrd.img
}
menuentry "GVC OS (carregar tudo na RAM)" {
  linux  /live/vmlinuz boot=live components toram quiet splash
  initrd /live/initrd.img
}
GRUBCFG

  log "Gerando ISO híbrida BIOS + UEFI"
  rm -f "$ISO_PATH"
  grub-mkrescue -o "$ISO_PATH" "$STAGING_DIR" -- -volid GVC_OS
  verify_iso
}

main() {
  check_env
  if [ "${1:-}" = "--clean" ]; then clean_work; fi
  stage_assets
  stage_debootstrap
  stage_chroot
  stage_identity
  stage_files
  stage_work
  stage_iso
  log "Concluído: $ISO_PATH ($(du -h "$ISO_PATH" | cut -f1))"
  log "Teste com: ./build/run-vm.sh"
}
if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi
