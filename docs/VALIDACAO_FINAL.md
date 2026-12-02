# HealthOn — validação final para entrega acadêmica

Validação realizada em 01/12/2026, horário de São Paulo. Não houve commit, push,
merge ou deploy. Nesta etapa foram alterados somente README e documentação;
não foram implementadas funcionalidades nem modificadas regras de dispensação.

Revisão complementar: [prontidão para publicação e correção do favicon](PRONTIDAO_PUBLICACAO.md).

## Parecer executivo

A implementação aprovada passou nos testes locais e está apta à apresentação
acadêmica com dados fictícios. A publicação permanece condicionada à autorização
final, à configuração da plataforma e à inspeção do bundle. Não é um produto apto
à utilização clínica real, nem uma certificação de segurança ou de conformidade
integral com a LGPD.

Entregues: autenticação Django nativa, três perfis, consultas isoladas por identidade,
proteção do histórico, auditoria, demonstração SQLite somente leitura, termo
versionado obrigatório e Meu Perfil. A farmácia conserva a consulta global de
receitas prevista no fluxo acadêmico: esse acesso não seria adequado a dados reais
sem redesenho da autorização.

## Testes executados

| Verificação | Resultado |
| --- | --- |
| Suíte Django em banco de teste isolado | 76 aprovados, 0 reprovados |
| Integração com novo SQLite fictício somente leitura | 13 aprovados, 0 reprovados |
| Chromium real via Playwright, desktop e celular, três perfis | 6 cenários completos aprovados |
| `python manage.py check` | Sem problemas |
| `python manage.py makemigrations --check --dry-run` | Sem mudanças |
| `python manage.py migrate --plan` | Nenhuma operação pendente |
| `python manage.py check --deploy`, produção simulada | Sem problemas |
| `pip check` | Sem dependências incompatíveis |
| `git diff --check` | Sem erros |
| `collectstatic` com destino temporário | Sucesso; JS de consentimento incluído |
| SQLite original: `integrity_check` / `foreign_key_check` | `ok` / zero violações |

Os comandos de verificação do banco original não aplicaram migrations. Os testes
Django usam o banco de testes do runner. A integração e o navegador usaram somente
`/tmp/healthon-final/demo.sqlite3`, regenerado por `scripts/build_demo.py --output`.
O SHA-256 desse artefato permaneceu inalterado durante a integração e o navegador.
Os eventos de testes locais foram direcionados a um diretório temporário.

### Navegador real e capturas

Playwright instalado exclusivamente em `/tmp`, sem alterações nas dependências do
projeto; Chromium headless existente, servidor HTTPS acessível apenas em localhost,
certificado de teste e SQLite fictício com `mode=ro&immutable=1`. Não foram feitos
testes contra a aplicação publicada. O servidor temporário não é configuração de
produção e sua chave/certificado não integram o repositório.

Cenários: médico, paciente e farmácia, em 1440×1000 e 390×844. Em cada cenário:
login inválido e válido; termo; bloqueio de dashboard direto antes do aceite;
rolagem real; botão desabilitado e habilitado pelo checkbox; redirecionamento ao
dashboard correto; consultas existentes e detalhe de receita; Meu Perfil pelo
link visível; cartão Aceito; PDF desabilitado; releitura do termo; logout;
novo login exigindo novo aceite. Sem exceções de JavaScript ou falhas dos fluxos.
Houve um erro de recurso no console: GET `/favicon.ico` retornou 404, confirmado
no log HTTP; não afeta os cenários funcionais. Proposta de correção futura: incluir
um favicon estático e sua referência no template base, mediante aprovação.
Nenhuma correção foi aplicada. Não houve requisições com falha de transporte.
A largura do dashboard foi verificada nos dois tamanhos.

Há 24 screenshots em [screenshots/](screenshots/), com as combinações
`desktop|mobile` × `medico|paciente|farmacia` ×
`termo|dashboard|prescricoes|perfil`. Usam exclusivamente o banco fictício.
Exemplos: [termo móvel](screenshots/mobile-paciente-termo.png),
[perfil móvel](screenshots/mobile-farmacia-perfil.png),
[dashboard médico](screenshots/desktop-medico-dashboard.png).

Limites: Chromium apenas, dois tamanhos; não houve teste em aparelhos físicos,
Safari/Firefox, leitor de tela ou auditoria completa WCAG. Esses resultados não
substituem verificação após publicação na infraestrutura real.

## Comparativo de segurança e situação das vulnerabilidades

As classificações abaixo se referem ao escopo acadêmico aprovado. O relatório
original completo não está salvo no repositório; os identificadores e escopos
foram reconciliados com as instruções de correção aprovadas. SEC-06 e SEC-07
continuam adiadas, sem alegação de correção.

