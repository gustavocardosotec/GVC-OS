# CLAUDE.md - visão do produto e diretrizes de engenharia do GVC OS

Guia permanente para toda sessão de desenvolvimento neste repositório. Leia antes de alterar qualquer arquivo.
O guia público de pastas, fluxo de boot, aplicativos e sincronização rápida é [`docs/ESTRUTURA.md`](docs/ESTRUTURA.md).

## 1. Identidade e fase atual

O **GVC OS** é uma distribuição Linux baseada em **Debian Trixie (64-bit)** com compositor Wayland leve (**labwc**). Está em **fase de testes ativos**, mas a arquitetura deve ser limpa e escalável: se evoluir para uso real, deve poder ser distribuída sem reescrever a base. Marca/organização: **GVC Dev**.

## 2. Público-alvo e casos de uso

- **Desenvolvedores e entusiastas:** o sistema deve estar pronto para ferramentas modernas (VS Code, Git, Python, Node.js, Docker) e IAs locais/offline (Ollama, Qwen, llama.cpp etc.).
- **Uso casual e cotidiano:** intuitivo, rápido e direto para navegação, arquivos, mídia e tarefas diárias.

## 3. Compatibilidade de hardware

- **Hardware antigo ou modesto:** meta de ~300 MB de RAM em idle, renderização leve e nenhum processo pesado desnecessário em segundo plano. Deve reviver notebooks antigos (ex.: linha Dell Vostro legada) e rodar liso em VMs. A meta de 300 MB ainda precisa ser medida; registrar o valor real ao medir.
- **Hardware atual:** kernel do Debian Trixie (6.12+), gráficos modernos (Vulkan/OpenGL), GPUs dedicadas e integradas, aceleradores de IA e periféricos recentes sem gargalos artificiais.
- Renderizador: o `~/.profile` detecta VM com `systemd-detect-virt` e só então exporta `WLR_RENDERER=pixman` e `WLR_NO_HARDWARE_CURSORS=1` (evita tela preta em VMs sem 3D). Em hardware real o labwc usa a GPU normalmente. Não voltar a fixar `pixman` em `config/labwc/environment`.

## 4. Experiência e regras visuais do produto

Toda mudança visual deve usar a imagem macOS fornecida pelo usuário como referência de qualidade, hierarquia,
legibilidade e consistência. Criar uma identidade GVC própria; não copiar marcas ou telas da Apple literalmente.

- **Dock inferior centralizada:** Waybar em `position: bottom` (`exclusive: true`, janelas maximizadas não ficam por baixo dela), com cápsula flutuante arredondada, GVC Menu, ícones fixados e janelas abertas. O aplicativo ativo tem indicador discreto. `config/labwc/autostart` inicia a Waybar automaticamente em toda
  sessão gráfica. `gvc-dock start` deve tolerar atraso do Wayland, usar trava de instância única e reiniciar a Waybar após falhas transitórias. Clique
  direito nos ícones oferece abrir, ver no GVC Explorer a pasta do atalho, e fixar/desafixar. Não criar um aplicativo
  separado só para personalizar a dock.
- **Barra superior:** mostrar GVC OS sem caixa quadrada, Wi-Fi/rede, volume, data e horário em pt-BR. A porcentagem da bateria aparece quando o equipamento fornece uma bateria; em desktops sem bateria o módulo fica oculto. Caps Lock e Scroll Lock só aparecem quando ativos.
- **GVC Menu:** nome oficial do menu/launcher (nunca “Menu Iniciar”). Tem busca prática, ícones de origem oficial,
  suporte claro/escuro e abre apps em um único clique. Use uma trava `flock` em `~/.cache/gvc-menu.lock` e pedido de toggle via `SIGUSR1`; não use `pgrep -x gvc-menu`, pois o processo Python pode ser chamado `python3`. Tecla `Super` ou `Super+Espaço` abre o menu e pressionar de novo (ou `Esc`, ou clicar fora) fecha; apps do GVC aparecem primeiro. A janela deve ser centralizada, focada na busca e sem decoração GTK nem do labwc. Os tiles precisam de `background-image: none` no CSS, senão o GTK desenha o gradiente claro padrão e o texto branco fica ilegível. O ícone de sistema
  deve ser orgânico e integrado: sem caixa quadrada dura, moldura fechada ou borda geométrica seca.
