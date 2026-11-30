# GVC OS

**Atualização 0.4.0 "Aurora": novo visual inspirado no macOS.**

Distribuição Linux ultraleve, minimalista e de alto contraste, mantida pela **GVC Dev**.

## Visão do projeto

- **Leveza:** apenas o essencial instalado, sem bloatware.
- **Fluidez:** ambiente gráfico Wayland enxuto, com baixo consumo de RAM e boot rápido.
- **Estética:** linguagem própria inspirada no macOS, com superfícies arredondadas, dock flutuante, alto contraste e modos claro/escuro. Splash de boot sem barras de carregamento: apenas a logo centralizada.

## Arquitetura

| Camada | Escolha |
|---|---|
| Base | Debian Minimal (amd64), criada com `debootstrap` |
| Kernel / init | `linux-image-amd64`, `systemd` |
| Boot live | `live-boot` + SquashFS (xz) |
| Splash | Plymouth com tema próprio (`config/plymouth/gvc-os`) |
| Compositor | `labwc` (Wayland) |
| Barras / terminal / launcher | `waybar` (menu superior e dock inferior), `foot`, `wofi` |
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

Variáveis opcionais: `DEBIAN_SUITE` (padrão `trixie`), `DEBIAN_MIRROR`, `EXTRA_PACKAGES`, `GVC_WORK_PREINSTALL` (padrão `1`) e `GVC_FIRMWARE` (padrão `0`; com `1` inclui firmware não livre de Wi-Fi e GPU para hardware real, aumentando a ISO).

O menu do GRUB da ISO tem três entradas: **GVC OS**, **modo seguro** (`nomodeset`) e **carregar tudo na RAM** (`toram`).

## Testando em máquina virtual

### QEMU

```bash
bash build/run-vm.sh            # BIOS
UEFI=1 bash build/run-vm.sh     # UEFI (requer o pacote ovmf)
```

O script usa 2 GB de RAM e 2 vCPUs, com aceleração KVM quando disponível. Em máquina virtual, a sessão detecta a virtualização e usa renderização por software automaticamente; em hardware real usa a GPU.

### VirtualBox

1. Crie uma VM do tipo *Linux / Debian (64-bit)* com 2 GB de RAM e 2 CPUs.
2. Em *Sistema*, habilite EFI se quiser testar UEFI.
3. Em *Vídeo*, use o controlador VMSVGA e habilite a aceleração 3D.
4. Monte `out/gvc-os-amd64.iso` como disco óptico e inicie a VM.

## Sessão live

A imagem inicia em modo live diretamente no usuário da sessão, sem formulário de login. A entrada na área de trabalho não pede senha.

A tela inicial de boas-vindas mostra data e hora e sobe suavemente para a área de trabalho ao clicar, pressionar Enter ou após alguns segundos. Não pede usuário nem senha.

### Interface

- **Barra superior:** mostra GVC OS, rede, volume, data, horário e bateria; em notebooks mostra a carga detectada e em PCs sem bateria mostra 100%.
- **GVC Menu:** launcher pesquisável com ícones e abertura por clique único, com os aplicativos GVC em primeiro lugar. `Super` abre e fecha o menu; `Esc` ou um clique fora também fecham.
- **Dock inferior centralizada:** cápsula flutuante com GVC Menu, Explorer, WORK, DOCS, SHEETS, PDF, NOTES, Songs, Settings e COMANDS; janelas abertas aparecem com um indicador discreto. Inicia com a sessão gráfica e se recupera de falhas da Waybar. Clique direito nos ícones para fixar/desafixar ou ver a localização do atalho no GVC Explorer; não há um aplicativo separado para configurar a dock.
- **Aparência:** o sistema e os aplicativos GTK do GVC WORK oferecem modos claro e escuro; `GVC Settings` inclui o seletor de aparência.
- **Apps fixados:** use o botão direito nos ícones da dock ou nos apps do GVC Menu; também há controles em GVC Settings > Dock e no comando interno `gvc-dock`.
- **GVC COMANDS:** o terminal do GVC OS.
- **GVC Explorer:** gerenciador de arquivos baseado no PCManFM, aberto também com `Super + E`. O menu de contexto dos arquivos oferece ações como copiar, colar, renomear e ver propriedades.
- **Criar arquivo no Explorer:** a pasta Modelos oferece GVC DOCS, SHEETS, SLIDES, PDF e NOTES em formatos padrão, com ícones da suíte e abertura no app correspondente. No GVC WORK também se escolhe o aplicativo e formato ao criar.
- **GVC DOCS:** abre documentos em uma página A4 centralizada; `.docx` é o formato padrão e `.gvcdoc` continua disponível.
- **GVC Settings (`gvc-settings`):** hardware, sistema, data, hora, fusos horários, áudio, rede, energia, dock e aparência.
- **Aplicativos incluídos:** GVC Images (imv), GVC Songs (player local de música), captura de tela (grim + slurp), suporte a Flatpak e AppImage. O GVC NOTES é o editor padrão para arquivos `.txt` e `.md`; Mousepad fica fora do sistema.

