# Progresso GVC OS

- [x] G1 Permissões e ambiente (A5 sistema, B1, LANG, DMI do A11)
- [x] G2 Janelas e rc.xml (A7, A6, regras de fullscreen do A4, Super+P)
- [x] G3 Barra superior (A15, B2 Waybar, B9)
- [x] G4 Menus unificados (A8, A9, A10, B7)
- [x] G5 Menu Iniciar (A4)
- [x] G6 Área de trabalho (A1, A2, A3, A13, B3-B5)
- [x] G7 Configurações e telas (A5 UI, A11, A12, A13, B2)
- [x] G8 Loja de aplicativos (A14)

## Anotações e validação

- G1: UFW fica habilitado por padrão com entrada DROP; regras permanentes liberam apenas as operações de UFW e leitura `dmidecode -t memory` para o grupo `sudo`. O teste de permissões foi validado com `visudo -cf`.
- G2: Chrome passa a usar a decoração do compositor; as ações `ResizeTo`/`MoveToCenter` dependem da versão do labwc e precisam de confirmação visual no PC.
- G3: o relógio visível usa `custom/clock`/`date`; o módulo nativo `clock` permanece configurado como alternativa manual. Em PC sem bateria o módulo não imprime imagem.
- G4: menus GTK3 e diálogos foram validados estaticamente; o posicionamento layer-shell do menu da Lixeira precisa de teste visual em Wayland.
- G5: Menu Iniciar usa layer-shell no monitor principal, com margem calculada pela configuração compartilhada; a dock e a barra superior não foram movidas de monitor (B6 preservado).
- G6: posições agora são pixels + nome da saída; o movimento entre monitores usa o submenu “Mover para o monitor”, pois arrastar entre superfícies Wayland separadas não é confiável. O fallback de monitor desconectado preserva a posição salva.
- G7: Duplicar escolhe o maior modo comum e salva o layout; `wl-mirror` foi incluído como dependência alternativa, mas a execução automática de fallback para monitores sem modo comum ainda exige teste/ajuste de CLI no hardware real.
- G8: a fila suporta operações individuais em sequência; ícones, avaliações e capturas dependem de metadados AppStream/Flathub presentes. Quando não há avaliação real, mostra “Sem avaliações”. O monitor `--updates-only` foi mantido e passa a verificar manifestos assinados; a chave pública de publicação continua vazia no arquivo original, então a verificação remota só funcionará após inserir a chave oficial e configurar `update_url`.
- Validação executada: `py_compile` nos Python alterados; `bash -n` nos scripts alterados; parse do JSON/JSONC gerado, `rc.xml`, metadados `app.json`, SVGs e `visudo -cf`.
- Não foi executada ISO/VM nem sessão Wayland real, conforme o plano de validação do README; multi-monitor, menus GTK, Chrome e instalação final ainda precisam de teste visual no PC.
