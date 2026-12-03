<div align="center">

# GVC OS v1.3.1

**Leve. Rápido. Minimalista.**

Sistema Linux de 64 bits baseado no Debian Trixie

</div>

---

> 🚧 **Status do Projeto:** Este é um **projeto pessoal aberto**, atualmente em **desenvolvimento ativo**. Apesar de já estar funcional para testes, ainda há **muita coisa para ajustar, corrigir e evoluir** ao longo das próximas atualizações.

Área de trabalho Wayland (`labwc`) com barra, dock e Menu GVC, tudo em português do Brasil, com temas claro e escuro.

## 🎯 Objetivo

| | |
|---|---|
| 🪶 **Leve para qualquer PC** | Rodar bem em computadores simples e antigos, e também em máquinas virtuais. |
| 💻 **Bom para programar** | Ambiente enxuto, terminal próprio (**GVC COMANDS**) e Google Chrome já incluído. |
| 🧰 **Completo no dia a dia** | Apps GVC prontos para arquivos, documentos, planilhas, slides, PDF, notas, mídia e configurações. |

## ✨ O que tem

- **Área de trabalho** funcional, com menu de contexto e Lixeira.
- **Barra de tarefas** com Menu Iniciar, App Store, Explorer, DOCS, SHEETS, SLIDES e Chrome. Os atalhos podem ser reordenados.
- **App Store** com catálogo, apps instalados, atualizações e fila de instalação.
- **GVC WORK:** DOCS, SHEETS, SLIDES e PDF com tela inicial para criar, abrir ou usar modelos.
- **Atalhos úteis:** `Print Screen` abre a captura de tela e `Super+V` abre o histórico da área de transferência.
- **Programas do Windows (`.exe`):** suporte parcial via Wine, que não vem instalado por padrão e pode ser adicionado pela App Store.

## ⚠️ Limitações desta versão

- O modo recomendado é o **live** (roda direto do pendrive ou da máquina virtual). A **instalação em disco** já possui um instalador próprio, mas ainda está em fase de validação.
- Sem tela de login com múltiplas contas por enquanto.
- Apps exclusivos da loja do Windows (`.appx` / `.msix`) **não são suportados**.
- Como o sistema está em construção contínua, bugs visuais, falhas em recursos específicos e mudanças frequentes podem ocorrer.

## 🚀 Como instalar

Você pode obter o **GVC OS** de duas formas:

### Opção 1: Baixar a ISO pronta (Recomendado)
1. Baixe diretamente o arquivo **[GVC-OS_v1.3.1_amd64.iso](https://github.com/gustavocardosotec/GVC-OS/releases/download/v.1.3.1/GVC-OS_v1.3.1_amd64.iso)** (ou acesse a aba **[Releases](https://github.com/gustavocardosotec/GVC-OS/releases)** e baixe-o na seção **Assets**).
2. Escolha como deseja rodar o sistema:
   - **Máquina Virtual (VM):** Carregue a ISO diretamente no VirtualBox, VMware ou QEMU.
   - **Computador Físico:** Crie um pendrive bootável usando o [Rufus](https://rufus.ie/pt/) (ou outro gravador de imagem de sua preferência) e inicie o computador pelo USB.
> ⚠️ **Aviso importante:** CRIE O PENDRIVE BOOTÁVEL EM MODO DD, MODO ISO GERALMENTE RESULTA EM ERROS NA HORA DO BOOT.

---

### Opção 2: Compilar a ISO manualmente
1. Baixe o repositório em **Code → Download ZIP** e extraia os arquivos.
2. Execute o script de compilação correspondente ao seu sistema:
   - **Windows:** dê duplo clique em `COMPILAR (PARA WINDOWS).bat`
   - **Linux:** execute `COMPILAR (PARA LINUX).sh`
3. Após concluir, pegue a imagem gerada em `ISO/GVC-OS_v1.3.1_amd64.iso` e siga os mesmos passos de execução da Opção 1.

> ⚠️ **Aviso importante:** Teste o sistema primeiro em uma máquina virtual ou em **modo live** no pendrive antes de instalar em um computador principal. Caso vá rodar em hardware físico, **faça backup completo dos seus arquivos** antes para evitar qualquer perda de dados.

> 💾 **Requisitos de compilação:** O processo precisa de conexão com a internet e cerca de **8 GB livres** em disco. A ISO final tem aproximadamente **1,5 GB**; os 8 GB são recomendados apenas por margem de segurança. No Windows, o próprio script instala ou orienta a instalação das dependências necessárias.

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