- **GVC Settings:** nome visível do aplicativo de configurações; `gvc-settings` é o comando e encaminha para
  `gvc-config` por compatibilidade. O painel oferece aparência clara/escura, sistema, hardware, horário, áudio, rede,
  energia e dock. Não reintroduzir a ação quebrada “Preferências da Área de Trabalho”.
- **GVC Songs:** player local leve em `apps/gvc-work/gvc_songs.py`, com fila, reprodução, pausa, faixa anterior/próxima, busca na faixa e controle de volume. Usa GTK3 e GStreamer; ícone de origem `assets/icons/apps/GVC_Songs.png`, cópia canônica `assets/work/GVC_Songs.png` e entrada `.desktop` própria. `pavucontrol` é somente o mixer do sistema, oculto no menu e acessível pelo módulo de volume e GVC Settings.
- **GVC Explorer:** gerenciador de arquivos com marca própria, apoiado por PCManFM. Usar em atalhos, MIME de diretórios,
  launcher, dock e documentação como `GVC Explorer`. Manter o menu de contexto de arquivos com copiar, colar, renomear
  e propriedades, no tema visual do sistema. O launcher chama `pcmanfm --profile=gvc-explorer`, cujo perfil inicial fica em `config/skel/.config/pcmanfm/gvc-explorer/pcmanfm.conf`.
- **GVC NOTES exclusivo:** não instalar Mousepad. Se uma dependência adicionar entradas `mousepad`, `mousepad-settings` ou `pavucontrol`, marcar os atalhos do sistema com `NoDisplay=true`. `.txt` e `.md` devem abrir no GVC NOTES.
- **Scroll Lock:** não atribuir `Scroll_Lock` a keybind do labwc. Manter o layout XKB `br` e `scrolllock=true` no módulo `keyboard-state` da barra para repassar a tecla e indicar o estado ativo.
- **Linguagem visual macOS-inspired em toda a suíte:** superfícies escuras de alto contraste como padrão e modo claro
  equivalente; cantos arredondados, espaçamento fluido, hierarquia tipográfica simples, feedback suave em hover/foco e
  uso contido de cor. Aplicar a janelas, botões, barras, menus, configurações, tela inicial e GVC WORK. Evitar caixas
  rígidas, bordas duras, decoração amarela seca e poluição visual. Preferir componentes GTK acessíveis e foco visível.
- **GVC WORK:** DOCS, SHEETS, SLIDES, PDF, NOTES e WORK pertencem ao sistema e devem ter ícones oficiais próprios. A
  experiência toma como referência os fluxos familiares de Word, Excel, PowerPoint e leitores PDF, preservando a marca
  GVC, os controles simples e os modos claro/escuro.
- **Apps fixados são do usuário:** a lista fica em `~/.config/gvc-os/pinned.list` e é gerenciada por `gvc-dock`
  (`add`, `remove`, `apply`). A configuração Waybar é gerada de `config/waybar/config.template.jsonc`; nunca editar o
  resultado em `~/.config/waybar/config.jsonc`.
- **GVC COMANDS** é o nome do terminal. Todo atalho, `.desktop` e script deve chamar `gvc-comands`, nunca `foot`
  diretamente. Título e app-id: `GVC COMANDS` / `gvc-comands`.
- Atalhos: `Super` ou `Super+Espaço` GVC Menu, `Super+Enter` GVC COMANDS, `Super+E` GVC Explorer,
  `Super+I` GVC Settings, `PrintScreen` captura (com `Shift`, área).
