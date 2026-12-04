#!/usr/bin/env bash
# GVC OS - testa a ISO no QEMU (2 GB RAM, 2 vCPUs).
# Uso: ./build/run-vm.sh            (BIOS)
#      UEFI=1 ./build/run-vm.sh     (UEFI, requer pacote ovmf)
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Sempre acompanha a versão central declarada em apps/version.json.
GVC_VERSION="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["version"])' "$ROOT_DIR/apps/version.json")"
ISO="$ROOT_DIR/out/gvc-os-v${GVC_VERSION}-amd64.iso"

command -v qemu-system-x86_64 >/dev/null 2>&1 || { echo "ERRO: instale o QEMU (sudo apt install qemu-system-x86)." >&2; exit 1; }
[ -f "$ISO" ] || { echo "ERRO: ISO não encontrada: $ISO (rode: sudo ./build/build.sh)" >&2; exit 1; }

# shellcheck disable=SC2054  # a vírgula faz parte da sintaxe do QEMU
args=(-m 2G -smp 2 -cdrom "$ISO" -boot d -vga virtio -device virtio-net-pci,netdev=n0 -netdev user,id=n0)

if [ -w /dev/kvm ]; then
  echo "[run-vm] KVM disponível: aceleração ativada"
  args+=(-enable-kvm -cpu host)
else
  echo "[run-vm] KVM indisponível: usando emulação (mais lento)"
  args+=(-cpu max)
fi

if [ "${UEFI:-0}" = "1" ]; then
  fw=""
  for c in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd /usr/share/qemu/OVMF.fd; do
    [ -f "$c" ] && { fw="$c"; break; }
  done
  [ -n "$fw" ] || { echo "ERRO: firmware OVMF não encontrado (sudo apt install ovmf)." >&2; exit 1; }
  args+=(-bios "$fw")
fi

exec qemu-system-x86_64 "${args[@]}"
