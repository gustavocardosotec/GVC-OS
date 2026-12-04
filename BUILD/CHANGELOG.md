# GVC OS - histórico de versões

## 2.2 (estabilização e correções gerais)
- G1: sudoers permanente por grupo para UFW e leitura de DMI da memória; UFW habilitado no sistema instalado com política de entrada DROP; energia usa systemd/logind sem depender do sudoers live.
- Ambiente da sessão define `LANG`/`LC_TIME` pt_BR; relógio principal usa `custom/clock` com fallback via `date`; padding da barra superior reduzido.
- Bateria: SVG 34×18 com percentual maior e raio ao carregar; módulo oculto em PCs sem bateria e atualizado por sinal ao conectar/desconectar o carregador; página Energia e bateria adicionada.
- Janelas: Chrome usa decoração do labwc, flags Wayland e tamanho/posição inicial menores; botões de janela regenerados como bolinhas coloridas com símbolos pretos.
- Menu Iniciar: superfície layer-shell no monitor principal, mantendo barra superior e dock visíveis; altura/margem da dock centralizadas em `config/gvc-layout.conf`.
- Menus: novo `gvc-popmenu` GTK3 com ícones, descrições, seleção por clique, fechamento por foco e posicionamento acima do ponteiro; wofi dmenu removido dos cinco scripts; diálogos do desktop agora são modais/transientes e recebem tema GTK.
- Área de trabalho: vista interativa por monitor, posições salvas por saída e pixel (encaixe suave de 8 px), criação no ponto clicado, mover entre monitores pelo menu de contexto e fallback sem perder posição quando um monitor desconecta; criação pergunta o nome antes de criar; Lixeira removida da área de trabalho.
- Configurações: motivo real de falha do firewall, cartões simples de hardware com detalhes técnicos recolhidos e coleta em thread; tipo/velocidade de RAM via dmidecode; modos Estender/Duplicar/Somente tela, Super+P e atualização das vistas do desktop.
- App Store reescrita em GTK3: catálogo APT/Flatpak/AppStream dinâmico, cartões, detalhes, ícones/capturas quando disponíveis, notas somente quando reais, instalados, atualizações, fila de operações, progresso/cancelamento, verificação do GVC OS separada e monitor `--updates-only` preservado no autostart.
- Dock padrão limitada a GVC Explorer, DOCS, SHEETS e SLIDES; arquivos de sincronização de desenvolvimento atualizados para copiar novas configurações, permissões e versões.
- Versão do sistema, aplicativos, branding, ISO e pacotes atualizada para 2.2.

## 2.1.1 (correções do teste prático)
- Barra superior: data e hora voltam a aparecer (o formato `%-d` não é aceito pelo waybar); a bateria agora mostra a porcentagem DENTRO do ícone (novo `gvc-battery-icon`: verde carregando, vermelho abaixo de 20 %).
- Janelas: botões viram bolinhas lisas da cor (vermelho, amarelo, verde); o símbolo só aparece ao passar o mouse; `corner-radius` nos temas do labwc (cantos arredondados em labwc >= 0.8).
- Área de trabalho: Cancelar ao nomear uma pasta/arquivo novo não cria mais o item, e o item novo nasce onde você clicou com o botão direito.
- Configurações: a Lixeira sai do cartão da área de trabalho (já fica na barra de tarefas); o firewall encontra o `ufw` (fica em /usr/sbin, fora do PATH) e lê o status via sudo.
- Versão do sistema: 2.1.1.

## 2.1 (notificações)
- Novo serviço de notificações próprio, `gvc-notifyd` (substitui a falta de um serviço: antes `notify-send` não aparecia em lugar nenhum). Fala o protocolo `org.freedesktop.Notifications`, então vale para Chrome, aplicativos e `notify-send`; o D-Bus sobe o serviço sozinho se chegar um aviso antes do autostart.
- Popup no canto superior direito, translúcido e arredondado (claro/escuro conforme o tema), com imagem, título e texto; some sozinho em ~5 s (pausa ao passar o mouse, no máximo 6 s mesmo que o Chrome peça 25 s). Clique abre o site/app, × fecha, botão direito dispensa.
- Em navegadores mostra o **nome do site** (WhatsApp, Claude, Gmail...) e o ícone do navegador como selo na imagem.
- Central de notificações no sino da barra (ou Super+N): histórico por dia, marcar como lida (uma ou todas), apagar uma, limpar tudo e Não perturbe (também no botão direito do sino). Ícones novos de sino: normal, com aviso não lido e Não perturbe.
- Novo comando `gvc-notify` (toggle, clear, read, dnd, status, send). Histórico em `~/.local/share/gvc-os/notifications.json`.
- Versão do sistema passa a 2.1 (`apps/version.json`, apps, build, ISO `gvc-os-v2.1-amd64.iso`, instalador, User-Agents).

