# Estrutura do GVC OS

Este guia apresenta o repositório para pessoas e ferramentas que vão ler ou contribuir com o GVC OS.

## Visão geral

O GVC OS é montado por camadas. `build/build.sh` cria um Debian live, instala os arquivos de `config/`, `tools/` e `assets/`, incorpora os aplicativos do GVC WORK e gera a ISO. O sistema inicia a sessão Wayland com `labwc`; os scripts em `tools/` são as interfaces de lançamento e integração dos aplicativos.

| Pasta/arquivo | Responsabilidade | Fonte principal de configuração |
|---|---|---|
| `build/build.sh` | Monta o sistema live e gera a ISO | Pacotes, chroot, instalação e imagem final |
| `gerar_iso.sh` / `executar_no_windows.bat` | Gera a ISO com um clique (Linux, WSL ou Windows) | Copia o projeto para disco Linux, chama `build/build.sh`, confere e entrega em `iso/` |
| `build/gen-assets.sh` | Cria variações dos ícones, papéis de parede e imagens de instalação | PNGs de origem em `assets/` |
| `build/run-vm.sh` | Inicia a ISO no QEMU | Opções de memória, CPU e firmware da VM |
| `build/sync-dev.sh` | Sincroniza o checkout em um GVC OS de desenvolvimento | Chama `tools/gvc-dev-sync` |
| `config/labwc/` | Atalhos, ambiente XKB e inicialização da sessão | `rc.xml`, `environment`, `autostart` |
| `config/waybar/` | Modelo das duas barras e estilo base | `config.template.jsonc`, `style.css` |
| `config/themes/` | Temas escuro e claro do GVC OS | CSS, tema do labwc, foot e wofi |
| `config/applications/` | Atalhos `.desktop` do sistema e da suíte | `Exec`, `Icon`, MIME e categorias |
| `config/skel/` | Preferências iniciais copiadas para o usuário live | MIME, GTK, dock fixada e perfil GVC Explorer |
| `apps/gvc-work/` | Código Python/GTK dos aplicativos GVC WORK e GVC Songs | Um módulo `gvc_<app>.py` por aplicativo |
| `tools/` | Comandos de abertura, configuração, instalação e sincronização | Scripts chamados pelos atalhos e atalhos de teclado |
| `assets/icons/apps/` | Imagens de origem com nomes oficiais GVC | PNGs transparentes dos aplicativos |
| `assets/icons/hicolor/` | Ícones do sistema em tamanhos de tema | Gerados pelo `build/gen-assets.sh` |
| `assets/work/` | Ícones da suíte para o instalador GVC WORK | Fontes `GVC_*.png` e tamanhos gerados |
| `docs/` | Documentação pública de arquitetura e desenvolvimento | Guias sem caminhos locais de máquinas |

## Como a sessão inicia

1. O sistema live entra no usuário `gvc` no terminal 1.
2. `config/skel/.profile` inicia `labwc`. Em máquinas virtuais, ativa o renderizador por software quando necessário.
3. `config/labwc/autostart` atualiza as pastas do usuário, cria modelos de arquivo GVC, define o papel de parede e mostra `gvc-welcome`; depois da animação ou de alguns segundos inicia `gvc-dock start`.
4. `tools/gvc-dock` gera `~/.config/waybar/config.jsonc` a partir de `config/waybar/config.template.jsonc`. A configuração cria a barra de status superior e o dock inferior. Uma trava impede supervisores duplicados; o supervisor reinicia a Waybar após uma falha.
5. `gvc-theme` aplica o tema atual e atualiza as barras depois de uma alteração.

As barras são uma única configuração Waybar com dois componentes: menu superior com GVC OS, rede, volume, data/hora e bateria; `gvc-battery` informa a carga real quando há bateria e 100% em computadores sem bateria. A dock inferior centralizada inclui apps GVC, atalhos fixados e janelas abertas. A lista de atalhos pertence ao usuário em `~/.config/gvc-os/pinned.list`.

## Menu, teclado e aplicativos

