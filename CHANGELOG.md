# Histórico de atualizações

## GVC OS 0.4.0 "Aurora" — novo visual inspirado no macOS

Atualização de 30/11/2026. Muda a aparência; nenhuma função do 0.3 foi alterada.

### Corrigido (gerador de ISO)
- `gerar_iso.sh` agora constrói o GVC OS de verdade com `build/build.sh` (antes gerava um Debian Live genérico via live-build, que abria o menu do GRUB mas falhava com "invalid magic number").
- O projeto é copiado para uma pasta Linux nativa antes do build (debootstrap não funciona em `/mnt/c`), com conversão automática de CRLF para LF.
- `build/build.sh` verifica o kernel (assinatura de boot) antes de montar a ISO e confere kernel, initrd e SquashFS lendo de dentro da ISO; a cópia final também é conferida byte a byte.

### Adicionado
- Tokens de design (cores, vidro, tipografia e movimento) em `config/themes/tokens-*.css`, claro e escuro, mais tokens sólidos para "Reduzir transparência".
- Fonte Inter hospedada localmente (funciona offline).
- Papel de parede de ondas (SVG editável + PNGs) gerado por `build/gen-wallpaper.py`.
- Ícones SVG/PNG da barra de menus (busca, ajustes e energia) em versões clara e escura.
- Modo "Reduzir transparência" (arquivo `~/.config/gvc-os/transparency`, automático em hardware fraco) também na barra e na dock.

### Alterado
- Tela de carregamento (Plymouth) com logo `<G>` e barra de progresso fina.
- Tela de login estilo bloqueio de tela: data, relógio gigante e botão Entrar em vidro.
- Barra de menus translúcida de 36px; dock flutuante com ícones de 70px, ampliação ao passar o mouse e tooltip.
- GVC Menu em tela cheia (estilo Launchpad): papel de parede desfocado, busca em pílula, grade de 6 colunas, indicador de seções e dica de uso.
- Animações leves em opacidade/posição; respeitam "reduzir movimento".

### Corrigido
- Foco de teclado visível na barra, dock e launcher.

## GVC OS 0.3.0 — Aurora: Área de trabalho e arquivos

Atualização preparada em 30/11/2026.

- Tela de boas-vindas sem conta ou senha, com relógio, data e entrada animada para a sessão.
- Dock inferior com atalhos GVC de produtividade; menu superior com relógio/data e bateria real em notebooks ou 100% em computadores sem bateria.
- GVC Explorer oferece modelos DOCX, XLSX, PPTX, PDF e TXT com associações e ícones de cada aplicativo.
- GVC WORK pergunta o aplicativo e formato ao criar documentos; DOCX, XLSX, PPTX, PDF e TXT são arquivos válidos.
- GVC DOCS passa a abrir sobre uma página A4 e usa `.docx` como formato padrão, mantendo `.gvcdoc` disponível.
- GVC Menu organiza os aplicativos GVC em uma seção própria e filtra ambas as seções corretamente.
- Atualização da identidade visual do menu e da documentação de arquitetura e experiência.

Título sugerido para o commit: `feat: refresh GVC OS desktop and document workflows`
