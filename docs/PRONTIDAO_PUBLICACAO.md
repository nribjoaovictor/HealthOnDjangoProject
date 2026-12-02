# Prontidão para publicação — revisão complementar

Branch: `deploy-vercel-readonly`. Escopo: favicon, revisão de credenciais e
preparação do commit. Sem commit, push, deploy ou reescrita de histórico.

## Favicon

Adicionado `static/favicon.ico`, escudo verde com cruz branca, seguindo a identidade
visual existente. `templates/base.html` referencia o arquivo estático;
`healthon/urls.py` redireciona `/favicon.ico` para `/static/favicon.ico`.
A rota é marcada como consulta pelo mecanismo existente de somente leitura;
métodos de escrita continuam bloqueados no demo. Não houve mudança no layout,
na autenticação, no consentimento, na dispensação ou nos dados.

## Credenciais: classificação sem divulgação de valores

Revisados os 7 commits alcançáveis pelas referências locais e seus 109 blobs únicos,
incluindo versões históricas do fixture e dos settings. Arquivos binários não
foram tratados como texto. A revisão não abrange objetos Git inacessíveis, cópias
remotas não disponíveis localmente ou configurações da conta Vercel.

| Categoria | Evidência e classificação | Ação antes da publicação |
| --- | --- | --- |
| Fictícias/demonstrativas | O único valor distinto de senha nos campos legados do fixture coincide com a credencial de exemplo documentada no projeto. O build atual fornece seis contas explicitamente fictícias. | Podem integrar a demonstração acadêmica. Não usar essas credenciais para contas privadas, dados reais ou outros serviços. |
| Privadas ou potencialmente reais | Não identificadas nos campos/arquivos revisados. A revisão do repositório não comprova ausência de reutilização fora dele. | Se qualquer credencial de exemplo tiver sido reutilizada em conta privada, substituí-la nessa conta antes da publicação. |
| Chaves de desenvolvimento | Duas constantes históricas de SECRET_KEY: uma com marcador nativo de desenvolvimento do Django e outra explicitamente identificada como fallback local. O estado atual exige chave externa adequada em produção. | Considerá-las públicas. Nunca reutilizá-las em produção. |
| Produção | Nenhuma chave ou credencial foi identificada como de produção no material local revisado. Não foram lidas variáveis privadas da Vercel. | Confirmar que a SECRET_KEY real é exclusiva e diferente das históricas. Se houve reutilização, substituir antes da publicação; isso invalida sessões assinadas existentes. |

As versões antigas do fixture continuam no histórico, conforme autorizado.
Não houve exclusão de commits, force push, limpeza de histórico ou remoção de
backups. Não é necessário reescrever o histórico para ocultar exemplos
intencionalmente públicos, desde que não tenham sido reutilizados como segredos.
Nenhum valor de senha, token, hash ou chave é reproduzido neste relatório.

## Próximo commit

Revisados `git status`, `git diff`, arquivos rastreados e candidatos não rastreados.
A lista definitiva está em [ARQUIVOS_COMMIT_FINAL.txt](ARQUIVOS_COMMIT_FINAL.txt).
Ela contém o conjunto completo das etapas aprovadas, não apenas o favicon.

Inclusões confirmadas:

- Migrations `usuarios/0003_centralize_credentials` e
  `usuarios/0004_protect_clinical_history`, nos respectivos arquivos em
  `usuarios/migrations/`, além dos models, identidade, formulários e backends necessários.
- Consentimento: `usuarios/consent.py`, `usuarios/consent_views.py`,
  `healthon/consent_middleware.py`, sinal em `usuarios/apps.py`, URLs/settings,
  três templates, navegação, JavaScript e testes relacionados.
- `requirements.txt`, `pyproject.toml`, settings, `vercel.json`, `.gitignore`,
  `.vercelignore`, scripts atualizados, testes, fixture sanitizado e documentação.
- Favicon e as 24 capturas acadêmicas já aprovadas.

Não há bancos, backups, logs, arquivos .env, chaves privadas ou ambientes virtuais
na lista. As exclusões Git/deploy permanecem. Não há assinaturas típicas de tokens
GitHub/AWS/Slack/Stripe ou cabeçalhos de chave privada nos candidatos revisados.
O fixture atual contém hashes nativos e nenhum campo legado `senha`. Exemplos de
senha usados em testes/build são dados fictícios intencionais. A varredura de
padrões não substitui confirmação da procedência de credenciais pela equipe.

Não foram adicionados arquivos ao staging. A lista deve ser reconferida caso haja
qualquer alteração posterior; não utilizar inclusão indiscriminada de artefatos.

## Testes após a correção

- 76 testes Django em banco isolado: aprovados, zero reprovados.
- 13 integrações com SQLite fictício somente leitura: aprovadas, zero reprovadas.
- Chromium real: favicon decodificado como imagem 32×32; link estático correto;
  `/favicon.ico` retorna 302 seguido de 200; nenhum erro de console ou HTTP >=400
  nesse cenário. A ausência do favicon apontada na validação anterior está resolvida.
- `manage.py check`: sem problemas.
- `makemigrations --check --dry-run`: sem mudanças.
- `migrate --plan`: nenhuma operação pendente.
- `pip check` e `git diff --check`: aprovados.
- Coleta de estáticos em diretório temporário: favicon incluído.
- SHA-256 do SQLite original igual à referência da etapa aprovada.

Os testes completos de navegador dos três perfis, desktop/celular e 24 capturas
continuam documentados em [VALIDACAO_FINAL.md](VALIDACAO_FINAL.md); nesta revisão
foi repetido especificamente o cenário real do favicon. Nenhum seed foi executado
no banco original. Não há novas migrations.

## Parecer

Pronto para revisão e commit do conjunto aprovado no escopo acadêmico. Não está
preparado para utilização clínica real. Permanecem SEC-04/SEC-05/SEC-11 parciais,
SEC-06/SEC-07 adiadas e os demais limites registrados no relatório consolidado.

Antes da publicação: confirmar a não reutilização dos exemplos como segredos,
conferir variáveis reais e overrides de build, inspecionar o bundle para excluir
banco original/artefatos privados e obter autorização final. Compatibilidade
local foi validada; publicação e smoke tests reais na Vercel ainda não ocorreram.