### Atalhos

| Atalho | Ação |
|---|---|
| `Super` ou `Super + Espaço` | GVC Menu |
| `Super + Enter` | GVC COMANDS |
| `Super + E` | GVC Explorer |
| `Super + I` | GVC Settings |
| `PrintScreen` / `Shift + PrintScreen` | Captura da tela / de uma área |
| `Super + Q` | Fechar janela |
| `Super + F` | Maximizar |

## GVC WORK (suíte de produtividade e mídia)

Seis aplicativos leves, independentes e nativos (Python + GTK3, sem Qt/Electron), com temas claro e escuro e linguagem visual consistente com o GVC OS. DOCS, SHEETS, SLIDES e PDF seguem os fluxos conhecidos de edição de documentos, planilhas, apresentações e leitura de PDFs:

| Aplicativo | Comando | O que faz | Salva/exporta |
|---|---|---|---|
| GVC DOCS | `gvc-docs` | Editor em página A4 (fontes, alinhamento, cor, MAIÚSCULA/minúscula/Capitalizar, imagens) | `.docx` padrão, `.gvcdoc`, `.html`, `.txt`, **PDF limpo** |
| GVC SHEETS | `gvc-sheets` | Planilha com fórmulas (`SOMA`, `MEDIA`, `MIN`, `MAX`, `+ - * /`), bordas, redimensionamento | `.xlsx`, `.csv`, **PDF limpo** |
| GVC SLIDES | `gvc-slides` | Slides com caixas de texto e imagens, modo apresentação (`←` `→` `Esc`) | `.gvcslides`, `.pptx`, **PDF limpo** |
| GVC PDF | `gvc-pdf` | Leitor de PDF (zoom, rotação, busca); aceita `gvc-pdf arquivo.pdf` | abre `.pdf` |
| GVC NOTES | `gvc-notes` | Bloco de notas puro (`.txt`, `.md`, `.py`, `.sh`, `.json`...) | texto simples |
| GVC Songs | `gvc-songs` | Player leve com fila, reprodução, pausa, busca na faixa e volume | MP3, FLAC, OGG, OPUS e WAV (conforme codecs instalados) |

O **GVC WORK** (`gvc-work`, ícone do pacote) é o instalador/lançador: abre, instala e remove cada app e, ao criar,
pergunta o aplicativo e o formato (documento, planilha, apresentação, PDF ou nota). O GVC Explorer também apresenta
modelos GVC na pasta Modelos do menu Criar Novo. Pela linha de comando:

```bash
gvc-work-setup list
sudo gvc-work-setup install all        # ou: docs | sheets | slides | pdf | notes | songs | work
sudo gvc-work-setup remove sheets
gvc-work-setup verify all
```

Os apps aparecem no GVC Menu, com seus ícones oficiais em `/usr/share/icons/hicolor/*/apps`; o tema GVC também associa
ícones dos formatos aos arquivos no Explorer. `.txt` e `.md` abrem no GVC NOTES, `.pdf` no GVC PDF e áudio no GVC Songs.
Dependências (Debian Trixie): `python3-gi`, `python3-gi-cairo`, `python3-cairo`,
`gir1.2-gtk-3.0`, `gir1.2-poppler-0.18`, `python3-openpyxl`, `fonts-liberation2`, `python3-gst-1.0`, `gir1.2-gstreamer-1.0`,
`gstreamer1.0-plugins-base` e `gstreamer1.0-plugins-good`.

## Ícones do sistema

As imagens de origem de todos os aplicativos GVC ficam reunidas em `assets/icons/apps/`, incluindo GVC Menu, Explorer,
Settings, COMANDS e os ícones do GVC WORK. As imagens usadas pelo instalador da suíte também ficam em
`assets/work/GVC_*.png`; ambas as localizações são mantidas no repositório. Consulte `assets/icons/apps/README.md` para
ver os arquivos recebidos e os nomes dos ícones opcionais que podem ser adicionados depois. Após adicionar imagens,
execute `bash build/gen-assets.sh` antes de gerar a ISO.

### Pacotes e instaladores do GVC WORK

- **De fábrica no GVC OS:** o `build.sh` instala os 6 apps por padrão (`GVC_WORK_PREINSTALL=1`). Com
  `GVC_WORK_PREINSTALL=0 sudo ./build/build.sh` só o GVC WORK (hub) e o instalador ficam na ISO e o payload é guardado em
  `/usr/share/gvc-work/payload`; cada app é instalado depois (`sudo gvc-work-setup install docs`).
- **Pacote Debian:** `./build/make-deb.sh` gera `out/gvc-work_0.2.0_all.deb` (`sudo apt install ./out/gvc-work_0.2.0_all.deb`).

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


## 0.4.0 "Aurora"

Novo visual do GVC OS, com temas claro e escuro. Veja o `CHANGELOG.md` para o resumo da atualização.