| ID | Situação | Antes → depois e evidência objetiva |
| --- | --- | --- |
| SEC-01 | Corrigida | Credenciais duplicadas em texto puro → `auth_user.password` com hash nativo; migration 0003 remove `senha` dos models legados; banco atual sem esses campos; cinco hashes e vínculos preservados. Artefatos históricos continuam risco separado. |
| SEC-02 | Corrigida | Senha padrão/validação inconsistente → senha e confirmação com validadores Django em `usuarios/credential_forms.py` e `usuarios/identity.py`; regressões em `login/tests.py`. Seis senhas públicas do build são exceção explícita de dados fictícios. |
| SEC-03 | Corrigida | Alterações que não atualizavam a autenticação efetiva → fluxo nativo com confirmação da senha atual, atualização de `User` e invalidação de sessões; `login/views.py`, `login/tests.py`. Alteração bloqueada no demo. |
| SEC-04 | Parcialmente corrigida | Ausência de limitação → reserva atômica persistente local por identidade e origem em `login/throttle.py`; testes de limite/concorrência. No demo, não existe proteção distribuída implementada; firewall não foi configurado nesta etapa. |
| SEC-05 | Parcialmente corrigida | Sessão personalizada → autenticação nativa, renovação, expiração de uma hora, cookies protegidos e respostas sem cache; sessões locais revogáveis. Teste de integração confirma que cookie assinado copiado na Vercel permanece válido até expirar. |
| SEC-06 | Adiada | Melhorias da validação de dispensação não foram implementadas. Revisar validade, cancelamento e dispensação anterior antes de uso real; `usuarios/views.py`, função `dispensar_prescricao`. Somente leitura impede executar esse fluxo na Vercel, sem corrigir a lógica local. |
| SEC-07 | Adiada | Melhorias das transições de status e integridade concorrente da dispensação não foram implementadas. Não há garantia nova de transação atômica/dispensação única; `usuarios/views.py`, `usuarios/models.py`. |
| SEC-08 | Corrigida | Exclusões destrutivas → vínculos `PROTECT`, bloqueios de exclusão nas views/admin e mensagens amigáveis; migration 0004 aplicada; `usuarios/models.py`, `usuarios/admin.py`, `usuarios/test_stage2_security.py`. Registros clínicos preservados. |
| SEC-09 | Corrigida | Manipulação do indicador de validação → atributo fora dos formulários comuns, somente leitura no admin e ações explícitas restritas a superusuário e auditadas; `usuarios/forms.py`, `usuarios/admin.py`. Não existe validação ou integração real com Gov.br. |
| SEC-10 | Corrigida | Logout por GET → exclusivamente POST com CSRF; `login/views.py`, `templates/navbar.html`; testes Django e integração verificam GET sem logout e CSRF. Limite de revogação do cookie permanece em SEC-05. |
| SEC-11 | Parcialmente corrigida | Falta de rastreabilidade → eventos mínimos estruturados em `healthon/audit.py`, arquivo privado local e console no demo; testes de eventos/rollback. Retenção e monitoramento da plataforma não configurados; arquivo local não é imutável e sua escrita não é transação única com SQLite. |
| SEC-12 | Corrigida | Versão antiga → Django 6.0.10 sincronizado em requirements/pyproject, instalado e testado; `pip check` aprovado. Notas oficiais confirmam a versão de segurança. Não foi executado scanner SCA/CVE de toda a árvore de dependências. |

