# GVC OS

Distribuição Linux ultraleve, minimalista e de alto contraste, mantida pela **GVC Dev**.

## Visão do projeto

- **Leveza:** apenas o essencial instalado, sem bloatware.
- **Fluidez:** ambiente gráfico Wayland enxuto, com baixo consumo de RAM e boot rápido.
- **Estética:** visual escuro (preto sólido), alto contraste e sem poluição visual. Splash de boot sem barras de carregamento: apenas a logo centralizada.

## Arquitetura

| Camada | Escolha |
|---|---|
| Base | Debian Minimal (amd64), criada com `debootstrap` |
| Kernel / init | `linux-image-amd64`, `systemd` |
| Boot live | `live-boot` + SquashFS (xz) |
| Splash | Plymouth com tema próprio (`config/plymouth/gvc-os`) |
| Compositor | `labwc` (Wayland) |
| Barra / terminal / launcher | `waybar`, `foot`, `wofi` |
| Áudio / rede | PipeWire, NetworkManager |
| Imagem | ISO híbrida BIOS + UEFI (GRUB via `grub-mkrescue`) |

Inclui o utilitário `gvc-fetch`, que mostra a identidade do sistema e informações essenciais (OS, kernel, uptime, shell, compositor, CPU e memória).

## Requisitos para compilar

- Linux nativo (Debian/Ubuntu) **ou** Windows com WSL2 (distribuição Debian/Ubuntu).
- Acesso root (`sudo`), conexão com a internet e cerca de 10 GB livres.
- No WSL2, clone o repositório dentro do sistema de arquivos do Linux (não em `/mnt/c`), para evitar problemas de permissões e desempenho.

Pacotes necessários:

```bash
sudo apt update
sudo apt install debootstrap squashfs-tools xorriso grub-common grub-pc-bin \
  grub-efi-amd64-bin mtools imagemagick qemu-system-x86
```

## Passo a passo de build

```bash
git clone <URL-DO-REPOSITORIO> gvc-os
cd gvc-os
sudo bash build/build.sh
```

A ISO será gerada em `out/gvc-os-amd64.iso`. Para recompilar do zero:

```bash
sudo bash build/build.sh --clean
```

Variáveis opcionais: `DEBIAN_SUITE` (padrão `trixie`), `DEBIAN_MIRROR` e `EXTRA_PACKAGES`.

## Testando em máquina virtual

### QEMU

```bash
bash build/run-vm.sh            # BIOS
UEFI=1 bash build/run-vm.sh     # UEFI (requer o pacote ovmf)
```

O script usa 2 GB de RAM e 2 vCPUs, com aceleração KVM quando disponível.

### VirtualBox

1. Crie uma VM do tipo *Linux / Debian (64-bit)* com 2 GB de RAM e 2 CPUs.
2. Em *Sistema*, habilite EFI se quiser testar UEFI.
3. Em *Vídeo*, use o controlador VMSVGA e habilite a aceleração 3D.
4. Monte `out/gvc-os-amd64.iso` como disco óptico e inicie a VM.

## Sessão live

A imagem inicia em modo live com login automático no usuário `gvc` (senha `gvc`).

### Interface

- **Barra inferior (estilo Windows 11):** Menu Iniciar com a logo do GVC OS e apps fixados centralizados, janelas abertas, bandeja, rede, volume, bateria (quando existir), CPU, RAM, hora e data (sincronizadas automaticamente) e botão de energia. A tecla `Super` abre o Menu Iniciar, que lista todos os aplicativos.
- **Apps fixados:** escolha os seus com `gvc-dock add` / `gvc-dock remove` (ou em GVC Configurações > Dock).
- **GVC COMANDS:** o terminal do GVC OS.
- **GVC Configurações (`gvc-config`):** hardware, sistema, data, hora e fusos horários lidos ao vivo da máquina em uso; atalhos para áudio, rede e energia.
- **Aplicativos incluídos:** gerenciador de arquivos (PCManFM), editor de texto (Mousepad), visualizador de imagens (imv), controle de volume (pavucontrol), captura de tela (grim + slurp), suporte a Flatpak e AppImage.

### Atalhos

| Atalho | Ação |
|---|---|
| `Super` ou `Super + Espaço` | Menu Iniciar |
| `Super + Enter` | GVC COMANDS |
| `Super + E` | Gerenciador de arquivos |
| `Super + I` | GVC Configurações |
| `PrintScreen` / `Shift + PrintScreen` | Captura da tela / de uma área |
| `Super + Q` | Fechar janela |
| `Super + F` | Maximizar |

## Licença e marca

Logo e marca **GVC OS** pertencem à **GVC Dev**.
