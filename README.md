<div align="center">

# GVC OS 1.0

**Leve. Rápido. Minimalista.**

Sistema Linux de 64 bits baseado no Debian Trixie

</div>

---

Área de trabalho Wayland (labwc) com barra, dock e Menu GVC, tudo em português do Brasil, com temas claro e escuro.

## 🎯 Objetivo

| | |
|---|---|
| 🪶 **Leve para qualquer PC** | Rodar bem em computadores simples e antigos, e também em máquinas virtuais. |
| 💻 **Bom para programar** | Ambiente enxuto, terminal próprio (GVC COMANDS) e Google Chrome já incluído. |
| 🧰 **Completo no dia a dia** | Apps GVC prontos para arquivos, documentos, planilhas, slides, PDF, notas, mídia e configurações. |

## ✨ O que tem

- **Área de trabalho** funcional, com menu de contexto e Lixeira.
- **Barra de tarefas** com Menu Iniciar, App Store, Explorer, DOCS, SHEETS, SLIDES e Chrome. Os atalhos podem ser reordenados.
- **App Store** com catálogo, apps instalados, atualizações e fila de instalação.
- **GVC WORK:** DOCS, SHEETS, SLIDES e PDF com tela inicial para criar, abrir ou usar modelos.
- **Atalhos úteis:** Print Screen abre a captura de tela e `Super+V` abre o histórico da área de transferência.
- **Programas do Windows (.exe):** suporte parcial via Wine, que não vem instalado e pode ser adicionado pela App Store.

## ⚠️ Limitações desta versão

- O modo recomendado é o **live** (roda do pendrive ou da máquina virtual). A **instalação em disco** já tem um instalador, mas ainda está em validação.
- Sem tela de login com várias contas por enquanto.
- Apps exclusivos da loja do Windows (`.appx`/`.msix`) **não são suportados**.

## 🚀 Como instalar

1. Baixe o repositório: **Code → Download ZIP** e extraia.
2. Compile a ISO:
   - **Windows:** dê duplo clique em `COMPILAR (PARA WINDOWS).bat`
   - **Linux:** use `COMPILAR (PARA LINUX).sh`
3. Pegue a ISO pronta em `ISO/GVC-OS_amd64.iso`.
4. Abra a ISO em uma máquina virtual ou grave em um pendrive e escolha experimentar o sistema (modo live). Teste antes de usar em um computador principal.

> A compilação precisa de internet e de cerca de 20 GB livres. A ISO final tem cerca de 1,5 GB; os 20 GB são apenas por segurança. No Windows, o script instala ou orienta a instalação do que faltar.

## 👤 Créditos

Criado por **Gustavo Vicente Cardoso (GVC Dev)**  
Instagram: [@gvc.dev](https://www.instagram.com/gvc.dev/)  

Sintaxe feita por: [**Claude**](https://www.anthropic.com/claude) (Anthropic) e [**Codex**](https://openai.com/codex) (OpenAI)

## ⚖️ Direitos

**GVC OS** e **GVC WORK** (DOCS, SHEETS, SLIDES, PDF e NOTES)  
© 2026 Gustavo Vicente Cardoso (GVC Dev) · Todos os direitos reservados.

Os nomes, a identidade visual (logotipos e ícones) e o código original pertencem ao autor. Não é permitido copiar, redistribuir ou publicar como próprio, nem remover este aviso de autoria.

Debian, Linux, GTK, labwc, Waybar, Poppler e outros componentes de terceiros mantêm suas respectivas licenças.

<sub>O suporte a hardware vem do kernel, firmware e pacotes Debian e varia por equipamento. Não há promessa de compatibilidade universal.</sub>
