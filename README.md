# HealthOn — Versão 2.0

![Versão 2.0](https://img.shields.io/badge/vers%C3%A3o-2.0-198754)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Django 6.0.10](https://img.shields.io/badge/Django-6.0.10-092E20)
![SQLite](https://img.shields.io/badge/banco-SQLite-003B57)
![110 testes aprovados](https://img.shields.io/badge/testes-110_aprovados-198754)

Sistema acadêmico de prescrição médica digital, desenvolvido no **IFES — Campus
Serra**, com três perfis de acesso e demonstração na Vercel. A versão 2.0 reúne
as melhorias de segurança, privacidade, consentimento, QR Code e dispensação.

**Não está preparado para utilização clínica real.** Os exemplos são fictícios,
não constituem orientação terapêutica e não possuem assinatura digital certificada.
Esta versão está em revisão para integração; a tag `v2.0.0` ainda não foi criada.

---

## 🩺 Funcionalidades por perfil

| Perfil | Funcionalidades e limites |
| --- | --- |
| Médico | Dashboard, pacientes autorizados, prescrições próprias, itens, medicamentos e QR Code das receitas sob sua responsabilidade. Prescrições encerradas têm edição clínica bloqueada. |
| Paciente | Dashboard, listagem/detalhes das próprias prescrições, validade, situação e modal com QR Code individual e código manual. |
| Farmácia | Leitura pela câmera ou código manual, validação individual, confirmação da dispensação no ambiente gravável e histórico exclusivo de suas dispensações. Gerencia seus próprios farmacêuticos. |
| Todos | Autenticação Django, logout por POST, termo obrigatório **v1.1**, Meu Perfil e documentos mascarados onde aplicável. |

Os controles são aplicados no backend. Alterar IDs em URLs ou campos de formulário
não autoriza consultar dados de terceiros. A farmácia não tem mais consulta global
de receitas: precisa apresentar o código ou acessar seu próprio histórico.
Criação administrativa de médicos/farmácias e troca de senha ficam no ambiente
local gravável. Farmacêuticos são registros vinculados à farmácia, sem login próprio.

### 📱 Fluxo do QR Code

1. Paciente proprietário ou médico responsável seleciona **Exibir QR Code**.
2. O modal mostra dados da prescrição, situação atual, QR centralizado e código manual.
3. A farmácia autenticada e com termo aceito escaneia ou informa o código.
4. A consulta por POST com CSRF concede acesso àquela receita por **cinco minutos**.
5. O resultado indica receita válida, vencida, cancelada ou já dispensada.
6. No ambiente gravável, a farmácia revisa e confirma explicitamente a dispensação.

O PNG é gerado dinamicamente. Seu conteúdo é somente um **UUIDv4 aleatório**, sem
CPF, nome, medicamentos ou ID sequencial. QR Code não substitui autenticação.
A biblioteca de leitura roda localmente no navegador, prioriza a câmera traseira
e encerra o stream ao ler ou fechar o modal. Não envia frames a serviços externos.
A câmera exige HTTPS/localhost, permissão e navegador compatível; o código manual
permanece como alternativa.

### 💊 Dispensação segura — SEC-06 e SEC-07

O backend verifica identidade da farmácia, autorização, confirmação, datas, status
ativo, medicamentos, quantidades positivas e ausência de dispensação anterior.
Uma transação começa por UPDATE condicional para reservar a escrita no SQLite;
a constraint de uma venda por prescrição acrescenta proteção contra duplicidade.
Não depende exclusivamente de `select_for_update`.

São criados `Venda` e `ItemVenda`, vinculando farmácia, paciente, prescrição,
medicamentos, quantidades e horário. Falhas revertem toda a operação. Novos valores
financeiros desconhecidos são **NULL**, exibidos como não informados; valores
legados são preservados. O fluxo registra a dispensação integral, sem precificação
ou dispensação parcial.

Datas inválidas, manipulação de status, reativação de receitas dispensadas e edição
clínica após dispensação são bloqueadas. O vencimento é calculado na leitura,
compatível com a demonstração somente leitura. **SEC-06 e SEC-07 estão corrigidas
nesse fluxo acadêmico**, com testes de concorrência e rollback; isso não equivale
a certificação clínica ou jurídica.

---

## 🌐 Acesso online e credenciais demonstrativas

O ambiente online usa **exclusivamente dados fictícios e SQLite somente leitura**.
Na versão 2.0, permite geração, leitura e validação de QR Codes, mas não registra
permanentemente dispensações, cadastros ou edições. O endereço de produção pode
continuar exibindo a versão anterior até a aprovação do PR e do deployment de
produção; o Preview valida a candidata 2.0.

As seis contas públicas abaixo usam a mesma senha demonstrativa **`demo123`**.
Não reutilize essas credenciais em contas privadas ou serviços reais.

**➡️ [Acessar o HealthOn: https://health-on-django-project.vercel.app/](https://health-on-django-project.vercel.app/)**

| Perfil | Documento | Conta adicional para testar isolamento |
| --- | --- | --- |
| Médico | `22222222222` | `55555555555` |
| Paciente | `11111111111` | `44444444444` |
| Farmácia | `33333333333` | `66666666666` |

O build gera essas contas em banco independente. Não copia o SQLite local nem
carrega o fixture legado para o deploy. Os códigos QR demonstrativos são gerados
novamente a cada build.

---

## 🖼️ Evidências visuais

Capturas reais em Chromium, com **dados fictícios e bancos isolados**. O scanner
foi exercitado com decoder real e stream sintético; câmera física não foi testada.

| Paciente: QR Code individual | Farmácia: validação e histórico próprio |
| --- | --- |
| <a href="docs/screenshots/qrcode-dispensacao/desktop-modal-qrcode.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-modal-qrcode.png" alt="Modal de prescrição com QR Code fictício" width="440"></a> | <a href="docs/screenshots/qrcode-dispensacao/desktop-farmacia-dashboard.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-farmacia-dashboard.png" alt="Dashboard da farmácia e seu histórico" width="440"></a> |

| Leitura no dispositivo | Consulta manual |
| --- | --- |
| <a href="docs/screenshots/qrcode-dispensacao/desktop-leitura-camera.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-leitura-camera.png" alt="Janela do scanner com câmera sintética" width="440"></a> | <a href="docs/screenshots/qrcode-dispensacao/desktop-consulta-manual.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-consulta-manual.png" alt="Código fictício no campo de consulta manual" width="440"></a> |

| Resultado da validação | Confirmação explícita |
| --- | --- |
| <a href="docs/screenshots/qrcode-dispensacao/desktop-prescricao-validada.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-prescricao-validada.png" alt="Prescrição válida com itens e quantidades" width="440"></a> | <a href="docs/screenshots/qrcode-dispensacao/desktop-confirmacao-dispensacao.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-confirmacao-dispensacao.png" alt="Confirmação antes da dispensação local" width="440"></a> |

| Dispensação registrada no banco fictício gravável | QR Code no celular |
| --- | --- |
| <a href="docs/screenshots/qrcode-dispensacao/desktop-dispensacao-registrada.png"><img src="docs/screenshots/qrcode-dispensacao/desktop-dispensacao-registrada.png" alt="Registro de dispensação fictícia concluída" width="440"></a> | <a href="docs/screenshots/qrcode-dispensacao/mobile-modal-qrcode.png"><img src="docs/screenshots/qrcode-dispensacao/mobile-modal-qrcode.png" alt="Modal QR Code responsivo com rolagem" width="240"></a> |

<details>
<summary>Evidências anteriores: consentimento e Meu Perfil</summary>

| Termo de consentimento | Meu Perfil |
| --- | --- |
| <img src="docs/screenshots/mobile-paciente-termo.png" alt="Termo em tela móvel, captura anterior da v1.0 do termo" width="240"> | <img src="docs/screenshots/mobile-farmacia-perfil.png" alt="Meu Perfil com aceite e PDF desabilitado, captura anterior" width="240"> |

Essas capturas documentam o marco anterior; o termo vigente agora é **v1.1**.
As 24 imagens anteriores e as 17 novas foram preservadas em [docs/screenshots](docs/screenshots).

</details>

---

## 🛠️ Tecnologias

| Componente | Tecnologia |
| --- | --- |
| Backend | Python **3.12**, Django **6.0.10** |
| Banco | SQLite local gravável; SQLite fictício `mode=ro&immutable=1` na Vercel |
| Interface | Templates Django, Bootstrap **5.3.3**, Bootstrap Icons **1.11.3** |
| Geração de QR | qrcode **8.2**, Pillow **13.0.0** |
| Leitura no navegador | html5-qrcode **2.3.8**, distribuição local com licença preservada |
| Testes de decodificação | zxing-cpp **2.3.0**, exclusivamente em `requirements-dev.txt` |
| Hospedagem | Django nativo na Vercel, sem PostgreSQL |

Bootstrap e ícones usam CDN. O processamento da câmera não depende de serviço
externo. As dependências de produção estão sincronizadas entre requirements e
pyproject; o decoder independente não faz parte delas.

## 🚀 Instalação e execução local

```bash
git clone https://github.com/nribjoaovictor/HealthOnDjangoProject.git
cd HealthOnDjangoProject
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Somente para instalação nova ou migração previamente autorizada:
python manage.py migrate
# Opcional, exclusivamente em instalação nova:
python manage.py loaddata dados_iniciais.json
python manage.py runserver
```

No Windows: `venv\Scripts\activate`. Acesse **http://127.0.0.1:8000/**.
O fixture é acadêmico, tem hashes nativos e não corresponde às seis contas online.
Não o recarregue sobre um banco existente. Para administração local, utilize
`python manage.py createsuperuser` e `/admin/`.

Não defina `VERCEL=1` ou `HEALTHON_READ_ONLY=1` no desenvolvimento gravável.
`.env` não é carregado automaticamente; exporte as variáveis no shell.
O seed `python manage.py seed_demo` reutiliza perfis existentes e é idempotente;
não cria contas nem redefine senhas. Sua execução é bloqueada no modo somente
leitura. **Não executar novamente sobre o banco original para esta publicação.**

### Migrações e preservação

- **0003:** autenticação centralizada no `User` Django; remoção das senhas legadas.
- **0004:** proteção de relacionamentos do histórico clínico contra exclusões.
- **0005:** UUID individual, valores financeiros desconhecidos anuláveis e venda
  única por prescrição.

A 0005 foi aplicada ao SQLite original em **02/12/2026**, após autorização,
backup privado, restauração de prova e ensaio. Preservou dados clínicos,
relacionamentos e cinco credenciais. Detalhes em [MIGRACAO_0005.md](docs/MIGRACAO_0005.md).
Não recrie o banco. Migrações futuras exigem parada do servidor, backup validado
e plano revisado. A migração de credenciais não recupera senhas em texto puro;
rollback operacional exige backup e código compatível.

---

## 🔐 Segurança e consentimento

- Senhas exclusivamente em hashes nativos, validadores Django e troca de senha
  efetiva com confirmação da senha atual no ambiente gravável.
- RBAC e filtros por identidade no backend; controle de IDOR e documentos mascarados.
- Sessões locais no banco, expiração de uma hora e renovação no login; cookies
  HttpOnly/SameSite e Secure em produção; logout apenas POST com CSRF.
- HTTPS, HSTS, DEBUG falso, hosts/origens explícitos, nosniff, proteção contra
  clickjacking e respostas autenticadas `private, no-store` em produção.
- Termo **v1.1** obrigatório para os três perfis; novo login/sessão ou versão
  exige novo aceite. Estado temporário vinculado à identidade, perfil e versão.
- Meu Perfil apresenta dados próprios, documentos mascarados e aceite. PDF é
  demonstrativo e fica desabilitado; não há comprovante permanente ou certificação.
- Histórico protegido nas views, models e administração; criação/edição de vendas
  fora do serviço de dispensação não é disponibilizada pelo admin.
- Auditoria mínima de autenticação, acessos, alterações e dispensação, sem tokens
  completos, senhas, cookies, documentos ou conteúdo clínico nos eventos.

Logs locais ficam em `.private/audit/events.jsonl`, com acesso restrito; na Vercel,
são enviados ao console da função, sem escrita no SQLite. Retenção/rotação e
monitoramento operacional precisam de configuração. O indicador Gov.br é apenas
administrativo/demonstrativo, sem integração real com o serviço.

## ☁️ Build e configuração da Vercel

A plataforma detecta `manage.py` e `healthon.wsgi.application`. O build declarado
em `pyproject.toml` é **`python scripts/build_demo.py`**: gera um SQLite novo,
aplica todas as migrations e cria as seis contas fictícias. A coleta de estáticos
é feita pela integração nativa. Não é necessário cadastrar outro comando manual;
confira se um override no painel está substituindo a configuração do repositório.

| Variável | Configuração esperada em Preview e Production |
| --- | --- |
| `SECRET_KEY` | Chave externa exclusiva e aleatória, mínimo 50 caracteres; nunca versionada |
| `ALLOWED_HOSTS` | Hosts exatos, separados por vírgula |
| `CSRF_TRUSTED_ORIGINS` | Origens HTTPS exatas necessárias, separadas por vírgula |

A Vercel fornece `VERCEL=1`, que ativa produção e somente leitura. Seus hosts
`VERCEL_URL`/`VERCEL_PROJECT_PRODUCTION_URL` são acrescentados à lista permitida.
Login, logout, QR Code, consentimento e consulta não gravam no SQLite demonstrativo.
Os POSTs exatos de aceite/consulta são exceções controladas; dispensações e
alterações continuam bloqueadas, inclusive por URL. `/admin/` fica indisponível.

`vercel.json` inclui `demo/demo.sqlite3` gerado no build e mantém `excludeFiles`
em **255 caracteres**, dentro do limite de 256. Padrões consolidados excluem
arquivos privados, bancos locais, backups, logs, ambientes virtuais e testes/scripts
de verificação do bundle da função. `.vercelignore` atua na seleção do upload;
`excludeFiles` atua no bundle, inclusive para arquivos presentes após o build.
Não substitua essas duas camadas nem faça upload do banco original.

Antes do merge, validar o Preview e seus artefatos/dependências. Não há merge
automático ou promoção de produção por estes scripts. A tag `v2.0.0` aguarda
aprovação do PR e validação do deployment de produção.

Referência: [Django na Vercel](https://vercel.com/docs/frameworks/full-stack/django).

---

## ✅ Testes — 110 aprovados

**95 testes Django + 15 testes de integração = 110 testes aprovados.** Executados
em bancos isolados, antes e depois da migration autorizada. Incluem autenticação,
consentimento, autorização, IDOR, CSRF, QR real, código inválido, validade/status,
concorrência, rollback, registros de venda e modo somente leitura.

```bash
pip install -r requirements-dev.txt
HEALTHON_AUDIT_FILE=/tmp/healthon-tests/audit/events.jsonl python manage.py test
python scripts/build_demo.py --output /tmp/healthon-demo-tests.sqlite3
HEALTHON_TEST_DEMO_DB=/tmp/healthon-demo-tests.sqlite3 python scripts/check_demo.py
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
pip check
git diff --check
```

Também foram executados checks de produção simulada e geração/decodificação real
do QR com decoder independente. Chromium/Playwright validaram interface, leitura
por imagem, câmera sintética, encerramento dos tracks, consulta, confirmação e
responsividade. Câmera física, Safari/Firefox e auditoria completa WCAG não foram
validados. A entrega não substitui teste em aparelho real e no deployment remoto.

## ⚠️ Limitações conhecidas

- Dados e documentos são acadêmicos; não há assinatura digital certificada,
  comprovação integral de LGPD ou validação farmacológica automática.
- Demo estático: novo build recria dados/tokens. Não há persistência clínica de
  cadastros ou dispensações e não há precificação/dispensação parcial no novo fluxo.
- Cookies assinados copiados na Vercel não têm revogação individual imediata;
  podem permanecer válidos até expirar. Sessões locais são revogáveis no servidor.
- Login local tem limitação persistente por identidade/origem. Na Vercel, proteção
  distribuída depende de infraestrutura ainda não configurada nesta etapa.
- Consulta de códigos: 20 tentativas por usuário em cinco minutos; persistente
  localmente, apenas por processo no demo. Cold starts/workers exigem rate limit
  agregado adicional em POST `/farmacia/consultar/`.
- Logs não são imutáveis; sua escrita não é uma transação única com o SQLite.
  Retenção e alertas operacionais precisam de definição.
- Tokens não têm rotação/revogação individual na interface. Histórico Git contém
  credenciais demonstrativas e chaves de desenvolvimento já classificadas como
  públicas; jamais reutilizá-las em produção. Não houve reescrita de histórico.
- A seleção local e as medições de dependências não substituem a inspeção do bundle
  e do Preview real da Vercel.

Melhorias futuras: validação com câmeras físicas, proteção distribuída, revogação
com estado externo, política de logs, acessibilidade ampliada e revisão clínica/
jurídica antes de qualquer proposta de uso real. Não fazem parte desta publicação.

---

## 🗂️ Histórico de versões

| Versão | Escopo funcional |
| --- | --- |
| **1.0** | Sistema de prescrição médica digital, três perfis, gerenciamento de pacientes, medicamentos e prescrições. |
| **2.0** | Consolida autenticação centralizada e segura, autorização/privacidade, auditoria, consentimento, QR funcional, validação individual, dispensação segura, 110 testes e demonstração somente leitura na Vercel. |

As versões agrupam os marcos reais do repositório; não atribuem datas ou tags de
lançamento inexistentes. Parte da segurança e da demonstração foi entregue antes
do QR Code e agora integra o conjunto 2.0.

## 📚 Documentação técnica

- [QR Code, dispensação, SEC-06/SEC-07 e 17 novas evidências](docs/QRCODE_DISPENSACAO.md)
- [Aplicação e comparativo da migration 0005](docs/MIGRACAO_0005.md)
- [Validação anterior e auditoria SEC-01 a SEC-12](docs/VALIDACAO_FINAL.md)
- [Revisão anterior do favicon e de credenciais](docs/PRONTIDAO_PUBLICACAO.md)
- [Arquivos da implementação v2.0](docs/ARQUIVOS_QRCODE.txt)

Relatórios anteriores registram seu momento: a situação atual de SEC-06/SEC-07 e
da migration 0005 é a descrita na documentação específica da versão 2.0.

## 👥 Desenvolvedores

- Caio Monteiro Rangel
- João Victor Nascimento Ribeiro
- João Victor Santos Araújo

**Projeto acadêmico — IFES Campus Serra.**
