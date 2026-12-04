# CLAUDE.md — GVC OS v2.2

Projeto em `BUILD/` (`build/`, `apps/`, `tools/`, `config/`, `assets/`). Debian Trixie 64 bits, Wayland/labwc, português do Brasil. Versão pública em `apps/version.json` (única fonte; não escreva a versão em outro lugar).

## Design (seguir sempre)

Estilo macOS: limpo, arredondado, discreto e igual em todo o sistema.

- **Janelas:** cantos arredondados (14), borda de 1 px, botões em bolinha no canto superior direito (× fechar, − minimizar, quadrado maximizar).
- **Cantos:** sempre arredondados: 8 px (itens/botões), 12 px (cartões/menus), 13–24 px (painéis/barras). Nunca retos.
- **Cores:** escuro `#171C27`/`#202735`, texto `#F4F6FB`, secundário `#A7B0C0`, destaque `#6F9DE5`, seleção `#344A69`. Tudo novo precisa existir nos temas claro e escuro.
- **Fonte:** Inter, 12 px.
- **Animações:** suaves e curtas (`180ms ease`). Nada pesado: o sistema é leve.
- **Cores em CSS/GTK:** use só valores válidos; cor inválida já impediu apps de abrir.

## Interface

- Chamar a barra inferior de **barra de tarefas**. Ordem inicial: Menu Iniciar, App Store, Explorer, DOCS, SHEETS, SLIDES, Chrome. O usuário pode reordenar; preserve a escolha salva.
- Ícones de janelas fixadas ficam ocultos no módulo de janelas (evita ícone duplicado).
- Menu: Configurações e Energia fixas no rodapé; utilitários menores em GVC Tools. Configurações, Energia, GVC Arquivos e utilitários internos não aparecem como apps comuns.
- Área de trabalho é o PCManFM. Sem arquivos de exemplo nem pastas de mídia no primeiro acesso; crie pastas só quando necessárias.
- DOCS, SHEETS, SLIDES e PDF abrem numa tela inicial (criar, abrir, modelos em memória) sem criar arquivos no perfil.
- Atalhos: `Print Screen` captura, `Super+V` histórico da área de transferência, `Ctrl+Shift+Esc` Task Manager, `Super+L` bloqueia. Padrões de edição (`Ctrl+C/X/V/Z/Y/A/S`) preservados; globais em `config/labwc/rc.xml`.
- Configurações mostra GVC OS (base Debian) e valores reais detectados.

## Segurança

- Senha nunca em argumentos ou logs; bloqueio só após definir senha.
- Atualizações exigem manifesto assinado, HTTPS e hash válido. Sem servidor configurado, nada é consultado.
- Wine é opcional, não vem instalado, com prefixo separado por programa.
- Sem dados pessoais, caminhos locais ou credenciais públicas. Mantenha créditos de terceiros.

## Estado real (não marcar como pronto o que não está)

- Pacote contém só `BUILD/`. O boot tem opção de experimentar (live) ou instalar em disco com Calamares; a instalação remove a conta temporária `gvc` e o login automático, cria a conta escolhida e tenta remover o instalador. **Não validado:** menu do pendrive, BIOS/UEFI, particionamento, criação da conta e primeiro boot instalado. Não anunciar instalação em disco antes de gerar e testar a ISO.
- Sem tela de login com foto/PIN nem fluxo visual de vários usuários.
- Atualização: URL e chave oficiais vazias, aguardando infraestrutura; nada é consultado.
- `.exe` por Wine é parcial; o Wine não vem instalado (só no catálogo). **`.appx`/`.msix`/UWP não são suportados**; texto da interface não deve prometer isso. Windows virtualizado ou remoto é só ideia, não implementado.
- Não anunciar compatibilidade universal. Só declare teste de ISO/VM/hardware que foi executado.

## Manutenção

- Código, manifestos de apps, menu e instalador sincronizados.
- Scripts com permissão executável e finais de linha LF.
- Valide sintaxe (Bash/Python/XML/JSON) após alterar.