- **Sincronização rápida:** em uma VM/ambiente Linux que tenha acesso ao checkout, `sudo bash build/sync-dev.sh --session` aplica scripts, CSS, Waybar, labwc e apps GVC WORK sem gerar ISO. As alterações pessoais de labwc/Waybar substituídas ficam em `~/.cache/gvc-dev-sync-backups/`; `--session` fecha as janelas ao reiniciar labwc. Para dependências GStreamer ausentes, instalá-las uma vez antes.
- Instalação de apps: suporte a `.deb`, **AppImage** (`libfuse2t64`) e **Flatpak**.

## 5. Arquitetura técnica atual

Base: `debootstrap` (minbase, Debian Trixie) -> chroot -> SquashFS (xz) -> ISO híbrida BIOS+UEFI (`grub-mkrescue`). Sessão live: usuário `gvc`, login automático no tty1, `labwc` iniciado por `~/.profile` (sem `exec`: se o compositor falhar, o terminal continua e o log fica em `~/.cache/labwc.log`). O `build.sh` cria os grupos `sudo audio video netdev input render plugdev` antes do `useradd`, porque um grupo ausente faz o `useradd` falhar e a sessão live não sobe. `GVC_FIRMWARE=1` inclui firmware não livre (componente `non-free-firmware`) para hardware real; o padrão é 0 para manter a ISO enxuta. O GRUB oferece normal, modo seguro (`nomodeset`) e carregar tudo na RAM (`toram`).

Pilha: `systemd`, `live-boot`, `dbus-user-session`, `polkitd`, `xkb-data` (sem ele o labwc não tem mapa de teclado), `libgtk-3-bin`, `gsettings-desktop-schemas`, `plymouth` (+ `plymouth-label`), initramfs em `zstd`, PipeWire/WirePlumber, NetworkManager, `labwc`, `waybar`, `wofi`, `foot`, `swaybg`, `pcmanfm`, `imv`, `pavucontrol` (mixer, não player), `python3-gst-1.0`, `gir1.2-gstreamer-1.0`, `gstreamer1.0-plugins-base`, `gstreamer1.0-plugins-good`, `grim`/`slurp`/`wl-clipboard`, `wlr-randr`, `flatpak`. Mousepad fica fora da imagem.

### Estrutura de pastas

| Caminho | Papel |
|---|---|
| `build/build.sh` | Build completo: debootstrap, chroot, pacotes, identidade, SquashFS, ISO |
| `build/run-vm.sh` | Teste da ISO no QEMU (KVM quando disponível) |
| `build/sync-dev.sh` | Sincronização rápida para VM/sistema em execução, sem rebuild da ISO |
| `build/gen-assets.sh` | Gera variações da logo, wallpaper, ícones de sistema e GVC WORK (ImageMagick) |
| `docs/ESTRUTURA.md` | Guia público de arquitetura, boot, aplicativos e desenvolvimento |
| `assets/logo/` | Logo original (`GVC_Logo.jpeg`) e variações |
| `assets/icons/` | Ícones brancos da dock (apps, terminal, arquivos, configurações, energia) |
| `assets/icons/apps/` | Biblioteca versionada das imagens de origem de todos os apps GVC, com instruções e nomes reservados para imagens pendentes |
| `assets/wallpaper/` | Papel de parede padrão |
| `config/labwc/` | `rc.xml` (atalhos), `autostart`, `environment`, `themerc-override` (o labwc só lê este nome; `gvc-theme` o troca entre claro/escuro a partir de `config/themes/labwc-*.themerc`) |
| `config/waybar/` | `config.template.jsonc` (barra superior e dock inferior, gerados por `gvc-dock`) e `style.css` |
| `config/wofi/`, `config/foot/` | Tema do lançador e do GVC COMANDS |
| `config/plymouth/gvc-os/` | Tema de splash (logo centralizada em preto, sem barra) |
| `config/applications/` | `.desktop` próprios (GVC Menu, GVC Explorer, GVC Settings, GVC COMANDS, GVC WORK e utilitários) |
| `config/skel/` | Dotfiles do usuário (`.profile`, `.bashrc`, GTK, perfil PCManFM GVC Explorer, MIME e `pinned.list` padrão) |
| `config/sudoers.d/` | Permissões da sessão live (hora e energia sem senha) |
| `tools/` | Utilitários instalados em `/usr/local/bin`: `gvc-comands`, `gvc-menu`, `gvc-dock`, `gvc-dev-sync`, `gvc-config`, `gvc-power`, `gvc-screenshot`, `gvc-fetch`, `gvc-about`, `gvc-work`, `gvc-docs`, `gvc-sheets`, `gvc-slides`, `gvc-pdf`, `gvc-notes`, `gvc-songs`, `gvc-work-setup` |
| `apps/gvc-work/` | GVC WORK e Songs: `gvc_common.py`, `gvc_ooxml.py`, `gvc_docs.py`, `gvc_sheets.py`, `gvc_slides.py`, `gvc_pdf.py`, `gvc_notes.py`, `gvc_songs.py`, `gvc_hub.py` |
| `assets/work/` | Ícones da suíte (`GVC_*.png` transparentes e `hicolor/<tam>/apps/gvc-<app>.png`) |
| `config/gvc-os/CREDITS` | Créditos de autoria (instalado em `/usr/share/gvc-os/CREDITS`, root 0444, hash SHA-256) |
| `config/mime/` | Tipos MIME `.gvcdoc` e `.gvcslides` |
| `work/`, `out/` | Gerados no build; nunca versionados |

