# HealthOn

Projeto acadêmico do IFES — Campus Serra para demonstrar o gerenciamento de
prescrições, pacientes, medicamentos e dispensações. **Não está preparado para
utilização clínica real.** Exemplos de medicamentos e receitas não são orientação
terapêutica. Utilize exclusivamente dados fictícios em apresentações públicas.

## Tecnologias e funcionalidades

Python 3.12, Django 6.0.10, SQLite, templates Django, Bootstrap 5.3.3 e Bootstrap
Icons. Não utiliza PostgreSQL. O CSS Bootstrap e os ícones dependem de CDN.

- Médico: dashboard, pacientes autorizados, prescrições próprias, itens e catálogo
  de medicamentos; alterações disponíveis somente no ambiente local gravável.
- Paciente: dashboard e consulta das próprias prescrições, validade e status.
- Farmácia: dashboard, consulta de receitas segundo a regra acadêmica, dispensação
  local e gerenciamento dos próprios farmacêuticos.
- Três perfis: login, logout, termo versionado obrigatório e Meu Perfil.
- Vercel: consultas sobre SQLite fictício somente leitura, sem cadastros ou alterações.

## Instalação e execução local

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Em uma instalação NOVA, criar o esquema vazio:
python manage.py migrate
# Opcional, apenas em instalação nova: fixture acadêmico com hashes nativos.
python manage.py loaddata dados_iniciais.json
python manage.py runserver
```

No Windows, ative com `venv\Scripts\activate`. Acesse http://127.0.0.1:8000/.
O fixture é exclusivamente ilustrativo e tem contas diferentes das seis contas
do build. Não o carregue sobre o banco existente nem publique suas credenciais.
Para administrar uma instalação própria, utilize `python manage.py createsuperuser`
e o Django Admin. O seed clínico abaixo reutiliza perfis já existentes.

No banco original deste projeto, as migrations 0003 e 0004 já foram aplicadas
com autorização e backup privado validado. **Não recrie o banco, não recarregue
fixtures e não execute o seed para esta validação final.** Antes de futuras
migrações em um banco existente, pare o servidor e valide backup e restauração.
Não há novas migrations nesta etapa.

## Validação final

A validação final, seus limites, a situação SEC-01 a SEC-12 e a lista de arquivos
para revisão do commit estão em [docs/VALIDACAO_FINAL.md](docs/VALIDACAO_FINAL.md).
A revisão do favicon e das credenciais históricas está em
[docs/PRONTIDAO_PUBLICACAO.md](docs/PRONTIDAO_PUBLICACAO.md).
Capturas com dados exclusivamente fictícios ficam em `docs/screenshots/`.

## Demonstração somente leitura na Vercel

A branch `deploy-vercel-readonly` prepara uma demonstração pública com **SQLite**,
sem PostgreSQL. Nenhum push, merge ou deploy é executado automaticamente por estes
scripts. O banco local `db.sqlite3` e o fixture legado `dados_iniciais.json` não são
usados no build de produção nem devem ser enviados à Vercel.

### Desenvolvimento local

Use Python **3.12**, instale `requirements.txt` e execute `python manage.py migrate`
antes de iniciar o servidor. A nova migração adiciona `Paciente.cadastrado_por`,
sem remover registros. Os pacientes antigos continuam acessíveis aos médicos que
já emitiram suas receitas; pacientes sem receitas e sem médico responsável devem
ser vinculados pelo administrador local. Novos cadastros recebem esse vínculo
automaticamente. As gravações e o visual local continuam disponíveis, respeitando
as permissões abaixo. As sessões são armazenadas no servidor local; somente a demonstração usa cookies assinados.

Não defina `VERCEL=1` ou `HEALTHON_READ_ONLY=1` para o desenvolvimento normal.
O arquivo `.env` não é carregado automaticamente; exporte as variáveis no shell.

### Permissões

- Médico: dashboard com contagens próprias; pacientes cadastrados por ele ou com
  prescrições emitidas por ele; somente suas prescrições e respectivos itens.
  Pode consultar e gerenciar o catálogo de medicamentos no ambiente local.
- Paciente: somente dashboard, listagem e detalhes das próprias prescrições.
- Farmácia: consulta das prescrições para validação e dispensação, conforme o fluxo
  acadêmico original; somente seus próprios dados e farmacêuticos. Não acessa o
  cadastro geral de pacientes nem edita receitas. A consulta global de receitas
  é uma permissão explícita desse perfil neste sistema de demonstração.
- Criação de contas de médicos/farmácias: administração Django local (`/admin/`),
  não pelos perfis clínicos. O perfil farmacêutico não tem dashboard/login próprio.
- Na demonstração, todas as operações de escrita e os formulários de alteração
  são bloqueados inclusive por URL, qualquer que seja o perfil. `/admin/` fica
  indisponível. Apenas consultas explicitamente autorizadas, login/logout e o POST
  específico de aceite do termo são executados. Os controles de alteração ficam ocultos na interface.

### Banco fictício e verificação local

```bash
python scripts/build_demo.py
python manage.py test
python scripts/check_demo.py
```

O primeiro comando cria um banco **novo**, executa as migrações nele e insere dados
fictícios definidos no próprio script. Não abre/copia o banco local nem lê o fixture
legado. Cada build substitui `demo/demo.sqlite3`; o artefato é ignorado pelo Git.
O script de verificação abre esse arquivo com `mode=ro&immutable=1`, testa login,
logout, dashboards, CSRF, HTTPS, cookies e o bloqueio de todas as rotas de escrita,
e verifica que o conteúdo do arquivo permaneceu igual. Uma tentativa de escrita
pelo ORM também precisa falhar com erro de banco somente leitura.

Contas públicas **exclusivamente fictícias**, senha `demo123`:

| Perfil | Documento | Conta adicional para testar isolamento |
| --- | --- | --- |
| Médico | `22222222222` | `55555555555` |
| Paciente | `11111111111` | `44444444444` |
| Farmácia | `33333333333` | `66666666666` |

As credenciais `123` descritas anteriormente pertencem somente ao fixture legado
local; esse fixture não é usado na demonstração publicada.

Para simular produção em outro terminal, após gerar o banco:

```bash
export HEALTHON_READ_ONLY=1
export SECRET_KEY="$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
python manage.py check --deploy
python manage.py collectstatic --noinput
```

O modo de produção exige HTTPS e cookies seguros; `runserver` HTTP puro não é um
ambiente de teste de login de produção. `scripts/check_demo.py` usa requisições
HTTPS simuladas com o cliente Django. Para voltar ao modo local, remova as variáveis
com `unset HEALTHON_READ_ONLY SECRET_KEY`.

### Publicação, somente após autorização

1. Revise os arquivos e autorize separadamente commit/push e publicação. Conectar
   um repositório à Vercel pode disparar deploy automaticamente; faça isso apenas
   após autorizar a publicação.
2. Importe a raiz do projeto na Vercel com o preset Django. Pela CLI, utilize
   Vercel CLI **50.38.0 ou superior**. O projeto usa a detecção nativa de `manage.py`
   e `healthon.wsgi.application`, sem builders legados ou rewrites globais.
3. Configure as variáveis em **Production e Preview**:

   | Variável | Valor |
   | --- | --- |
   | `SECRET_KEY` | Chave aleatória exclusiva, pelo menos 50 caracteres; gere com `get_random_secret_key()` e armazene somente na Vercel |
   | `ALLOWED_HOSTS` | Hosts exatos separados por vírgula, ex.: `healthon-exemplo.vercel.app,saude.exemplo.com` |
   | `CSRF_TRUSTED_ORIGINS` | Origens HTTPS exatas, ex.: `https://healthon-exemplo.vercel.app,https://saude.exemplo.com` |

   A Vercel fornece `VERCEL=1`, que força modo somente leitura, `DEBUG=False`, HTTPS,
   HSTS e cookies seguros. `VERCEL_URL` e `VERCEL_PROJECT_PRODUCTION_URL` acrescentam
   os hosts exatos gerados pela plataforma. Requisições de mesma origem passam na
   validação CSRF; inclua origens adicionais somente quando forem necessárias.
   Não use curingas nem coloque a chave em arquivos versionados.