- `tools/gvc-menu` usa uma trava de processo em `~/.cache/gvc-menu.lock`. Uma nova chamada pede que a janela existente feche, então Super funciona como toggle. A janela GTK não tem decoração; `config/labwc/rc.xml` também desativa a decoração do compositor para o GVC Menu.
- `Super` e `Super+Espaço` abrem ou fecham GVC Menu; `Esc` e clique fora fecham. `Super+Enter`, `Super+E` e `Super+I` abrem GVC COMANDS, GVC Explorer e GVC Settings.
- `XKB_DEFAULT_LAYOUT=br` está em `config/labwc/environment`. Scroll Lock não é capturado por um atalho. A Waybar pode exibir o estado de Caps Lock e Scroll Lock quando estiverem ativos.
- GVC Explorer usa PCManFM com o perfil próprio `gvc-explorer`, definido em `config/skel/.config/pcmanfm/gvc-explorer/pcmanfm.conf`. O `.desktop` e o MIME `inode/directory` apontam para `gvc-explorer`.
- `tools/gvc-templates` cria modelos válidos DOCX, XLSX, PPTX, PDF e TXT na pasta Modelos; `config/skel/.config/libfm/libfm.conf` habilita o menu Criar Novo do Explorer. O tema de ícones GVC mapeia os tipos de arquivo para DOCS, SHEETS, SLIDES, PDF, NOTES e Songs.
- GVC DOCS usa `.docx` como padrão e apresenta uma folha A4 centralizada, com papel claro ou escuro. `.gvcdoc` permanece disponível para compatibilidade.
- `gvc-welcome` mostra uma tela inicial sem credenciais, com data/hora e transição vertical para a área de trabalho. É uma tela de boas-vindas da sessão live, não uma tela de autenticação.
- GVC NOTES é o editor padrão para texto e Markdown. Mousepad não faz parte da instalação; entradas herdadas do sistema são ocultadas. `pavucontrol` fica oculto no menu e serve apenas como mixer acessado pela barra de volume e pelas configurações.

## Suíte GVC WORK e GVC Songs

Cada app tem código em `apps/gvc-work/`, launcher em `tools/`, atalho em `config/applications/` e integração no `tools/gvc-work-setup`. O instalador mantém uma cópia em `/usr/share/gvc-work/payload`, instala módulos em `/usr/lib/gvc-work` e associa formatos em `/etc/xdg/mimeapps.list`. `DESTDIR` permite preparar uma raiz de teste durante o build.

GVC Songs é o player local da suíte. `apps/gvc-work/gvc_songs.py` usa GTK3 e GStreamer para fila, reprodução, pausa, navegação, busca na faixa e volume. A instalação inclui bindings e plugins de áudio do GStreamer. O nome visível continua sendo GVC Songs; o mixer do sistema permanece uma ferramenta separada e oculta.

Quando um novo aplicativo entrar na suíte, atualize em conjunto: o módulo Python, o launcher, o `.desktop`, as associações MIME necessárias, a lista de alvos e dependências do `gvc-work-setup`, o hub, `build/gen-assets.sh`, o pacote `.deb`, o README e este guia. Evite deixar uma entrada de menu sem comando ou ícone de origem.

## Sincronização de desenvolvimento sem gerar ISO

O checkout precisa estar acessível dentro do Linux que está rodando GVC OS, por exemplo em uma pasta compartilhada da VM. No checkout, execute:

```bash
sudo bash build/sync-dev.sh --session
```

O comando copia ferramentas, aplicativos, ícones, atalhos e configurações, instala GVC Songs a partir do payload atualizado e reinicia a sessão gráfica para recarregar `rc.xml` e `autostart`. Os arquivos pessoais de perfil, PCManFM, labwc e Waybar que forem substituídos são copiados para `~/.cache/gvc-dev-sync-backups/`.

Também é possível chamar o instalador diretamente:

```bash
sudo gvc-dev-sync --source /caminho/do/checkout --session
```

O parâmetro `--session` fecha as janelas da sessão ao reiniciar labwc. Sem ele, a configuração da Waybar e o tema são reaplicados, mas alterações de `rc.xml` e `autostart` só entram após reiniciar a sessão. Uma VM que ainda não tem GVC Songs precisa instalar as dependências GStreamer uma única vez; elas já entram na ISO gerada pelo build atualizado.

## Fluxo de build e atualização de assets

No Linux de build, execute `bash build/gen-assets.sh` depois de adicionar ou trocar imagens de origem. O script cria os tamanhos para os ícones do menu, do tema do sistema e do instalador da suíte. Em seguida, `sudo bash build/build.sh` gera `out/gvc-os-amd64.iso`; `--clean` refaz as etapas de build do zero.

Para alterar uma interface, edite a fonte correspondente (`config/`, `apps/` ou `tools/`), sincronize no ambiente de desenvolvimento e reinicie apenas a sessão gráfica quando a alteração pedir. Recompile a ISO quando precisar validar a instalação limpa ou distribuir uma imagem.