Referências oficiais consultadas:
[versões Django](https://www.djangoproject.com/download/) e
[notas Django 6.0.10](https://docs.djangoproject.com/en/6.0/releases/6.0.10/).
A classificação SEC-12 cobre a atualização aprovada e não promete ausência de
vulnerabilidades futuras.

### Controles transversais reavaliados

- **RBAC/IDOR:** `usuarios/access.py` resolve a identidade autenticada no backend;
  médicos filtram prescrições próprias, pacientes as suas, farmácias os próprios
  cadastros/funcionários. A consulta global de receitas da farmácia permanece
  regra demonstrativa explícita. Testes verificam URLs e parâmetros manipulados.
- **CSRF:** middleware Django ativo; login, logout e aceite protegidos; testes
  enviam requisições sem token e confirmam rejeição.
- **Privacidade:** documentos mascarados nas listagens/perfil, cookies sem CPF/CNPJ,
  auditoria sem conteúdo clínico ou credenciais. Detalhes autorizados ainda podem
  conter informações necessárias ao fluxo; mascaramento não é anonimização.
- **Termo:** `healthon/consent_middleware.py` exige aceite válido vinculado a
  usuário/perfil/versão. Somente termo, POST de aceite e logout são liberados
  antes do aceite para os três perfis. Backend valida concordância/versão;
  `usuarios/test_consent.py` cobre CSRF, isolamento, nova sessão e versão.
- **Infraestrutura:** produção simulada com `VERCEL=1`, chave aleatória temporária,
  host/origem fictícios; DEBUG falso, HTTPS/HSTS, Secure, HttpOnly, SameSite,
  nosniff e DENY verificados pelo código/checks e integração. A qualidade real da
  chave configurada e os controles da conta Vercel não foram inspecionados.

## Integridade do banco original

Conexão somente leitura: SQLite `ok`, zero violações referenciais. SHA-256 igual
à referência obtida antes da implementação do consentimento. Comparação de todas
as tabelas de domínio com `after-manifest.json` da migration 0004 confirmou
conteúdo, IDs e relacionamentos preservados. Comparação privada de fingerprints
confirmou cinco hashes e IDs de usuários inalterados, sem expô-los.

| Registro | Após migration aprovada | Validação final |
| --- | ---: | ---: |
| Identidades locais | 5 | 5 |
| Médico / pacientes / farmácia | 1 / 2 / 1 | 1 / 2 / 1 |
| Medicamentos | 11 | 11 |
| Prescrições / itens | 15 / 21 | 15 / 21 |
| Vendas / itens | 3 / 5 | 3 / 5 |

Nenhum campo legado `senha` existe. As cinco credenciais possuem hashes PBKDF2
nativos reconhecíveis e coincidem com a migração aprovada. A validação final não
usou senhas locais nem realizou login no banco original; preservação das credenciais
foi confirmada por comparação dos hashes. A funcionalidade de autenticação foi
testada em bancos isolados. Uma identidade legada sem domínio permanece preservada
sem receber novos acessos. Não houve seed, migração ou gravação no banco original.

## Compatibilidade com a Vercel

Novo build isolado concluído; seis contas fictícias preservadas, três perfis,
login/logout, termo, Meu Perfil, prescrições e medicamentos verificados.
As 13 integrações verificam bloqueio de escrita, SQL somente leitura, CSRF e cookies;
autenticação/aceite não exigem gravação no SQLite. O artefato tem 11 medicamentos,
14 prescrições, 20 itens de prescrição, 3 vendas e 5 itens de venda.

`pyproject.toml` declara Python 3.12 e o build `python scripts/build_demo.py`;
`manage.py`/`WSGI_APPLICATION` permitem a detecção nativa. Não é necessário definir
manualmente um novo comando de build. Um override já existente no painel da
Vercel pode prevalecer e precisa ser conferido antes da publicação. A plataforma
executa collectstatic; sua execução local em destino temporário passou.
Veja a [documentação oficial](https://vercel.com/docs/frameworks/full-stack/django).

Configurar `SECRET_KEY` aleatória exclusiva (mínimo 50 caracteres, sem valor
previsível), `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` com os domínios efetivos.
`VERCEL=1` é fornecida pela plataforma e ativa produção/somente leitura.
Não enviar banco original, fixture, backups, .env, logs ou credenciais privadas.

Não foi executado build/bundle real pela CLI nem deploy remoto. Ainda precisam
ser validados após autorização: bundle contendo só SQLite fictício; variáveis
reais; estáticos no CDN; firewall/rate limit; retenção de logs e smoke tests HTTPS.

## Artefatos e revisão do commit

Revisados diff, arquivos rastreados/não rastreados, padrões de exclusão e caminhos
do histórico. Não há bancos, .env, backups ou logs rastreados por caminho. Arquivos
candidatos não contêm assinaturas típicas de chave privada, token GitHub, AWS,
Stripe ou Slack; essa varredura de padrões não é um detector universal de segredos.
O fixture atual contém cinco hashes nativos e nenhum campo legado `senha`.

**Atenção:** o Git ainda guarda versões antigas de `dados_iniciais.json` com
credenciais legadas. Sanitizar o arquivo atual não remove o histórico. Antes de
publicar o histórico do repositório, decidir sobre exposição anterior, eventual
rotação de credenciais reutilizadas e tratamento do histórico com autorização.
Não foram expostos os valores, reescrito o histórico ou removidos backups.

Backups em `HealthOnBackups`, fora do repositório: diretório 700 e os três
`before.sqlite3` verificados com 600. Podem conter credenciais antigas. Artefatos
legados locais, venv, SQLite, logs privados e arquivos temporários continuam
excluídos do commit/deploy. O fixture sanitizado deve integrar o commit completo;
não publicar apenas parte das mudanças de autenticação/migrations.

A lista completa de arquivos candidatos está em
[ARQUIVOS_COMMIT_FINAL.txt](ARQUIVOS_COMMIT_FINAL.txt). Inclui as implementações
aprovadas anteriores, testes, configurações, fixture sanitizado, documentação e
24 capturas. A lista é para revisão; nenhum arquivo foi staged ou commitado.

## Limitações e próximos passos

1. Publicar somente após aprovação final e inspeção do bundle/histórico.
2. Manter SEC-06/SEC-07 adiadas: regras de dispensação/status e concorrência.
3. Autorizar futuramente proteção distribuída de login e estratégia de revogação.
4. Definir retenção, monitoramento e recuperação operacional dos logs.
5. Consentimento é temporário por sessão, sem comprovante persistente/PDF ou
   assinatura certificada. Não é consentimento jurídico validado.
6. Arquitetura demo é estática; mudanças exigem novo build. Bootstrap/ícones
   dependem de CDN. Não há integração real com Gov.br.
7. Antes de utilização real seriam necessários revisão clínica/jurídica, autorização
   mais restrita para farmácias, monitoramento e nova avaliação de segurança.

Nenhum desses itens foi implementado nesta validação. Aguarda-se autorização
final para publicação; não há declaração de segurança integral para uso real.