4. Mantenha o build definido por `[tool.vercel.scripts]` em `pyproject.toml`:
   `python scripts/build_demo.py`. Remova eventuais overrides antigos no painel.
   A Vercel instala as dependências e executa `collectstatic` automaticamente a
   partir de `STATIC_ROOT`; os estáticos são servidos pelo CDN em `/static/`.
5. `.vercelignore` exclui bancos preexistentes, ambientes virtuais e diretórios
   locais, inclusive `.aws`, `.codex`, `.agents` e `.vscode`. `vercel.json` inclui
   explicitamente apenas o SQLite de demonstração gerado e reforça exclusões no
   bundle da função. Antes da primeira publicação, inspecione o bundle do build:
   ele deve conter `demo/demo.sqlite3` e nunca `db.sqlite3`, `dados_iniciais.json`,
   `.env*` ou diretórios de credenciais. Não faça upload manual do banco original.
6. Após autorização, publique pela interface ou CLI e confirme no endereço HTTPS:
   login dos três perfis, consultas, logout, CSS e respostas 403 para alterações.
   A integração real com o ambiente Vercel só pode ser validada após esse passo.

Referência utilizada: [documentação oficial de Django na Vercel](https://vercel.com/docs/frameworks/full-stack/django).
A versão de Python está fixada em `.python-version`; mantenha as dependências de
`pyproject.toml` e `requirements.txt` sincronizadas ao atualizá-las.

### Limitações

- Demonstração estática: cada atualização de dados exige novo build; não há
  persistência de cadastros, dispensações, auditoria ou recuperação de senha.
- As credenciais ficam exclusivamente em `auth_user.password`, como hashes Django.
  O artefato mantém somente contas públicas fictícias. As correções de autenticação
  não tornam o sistema, por si só, apto para dados clínicos reais.
- Na Vercel, cookies assinados protegem a integridade, mas não criptografam o conteúdo.
  A sessão contém somente identificadores internos, verificação nativa e perfil. Logout apaga o cookie do navegador; uma cópia
  previamente roubada continua utilizável até expirar (uma hora). Não há revogação
  centralizada sem armazenamento de sessões.
- `immutable=1` exige que o banco não seja alterado durante a execução da função;
  o build gera o arquivo completo e o runtime apenas o lê.
- Bootstrap e Bootstrap Icons continuam usando o CDN externo já existente.

## Popular os perfis existentes com dados acadêmicos

No ambiente local, com as migrações já aplicadas e o modo somente leitura desativado:

```bash
venv/bin/python manage.py seed_demo
```

Se o ambiente virtual estiver ativado, use `python manage.py seed_demo`. O comando
exige pelo menos um médico, paciente e farmácia já cadastrados; não cria pessoas,
usuários ou perfis e não modifica senhas. Toda a operação ocorre em uma transação.

O seed disponibiliza um catálogo de 10 medicamentos, com apresentações e
concentrações ilustrativas, reaproveitando medicamentos equivalentes já existentes.
Adiciona 12 prescrições com códigos `HO-DEMO-V1-001` a `HO-DEMO-V1-012`, 18 itens,
os quatro status suportados e, com os dois pacientes do exemplo, 3 dispensações
(`Venda`) com 5 itens (`ItemVenda`). As receitas são distribuídas entre os pacientes
existentes; quando há médico responsável cadastrado, o vínculo é respeitado.
As datas usam a data local do primeiro seed; receitas vencidas têm validade passada.
Reexecuções preservam as datas e os dados existentes e não duplicam os exemplos.
Uma colisão de código com registro que não pertence ao seed cancela a transação.

Além disso, receitas anteriores sem medicamentos recebem um item ilustrativo;
nenhum campo original da receita é sobrescrito. Medicamentos reaproveitados também
não são alterados. Os totais criados são exibidos ao término do comando. Edições
posteriores dos exemplos não são sobrescritas nas reexecuções.

O model `Venda` relaciona farmácia, paciente, prescrição e itens, mas não possui
campo de farmacêutico. O seed utiliza as farmácias existentes e preserva os
farmacêuticos; não exige/cria funcionários. Não há página própria de vendas no
sistema: a dispensação aparece como status da receita no dashboard e nas consultas;
os detalhes financeiros ficam registrados em `Venda`/`ItemVenda`.

Na Vercel, `scripts/build_demo.py` continua criando um banco independente, com as
mesmas seis contas públicas e senha `demo123`, e agora chama a mesma função de seed.
O resultado do build tem 11 medicamentos, 14 prescrições (as duas originais mais
12 novas), 20 itens de prescrição, 3 vendas e 5 itens de venda. O runtime continua
somente leitura e o comando `seed_demo` recusa execução nesse modo. Para atualizar
a versão publicada será necessário um novo deploy, após autorização.

Os medicamentos usam nomes/apresentações realistas; fabricantes, vínculos,
receitas, preços e instruções são fictícios e não têm finalidade clínica.

Validação:

```bash
venv/bin/python manage.py test
venv/bin/python scripts/build_demo.py
venv/bin/python scripts/check_demo.py
```

Os testes cobrem reexecução, preservação de identidades, reaproveitamento de
medicamentos, rollback de colisões, relações de dispensação, datas/status, listagens,
detalhes, acesso por perfil e funcionamento do banco demonstrativo somente leitura.

## Segurança da autenticação — primeira etapa

**O código atualizado exige a migração `usuarios.0003_centralize_credentials`.**
Ela já foi aplicada ao banco original, após autorização, backup e validação de
restauração. Não carregue o fixture inicial sobre um banco já populado.

### Credenciais e migração

- `AUTH_USER_MODEL` continua sendo o `User` nativo; o campo `password` de 128
  caracteres é a única fonte de credenciais. Usa `set_password`/`check_password`
  e o algoritmo nativo PBKDF2 configurado por padrão no Django.
- `UsuarioFake` mantém seu nome e IDs por compatibilidade, mas passa a guardar
  vínculos OneToOne com `User` e com `Pessoa` ou `Farmacia`. Não guarda senhas.
  CPF/CNPJ são identificadores de entrada, não chaves de relacionamento.
- A migração usa exatamente a credencial que `UsuarioFake` aceitava no login
  anterior, inclusive quando divergia da senha do cadastro de domínio. Nenhuma
  senha local é redefinida. Os campos antigos `senha` são removidos de
  `UsuarioFake`, `Pessoa` e `Farmacia`.
- Usuários nativos já existentes não são sobrescritos. Identidades legadas sem
  cadastro correspondente são preservadas sem ganhar acesso a outro cadastro.
  Domínios de perfis suportados sem identidade podem ser vinculados por migração,
  sem reaproveitar identidade de perfil conflitante. Conflitos interrompem a
  transação. Funcionários sem login anterior não ganham contas no build.
- A migração de dados é **irreversível**: não há operação que recupere senhas em
  texto puro. Um rollback operacional exige backup completo e código compatível.
  Backups legados podem conter senhas antigas e precisam de acesso restrito.
- O fixture inicial foi convertido para a nova estrutura com hashes; destina-se
  exclusivamente a uma instalação nova. Suas contas locais não são as seis contas
  independentes da Vercel. Não faça `loaddata` para atualizar um banco em uso.

Validação segura antes de qualquer aplicação no banco original:

```bash
# Somente para uma origem LEGADA, ainda anterior à migration 0003:
venv/bin/python scripts/check_auth_migration.py --source /caminho/privado/banco-legado.sqlite3
venv/bin/python manage.py test
venv/bin/python scripts/build_demo.py --output /tmp/healthon-demo-auth.sqlite3
HEALTHON_TEST_DEMO_DB=/tmp/healthon-demo-auth.sqlite3 venv/bin/python scripts/check_demo.py
```

O primeiro comando abre a origem somente para leitura, cria uma cópia privada
em diretório temporário, migra a cópia e verifica credenciais, IDs, relacionamentos,
campos não secretos e integridade referencial. Não imprime senhas ou hashes.
`HEALTHON_TEST_DEMO_DB` é utilizado somente pelo script de testes, não pelos
settings da aplicação publicada.

**Somente depois de aprovação**, com o servidor parado e um backup privado
validado, os comandos para aplicação local são:

```bash
venv/bin/python manage.py migrate --plan
venv/bin/python manage.py migrate
venv/bin/python manage.py check
```

Depois será necessário entrar novamente. As sessões personalizadas antigas não
são aceitas pelo sistema nativo. O banco original já utiliza a estrutura migrada e as credenciais nativas.

### Cadastro e alteração de senha

Os cadastros normais exigem senha e confirmação e executam os validadores nativos.
Os campos são mascarados e nunca são preenchidos com a senha/hash anterior.
Editar sem nova senha preserva a credencial. Alterar a própria senha exige a senha
atual; o formulário verifica a confirmação e a força da nova senha. As sessões
anteriores deixam de autenticar após a mudança, inclusive a sessão atual.

Os três perfis têm acesso à página `login/alterar-senha/` no ambiente gravável.
O administrador também pode gerenciar senhas pelo fluxo nativo do Django Admin.
Os formulários clínicos não permitem alterar senhas ou documentos de login de
terceiros já cadastrados; o médico continua podendo cadastrar um novo paciente
com senha validada e editar seus dados permitidos. O formulário administrativo de
usuário não exibe hashes.

A exceção para senhas públicas demonstrativas ocorre apenas no provisionamento
explícito das seis contas do build. Nenhum validador foi desativado nos cadastros
normais. O seed de medicamentos/receitas continua sem alterar identidades.

### Sessões e logout

Localmente, `SESSION_ENGINE` usa `django.contrib.sessions.backends.db`. O cookie
carrega um identificador aleatório, e a sessão fica na tabela `django_session`.
O login renova o identificador; a duração continua em uma hora. Logout aceita
somente POST com CSRF e remove a sessão do servidor. Uma cópia anterior desse
cookie local deixa de funcionar. CPF/CNPJ e nome não são armazenados na sessão.

Na Vercel permanece o backend de cookies assinados. O sinal nativo de atualização
de `last_login` é condicionado ao ambiente gravável, e o backend clínico verifica
hashes sem setter de atualização automática. Login, consulta, logout e validação de
sessão não gravam no SQLite demonstrativo. O cookie contém apenas os identificadores
internos necessários, o verificador nativo de sessão e o aceite temporário do termo. Cookies conservam
HttpOnly/SameSite=Lax/Secure conforme o ambiente. Respostas autenticadas recebem
`Cache-Control: private, no-store` também localmente.

**Limitação não resolvida da Vercel:** um cookie assinado copiado antes do logout
continua válido até expirar. Não há revogação individual imediata sem estado
externo. O teste de integração confirma explicitamente essa limitação. Alteração
de senha pela aplicação continua bloqueada na demonstração; uma troca pelo build
invalida sessões emitidas a partir da credencial anterior. Um rebuild reemite hashes
com novo salt, e as sessões da demonstração podem exigir novo login.

### Limitação de tentativas

Localmente, o login clínico e o login administrativo usam contadores persistentes
em `usuarios_authattemptbucket`, com operações SQLite UPSERT atômicas:

- Até 5 tentativas inválidas por identidade em janela de 300 segundos.
- Até 25 por origem na mesma janela, compartilhadas entre as entradas protegidas.
- Requisições em andamento reservam orçamento; sucesso devolve a reserva.
- Bloqueio é temporário, não estende a janela indefinidamente e libera
  automaticamente após seu término. Contenção de escrita falha de forma restritiva.
- Somente `REMOTE_ADDR` determina a origem; `X-Forwarded-For` enviado por cliente
  não altera a chave. Atrás de proxy local, revisar a configuração confiável antes
  de interpretar IPs encaminhados.
- Eventos registram resultado e identificadores pseudonimizados por HMAC nativo.
  Não registram senha, hash de credencial, cookie ou documento/IP em claro.
  As mensagens de login são genéricas. A verificação de uma identidade inexistente
  também executa trabalho de hashing; isso reduz diferenças óbvias de processamento,
  sem prometer tempo perfeitamente constante para toda a requisição.

Na Vercel esses contadores **não são gravados**. Não há cache local de instância
usado como proteção distribuída. Portanto, SEC-04 permanece parcialmente corrigida
até uma proteção de infraestrutura ser autorizada e validada.

Configuração recomendada, **sem executá-la nesta etapa**, no Firewall da Vercel:

1. Criar uma regra que corresponda a POST nos caminhos `/`, `/login` e `/login/`.
2. Aplicar rate limiting por IP observado pelo firewall, agregando os caminhos
   para não permitir contornar o limite alternando a URL.
3. Usar inicialmente limite de 5 requisições por IP a cada 5 minutos e bloqueio
   temporário. Essa política conta requisições, inclusive logins corretos; é mais
   restritiva que o contador de falhas local e deve ser ajustada para redes compartilhadas.
4. Incluir Preview e Production e verificar pelos logs do firewall após autorização.
   Disponibilidade e custos dependem do plano; não contratar/ativar opções pagas
   sem aprovação.
5. A limitação por IP **não implementa** o orçamento por identidade distribuída.
   Para isso será necessário armazenamento compartilhado ou mecanismo confiável
   equivalente, em etapa autorizada. Não aceitar um header arbitrário do cliente
   como identidade confiável para contagem.

Referências: [autenticação Django](https://docs.djangoproject.com/en/6.0/topics/auth/default/),
[limitação no Vercel WAF](https://vercel.com/docs/vercel-firewall/vercel-waf/rate-limiting).
Nenhuma regra da conta Vercel foi alterada e nenhum serviço externo foi contratado.

## Segunda etapa de segurança: autorização e infraestrutura

A autenticação da primeira etapa permanece preservada. A migração de autenticação
`0003` já foi aplicada ao SQLite local com validação de preservação.

### Histórico clínico e autorização

A nova migração `usuarios.0004_protect_clinical_history` altera apenas as políticas
de exclusão de três relacionamentos para `PROTECT`: receita → paciente, item →
receita e venda → receita. Não altera valores, IDs, credenciais ou status. Foi
validada em cópia isolada e aplicada ao SQLite local em 01/12/2026, após autorização,
backup privado e restauração de prova com código compatível. A validação final
confirmou preservação dos registros e hashes, com 62 testes Django e 11 testes de
integração aprovados. Os backups anteriores foram mantidos; não houve deploy.

```bash
python manage.py migrate --plan
# Somente depois da autorização e do procedimento de backup/validação:
python manage.py migrate
```

Pacientes com receitas ou vendas não podem ser excluídos. As rotas públicas não
excluem receitas emitidas, e a administração não permite excluir receitas, vendas
e itens de venda. Exclusões de outros registros com vínculos protegidos exibem
mensagem amigável. Os filtros de acesso continuam usando a identidade nativa e
seus vínculos estáveis, nunca o perfil enviado em POST ou confiando no cookie de
interface. As verificações de histórico são feitas no backend.

As farmácias continuam consultando todas as receitas, conforme a regra demonstrativa
explicitamente preservada. Seus cadastros e funcionários permanecem isolados por
unidade. **Essa consulta global não é adequada a uma aplicação clínica com dados
reais** sem definição adicional de autorização por atendimento/vínculo. CPF/CNPJ
são mascarados nas listagens; formulários autorizados ainda podem precisar do
identificador completo.

### Gov.br demonstrativo

`gov_validado` não faz parte dos formulários comuns e parâmetros manipulados não
alteram o atributo. Valores existentes são preservados. Na administração, o campo
é somente leitura e ações explícitas, restritas ao superusuário, podem marcar ou
remover a validação demonstrativa e sincronizar o indicador da identidade. Ações
administrativas são auditadas. Não há integração real com Gov.br.

### Auditoria estruturada

São registrados login, falhas, bloqueios, logout, troca de senha, acessos negados
e criação/alteração/exclusão de registros relevantes. O formato JSON contém apenas:
`timestamp`, `user_id`, `profile`, `operation`, `result`, `resource` e `object_id`.
O usuário registrado é o autor; o objeto pode identificar o alvo da operação.
Tentativas anônimas não recebem uma identidade artificialmente inferida dos dados
submetidos. Não são registrados documentos, senhas, hashes, tokens, IPs, cookies,
corpos de requisição ou conteúdo clínico. A distinção entre inexistência e falta de
acesso em consultas 404 é mantida genérica.

No ambiente local, os eventos são acrescentados a `.private/audit/events.jsonl`,
com diretório privado e arquivo `600`, usando lock e flush para persistência.
`HEALTHON_AUDIT_FILE` pode apontar para outro arquivo em diretório privado. Durante
testes, use um diretório temporário, por exemplo:

```bash
HEALTHON_AUDIT_FILE=/tmp/healthon-tests/audit/events.jsonl python manage.py test
```

Eventos relacionados a transações são emitidos depois do commit, e operações
revertidas não geram sucesso. A gravação do arquivo não forma uma transação única
com o SQLite: falhas de disco/permissão emitem um alerta estruturado no console.
É necessário monitorar esses alertas, definir retenção/rotação operacional e
proteger os arquivos; os logs não são imutáveis contra um administrador do sistema.
Nenhuma rotação ou exclusão de registros/backups foi realizada nesta etapa.

Na Vercel, os eventos vão apenas para os logs estruturados da função. Não há
criação de arquivo de auditoria nem gravação no SQLite demonstrativo. A retenção
real depende da plataforma e não foi configurada nesta etapa. Os logs antigos de
HMAC do limitador são convertidos em eventos mínimos, sem persistir os digests.

### Configuração e dependências

Foi adotado Django **6.0.10**, versão estável corrigida mais recente da linha 6.0
confirmada no PyPI e nos avisos oficiais consultados em 01/12/2026. Não foram
atualizadas as demais dependências. Os manifestos permanecem sincronizados.
Referência: [avisos oficiais de segurança de novembro](https://www.djangoproject.com/weblog/2026/nov/03/security-releases/).

`VERCEL=1` continua forçando demonstração somente leitura. Para produção gravável
fora da Vercel, `HEALTHON_ENV=production` habilita `DEBUG=False`, HTTPS, HSTS e
cookies seguros sem trocar o backend de sessões local. Em produção, chave ausente,
curta, com diversidade insuficiente ou reconhecida como chave de desenvolvimento
é rejeitada. Esses testes são barreiras contra configurações previsíveis; não
provam entropia. Gere a chave com o mecanismo nativo indicado anteriormente e
armazene-a como segredo, sem versioná-la. Os hosts/origens devem ser configurados
para o domínio real. Páginas autenticadas mantêm `Cache-Control: private, no-store`.

`.gitignore`, `.vercelignore` e as exclusões da função foram reforçados para bancos,
sidecars, backups, arquivos de ambiente, credenciais, chaves, diretórios privados e
artefatos de migração. Não apagam arquivos nem retiram automaticamente arquivos já
versionados. O banco demonstrativo gerado no build continua incluído explicitamente.
As credenciais públicas dos exemplos e os valores fictícios dos testes são exceções
intencionais de demonstração; não substitua esses dados por credenciais reais.
O histórico Git legado não foi reescrito e os backups anteriores foram preservados.

Permanecem as limitações documentadas de força bruta distribuída e revogação imediata
de cookies copiados na Vercel. As regras de dispensação e o termo de consentimento
não foram implementados ou alterados nesta etapa.

### Termo de consentimento demonstrativo — versão 1.0

Após o login, médicos, pacientes e farmácias devem ler o modal e marcar a
concordância antes de acessar as páginas protegidas. O backend exige o aceite;
fechar ou contornar visualmente o modal não libera as rotas. Quem discordar pode
sair por POST com CSRF. O modal tem conteúdo rolável, foco inicial e navegação por
teclado; JavaScript deve estar habilitado para controlar o botão de concordância.

Rotas: `/termos/` (leitura), `/termos/aceitar/` (POST com CSRF) e `/meu-perfil/`
(dados do próprio usuário e consulta do aceite). O perfil apresenta documentos
mascarados e um botão de PDF desabilitado, exclusivamente ilustrativo.

O estado contém somente ID interno, perfil, versão, concordância e data/hora na
sessão autenticada. Um novo login, uma nova sessão ou a alteração de
`CONSENT_VERSION` exige nova concordância. Não há tabela, migration, comprovante
permanente, assinatura certificada ou alegação de conformidade integral com a
LGPD. No ambiente local, o estado acompanha a sessão Django no banco; sua limpeza
operacional continua sujeita ao gerenciamento das sessões expiradas do Django.

Na Vercel, o estado fica no cookie assinado, sem escrita no SQLite. A única nova
exceção à barreira de escrita é o POST exato do aceite; cadastros, edições e
exclusões continuam bloqueados. A limitação de revogação de cookies copiados
permanece: uma cópia válida de uma sessão já aceita pode ser reutilizada até sua
expiração, apesar de logout ou novo login no navegador original.

Os testes Django incluem controle de acesso ao termo, CSRF, isolamento por
identidade, versão e expiração. `scripts/check_demo.py` inclui testes do fluxo
nas seis contas e verificações de ausência de escrita no banco demonstrativo.
Para usar um banco demonstrativo isolado já gerado, defina
`HEALTHON_TEST_DEMO_DB=/caminho/para/demo.sqlite3` ao executar esse script.