## 6. Regras de engenharia

1. **Nada hardcoded.** CPU, RAM, GPU, discos, rede, monitores/resolução, data, hora, fuso e dados do sistema são sempre lidos em tempo real (`/proc`, `/sys`, `lscpu`, `lspci`, `lsblk`, `ip`, `timedatectl`, `wlr-randr`, `/etc/os-release`), para funcionar em qualquer PC ou VM.
2. **Equilíbrio tamanho vs. suporte.** Manter a ISO base enxuta e rápida (`--no-install-recommends`), mas garantir bibliotecas essenciais, drivers/firmware, áudio (PipeWire/WirePlumber), rede, fontes, ícones, GTK/Qt e ferramentas de base, para instalar VS Code, navegadores, IAs e apps sem quebrar dependências. Ao adicionar pacote, justificar o custo em MB.
3. **Identidade visual consistente.** Seguir as regras da seção 4 e a imagem macOS fornecida pelo usuário: inspiração visual, superfícies arredondadas, dock centralizada, bom contraste e modos claro/escuro. Ícone do GVC Menu sem caixa geométrica dura. Não introduzir uma paleta de acentos aleatória nem excesso de emojis.
4. **Marca do terminal.** Sempre "GVC COMANDS" (maiúsculas) em interface, documentação e `.desktop`.
5. **Código completo e seguro.** Sempre entregar arquivos completos e funcionais, nunca trechos parciais para colar. Scripts Bash com `set -euo pipefail`, variáveis entre aspas.
6. **Chroot limpo.** Montar `/dev`, `/dev/pts`, `/proc` e `/sys` e desmontar com `trap` em `EXIT`; conferir que não restam montagens antes de apagar `work/`.
7. **Validar sempre.** `bash -n` e, se possível, `shellcheck` em todo script alterado. Fins de linha LF (ver `.gitattributes`).
8. **Honestidade de teste.** O que não foi testado em ISO/VM real deve ser dito como não testado.

## 7. Política de Git e privacidade

- Nunca commitar `.iso`, `.img`, `.squashfs` nem `work/` e `out/`.
- Nunca expor dados pessoais em arquivos públicos: sem caminhos locais de máquina, nomes reais, localização ou credenciais.
- O `README.md` é estritamente público: usar apenas o nome `GVC OS` e a marca `GVC Dev`.
- Segredos ficam em `.env`, que é ignorado pelo Git.

## 8. GVC WORK (suíte de produtividade e mídia)

