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

## GVC WORK (suíte de produtividade)

Cinco aplicativos leves, independentes e nativos (Python + GTK3, sem Qt/Electron), com tema escuro do GVC OS:

| Aplicativo | Comando | O que faz | Salva/exporta |
|---|---|---|---|
| GVC DOCS | `gvc-docs` | Editor de texto rico (fontes, alinhamento, cor, MAIÚSCULA/minúscula/Capitalizar, imagens) | `.gvcdoc`, `.html`, `.docx`, `.txt`, **PDF limpo** |
| GVC SHEETS | `gvc-sheets` | Planilha com fórmulas (`SOMA`, `MEDIA`, `MIN`, `MAX`, `+ - * /`), bordas, redimensionamento | `.xlsx`, `.csv`, **PDF limpo** |
| GVC SLIDES | `gvc-slides` | Slides com caixas de texto e imagens, modo apresentação (`←` `→` `Esc`) | `.gvcslides`, `.pptx`, **PDF limpo** |
| GVC PDF | `gvc-pdf` | Leitor de PDF (zoom, rotação, busca); aceita `gvc-pdf arquivo.pdf` | abre `.pdf` |
| GVC NOTES | `gvc-notes` | Bloco de notas puro (`.txt`, `.md`, `.py`, `.sh`, `.json`...) | texto simples |

O **GVC WORK** (`gvc-work`, ícone do pacote) é o instalador/lançador: abre, instala e remove cada app e cria arquivos
novos no formato escolhido (documento, planilha, apresentação). Pela linha de comando:

```bash
gvc-work-setup list
sudo gvc-work-setup install all        # ou: docs | sheets | slides | pdf | notes | work
sudo gvc-work-setup remove sheets
gvc-work-setup verify all
```

Os apps aparecem no Menu Iniciar (categoria Office), com ícones em `/usr/share/icons/hicolor/*/apps`; `.txt` abre no
GVC NOTES e `.pdf` no GVC PDF. Dependências (Debian Trixie): `python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`,
`gir1.2-poppler-0.18`, `python3-openpyxl`, `fonts-liberation2`.

### Pacotes e instaladores do GVC WORK

- **De fábrica no GVC OS:** o `build.sh` instala os 5 apps por padrão (`GVC_WORK_PREINSTALL=1`). Com
  `GVC_WORK_PREINSTALL=0 sudo ./build/build.sh` só o GVC WORK (hub) e o instalador ficam na ISO e o payload é guardado em
  `/usr/share/gvc-work/payload`; cada app é instalado depois (`sudo gvc-work-setup install docs`).
- **Pacote Debian:** `./build/make-deb.sh` gera `out/gvc-work_0.1.0_all.deb` (`sudo apt install ./out/gvc-work_0.1.0_all.deb`).

## Direitos autorais

**GVC OS** e **GVC WORK** (GVC DOCS, GVC SHEETS, GVC SLIDES, GVC PDF, GVC NOTES), incluindo código original, nomes,
logotipos e ícones:

Copyright (c) 2026 **Gustavo Vicente Cardoso** (GVC Dev). Todos os direitos reservados.
Instagram: <https://www.instagram.com/gvc.dev/>

Copiar, redistribuir ou publicar estes trabalhos como próprios, ou remover os créditos de autoria, não é autorizado.
Componentes de terceiros (Debian, Linux, GTK, labwc, Waybar, Poppler etc.) mantêm as suas próprias licenças
(veja `NOTICE`). Os créditos também estão dentro do sistema: `gvc-about`, `gvc-fetch`, `gvc-config` (seção Sistema),
`/etc/os-release`, `/etc/issue` e `/etc/motd`. O arquivo `/usr/share/gvc-os/CREDITS` fica no SquashFS somente leitura
(root, 0444) com hash SHA-256 verificado pelo `gvc-about`. Isso dificulta alterações, mas não as impede: o sistema é aberto
e quem tem root numa instalação própria pode modificá-lo (a violação é então sinalizada como "integridade violada").

## Licença e marca

Logo e marca **GVC OS** pertencem à **GVC Dev**.