## 2.0 (etapa 4 - sons do sistema)
- Novo tema de sons `gvc` (18 sons + `dialog-information`, gerados por código em `build/gen-sounds.py`; instalados em `/usr/share/sounds/gvc/`): login e logout (arpejo subindo/descendo), notificação (duas notas, quinta), alerta, aviso, erro (batida grave), lixeira (papel amassando), concluído, captura de tela, USB, carregador, bateria fraca, volume e clique.
- Novo `gvc-sound` (toca eventos; `on`/`off`/`status`/`list`) e interruptor "Sons do sistema" em Configurações > Áudio; a escolha fica em `~/.config/gvc-os/sounds`.
- Novo `gvc-sound-watch` (iniciado no autostart): USB conectado/removido, carregador, bateria em 15 % e 5 %, rede conectada/desconectada.
- Teclas de volume passam por `gvc-volumectl` (som de teste, limite de 100 %); o terminal (foot) toca o sino `bell`; Print Screen, Lixeira (dock e app), Backup, Limpeza e Arquivos tocam os sons de ação concluída ou erro.
- Pacote `pulseaudio-utils` explícito na lista do build (`pactl`/`paplay`, usados pelo volume e pelos sons).

## 2.0 (etapa 3 - correções dos pontos de atenção)
- Botões das janelas: nomes de hover corrigidos para os que o labwc lê (`close_hover-active.svg` etc.); novo `gvc-windeco` (install/doctor/chrome) instala o tema em `labwc/` e `openbox-3/`, e em labwc < 0.7 usa botões xbm; o build avisa a versão.
- Cantos: o labwc arredonda só os cantos de cima em qualquer versão (limitação dele); `gvc-windeco doctor` informa.
- Nome do app na barra: gerado dos `.desktop` e `app.json`; apps Tk agora têm classe própria (antes "Tk"); `gvc-dock name ID "Nome"` e `~/.config/gvc-os/app-names.list` para os demais.
- Chrome: regras cobrem Wayland/XWayland e o login garante `custom_chrome_frame`.
- Scroll Lock: usa o LED como fonte da verdade, sincroniza no login, avisa se faltar permissão; regra udev `90-gvc-leds.rules`; `gvc-scrolllock doctor`.
- Print Screen janela ativa: `gvc-screenshot window` e aviso claro quando a janela não é X11.
- Lixeira: quadros reduzidos e animação por tempo (não pula quadros em máquina lenta).
- Menus da barra: editáveis em `~/.config/gvc-os/menus/<menu>.menu` (Rótulo|comando).

## 2.0 (etapa 2 - novo visual estilo macOS)
- Novo wallpaper; barra superior limpa (logo, nome do app, Arquivo/Editar/Exibir/Ir/Janela/Ajuda, teclado, som, bateria %, busca, controles, data/hora, energia).
- Dock flutuante com separador e Lixeira (ícone muda quando há itens); a Lixeira saiu da área de trabalho.
- Janelas sem borda, cantos arredondados, sombra e botões coloridos (verde −, amarelo □, vermelho ×) no canto superior direito, em todos os aplicativos.
- Lixeira com animação ao esvaziar (sacode, tomba derramando e volta vazia) e ícones novos; ícone GVC Disk na área de trabalho.
- Chrome com a própria barra de abas e botões (sem barra duplicada do sistema).
- Menu Iniciar com Configurações e Energia com os ícones GVC no canto inferior direito.

## 2.0 (etapa 1 - correções de uso)
- Área de trabalho em todos os monitores: o monitor secundário agora tem o mesmo menu do botão direito (sem o menu antigo Reconfigurar/Sair).
- Menu Iniciar em tela cheia de verdade, no monitor onde está o mouse.
- Chrome sem botões de janela duplicados (usa só a barra de título do sistema).
- Novo controle de volume compacto (gvc-volume): janelinha única com volume, mudo e saída de áudio.
- Scroll Lock funcionando (LED do teclado/RGB e indicador da barra); teclado BR com modelo ABNT2.
- Print Screen / GVC Screenshot: tela inteira, janela ativa e área agora capturam no Wayland (grim/slurp) e copiam para a área de transferência.
- Versão 2.0 em configurações, instalador, aplicativos e ferramentas de build.

## 1.3.0
- Novo: Configurações > Telas, com vários monitores. Arraste cada tela para a posição real, escolha a principal,
  veja o número de cada uma (botão Identificar), resolução e Hz separados, escala, orientação
  (horizontal, vertical, horizontal invertido, vertical invertido) e taxa variável (VRR). O layout é salvo e restaurado
  a cada sessão; se o pendrive for usado em outro PC, o layout automático é mantido. Se a imagem sumir após aplicar,
  volta sozinho ao layout anterior em 15 s.
- Novo: ferramenta `gvc-display` (list, apply, save, restore, identify, primary).
- Correção: arquivos de configuração com quebra de linha do Windows (CRLF), inclusive o `.profile` que inicia o
  compositor, agora são normalizados para LF.
- Correção: se o labwc cair ao iniciar com a GPU real, a sessão tenta de novo em modo de compatibilidade (software);
  `nomodeset` e `gvc.safe=1` também ativam esse modo. O log da falha fica em `~/.cache/labwc-gpu-falha.log`.
- Correção (boot em PC real): GRUB mostrava "invalid magic number / you need to load the kernel first". O grub.cfg agora
  localiza a mídia pelo arquivo /live/vmlinuz (não depende de label nem do modo de gravação do pendrive); o build valida
  a assinatura do kernel (HdrS), confere kernel e initrd dentro da ISO final e gera o arquivo .sha256 da ISO.
- Versão atualizada em todo o sistema (ISO, Sobre, os-release, instalador, apps, atualizador, User-Agents).