Seis apps GTK3 + Python (`gvc-docs`, `gvc-sheets`, `gvc-slides`, `gvc-pdf`, `gvc-notes`, `gvc-songs`) mais o instalador/lançador `gvc-work`. Todos são aplicativos do sistema. Código em `apps/gvc-work/`, launchers em `tools/` (executam `/usr/lib/gvc-work/gvc_<app>.py`, com fallback para o repositório). Instalação em `/usr/lib/gvc-work` por `tools/gvc-work-setup` (`install|remove|list|verify [app|all] [--no-deps]`, aceita `DESTDIR`), chamado pelo `build.sh` em `stage_work`. O payload fica em `/usr/share/gvc-work/payload`. `.desktop` em `config/applications/`, associações em `config/skel/.config/mimeapps.list` e `/etc/xdg/mimeapps.list`. Ícones de origem: `assets/icons/apps/GVC_{Docs,Sheets,Slides,PDF,Notes,Work,Songs}.png`; cópias canônicas usadas pelo instalador: `assets/work/GVC_*.png`. Mantenha ambos no Git. Pacotes: `python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-poppler-0.18 python3-openpyxl fonts-liberation2 gir1.2-gstreamer-1.0 python3-gst-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good` (custo a medir na ISO real). Exportação para PDF sempre com fundo branco e layout limpo. Todos os apps oferecem modo claro/escuro via `gvc_common.py`.

Pré-instalação: `GVC_WORK_PREINSTALL` (padrão 1) no `build.sh`; com 0 só hub + payload. Pacote `.deb`: `build/make-deb.sh`.

Comandos: `gvc-docs [arquivo]`, `gvc-sheets [arquivo]`, `gvc-slides [arquivo]`, `gvc-pdf arquivo.pdf`, `gvc-notes [arquivo]`, `gvc-songs [arquivo|pasta]`, `gvc-work`, `sudo gvc-work-setup install all`.

## 8b. Estado de verificação desta entrega

Esta entrega atualiza a partir de um ZIP parcial. Não foi gerada uma ISO nem iniciado o sistema em VM ou hardware real durante esta edição. Não marcar o novo player, sincronizador, dock ou menu como testados até validar no Debian Trixie com Waybar, labwc e GStreamer instalados.

## 9. Créditos de autoria (exceção autorizada à regra de privacidade)

Por decisão do autor, o nome **Gustavo Vicente Cardoso (GVC Dev)** e o Instagram `https://www.instagram.com/gvc.dev/` DEVEM aparecer em README, NOTICE, `/etc/os-release` (`VENDOR_NAME`, `VENDOR_URL`, `HOME_URL`), `/etc/issue`, `/etc/motd`, `gvc-fetch`, `gvc-config` (Sistema), `gvc-about` e nos diálogos "Sobre" do GVC WORK. Não remover. `gvc-about` compara o SHA-256 de `/usr/share/gvc-os/CREDITS` com `/usr/share/gvc-os/.credits.sha256` e `GVC_CREDITS_SHA256` no os-release; divergência = "INTEGRIDADE VIOLADA". Proteção é só dissuasória (SquashFS somente leitura + verificação); root em instalação própria pode alterar.

# GVC WORK para Linux (Debian Trixie / GVC OS)

Suíte: GVC DOCS, GVC SHEETS, GVC SLIDES, GVC PDF, GVC NOTES, GVC Songs e o GVC WORK (lançador/criador de arquivos).

Instalar (escolha uma):
- `./instalar.sh` (instala dependências via apt e os 6 apps), ou
- `sudo apt install ./gvc-work_0.1.0_all.deb`

Gerenciar: `gvc-work-setup list | install [app|all] | remove [app|all] | verify` (alvos incluem `songs`)

Formatos comuns de GVC Songs: MP3, FLAC, OGG, OPUS e WAV; a reprodução depende dos plugins GStreamer instalados.

Copyright (c) 2026 Gustavo Vicente Cardoso (GVC Dev) - https://www.instagram.com/gvc.dev/
