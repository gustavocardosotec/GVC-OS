# Regra obrigatória de versionamento do GVC OS

**A única fonte oficial da versão é `apps/version.json` (campo `version`).**

Sempre que um recurso precisar mostrar, consultar, enviar, registrar ou montar um nome com a versão do GVC OS:

1. Em Python, importe `get_version()` ou `user_agent()` de `apps/gvc_version.py`. Não declare constantes numéricas locais.
2. Em scripts shell, leia `apps/version.json` relativo à raiz do projeto, como fazem `build/build.sh`, `build/run-vm.sh` e `build/make-deb.sh`.
3. Não copie a versão para `app.json` individuais. Os manifestos dos aplicativos não têm versão própria; eles pertencem à versão global do sistema.
4. Não fixe versão em User-Agent, título, comentário, nome de ISO ou nome de pacote. Use a fonte central.
5. O `CHANGELOG.md` pode conter versões antigas como histórico; esses números não são configuração ativa.

Se for necessário mudar a versão do release, altere somente `apps/version.json` e atualize o changelog. Faça uma busca por números de release hardcoded antes de entregar.
