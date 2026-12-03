# GVC OS - histórico de versões

## 1.3.1
- Correção de boot: a ISO inclui um marcador versionado e o GRUB usa esse marcador para localizar a própria mídia.
- Versão 1.3.1 atualizada nas configurações, instalador, aplicativos e ferramentas de build.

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
