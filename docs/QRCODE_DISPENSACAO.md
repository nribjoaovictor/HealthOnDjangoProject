# QR Code, consulta individual e dispensação

Implementação na branch `feature/qrcode-dispensacao`, criada de `origin/main`
após a integração do PR #4. Sem commit, push, merge ou deploy nesta etapa.
A migration 0005 foi aplicada ao original em 02/12/2026, após autorização, sem
seed ou alterações clínicas. Veja [MIGRACAO_0005.md](MIGRACAO_0005.md).

## Fluxo entregue

1. Paciente proprietário ou médico responsável seleciona **Exibir QR Code**.
   O backend confere identidade e propriedade e gera dinamicamente o PNG.
2. Modal HealthOn mostra identificador, médico, emissão, validade, situação atual,
   QR centralizado e código manual. O conteúdo é rolável em telas menores.
3. Farmácia autenticada, com termo aceito, abre **Validar Prescrição** no dashboard.
   Pode informar o código ou abrir o scanner com preferência pela câmera traseira.
4. O decoder processa frames no próprio navegador. Ao fechar o modal ou ler um
   código, os tracks são encerrados. A consulta é POST com CSRF, sem token na URL.
5. O backend verifica formato e existência, limita tentativas e concede acesso àquela
   prescrição por cinco minutos. Não há consulta global por IDs. A sessão guarda
   somente ID interno, usuário e prazo; apenas a última consulta fica autorizada.
6. O resultado mostra paciente com documento mascarado, médico, medicamentos,
   quantidades, dosagens, orientações e situação efetiva. Leitura não dispensa.
7. Em ambiente gravável, a farmácia revisa e marca uma confirmação explícita antes
   do POST de dispensação. O backend revalida tudo e registra Venda e ItemVenda.
8. A farmácia recebe um comprovante acadêmico do registro e conserva acesso ao
   próprio histórico, inclusive após expirar o acesso temporário por código.

O QR contém somente UUIDv4 aleatório (122 bits aleatórios), sem CPF, nome,
medicamento, ID sequencial ou credencial de login. O identificador de exibição
existente é previsível e foi preservado, mas não reutilizado como segredo.
O token é um meio de apresentação de uma receita; não substitui autenticação,
autorização ou consentimento e não é assinatura digital certificada.

## Autorização e privacidade

`usuarios/access.py` limita prescrições por médico/paciente. Para farmácias, o
filtro agora permite apenas suas dispensações ou a concessão temporária obtida
pela apresentação do código. Trocar o ID em uma URL não concede acesso adicional.
Somente paciente e médico responsável podem obter os metadados do QR e seu PNG;
farmácia não recebe esses endpoints. Recibos são filtrados pela farmácia responsável.
A consulta global anterior foi removida do dashboard, listagem e detalhe.

O POST do lookup é marcado como sensível para relatórios de erro. Tokens completos,
frames, documentos e dados clínicos não são registrados pela auditoria. Eventos de
consulta/negação/dispensação contêm apenas metadados e IDs internos. Os tokens de
screenshots são exclusivamente de banco fictício de teste, nunca do banco original.

O termo passa a 1.1, pois a responsabilidade da farmácia deixou de mencionar
consulta global. O mecanismo de aceite não mudou; a mudança de versão invalida
aceites anteriores. As rotas novas continuam protegidas pelo middleware de consentimento.

### Tentativas abusivas

20 consultas por usuário em cinco minutos, contando sucesso e falha. Localmente,
UPsert atômico no contador existente, em namespace HMAC separado da autenticação.
Na Vercel somente leitura, contador com lock por processo, sem gravação no SQLite.
Ele não garante limite distribuído entre workers/cold starts. É necessário autorizar
posteriormente proteção agregada na plataforma para POST `/farmacia/consultar/`.
As limitações existentes de revogação de cookies assinados e força bruta distribuída
do login não foram apresentadas como resolvidas.

## SEC-06 — dispensação segura

Corrigida no novo fluxo implementado, com a migration já aplicada ao original; publicação continua pendente
de autorização. Antes da venda são exigidos perfil,
acesso ao registro, consentimento, CSRF e confirmação. Dentro da transação:

- Primeiro comando é UPDATE condicional de `ativa` para `dispensada`, reservando
  a escrita no SQLite; não depende de `select_for_update`.
- Leitura após a reserva confirma emissão/validade, ausência de venda anterior,
  presença de itens e todas as quantidades maiores que zero.
- Venda recebe farmácia autenticada, paciente e prescrição; ItemVenda recebe os
  medicamentos e quantidades, e o horário é registrado pelo model existente.
- Constraint única por prescrição não nula adiciona uma barreira de integridade.
- Falha de validação, integridade ou contenção causa rollback; o endpoint responde
  de forma amigável sem registrar dispensação parcial. Uma repetição consulta o
  estado novamente e não duplica o registro.

Preços e total novos ficam NULL quando não informados; zero não é usado para
representar preço desconhecido. Valores financeiros legados permanecem intactos.

## SEC-07 — estado e histórico

Corrigida no novo fluxo: validação de datas no model/form e no serviço; formulários
com transições somente para ativa/cancelada; prescrições não ativas ou vinculadas
a venda não podem ter campos clínicos alterados. O UPDATE transacional e a constraint
impedem reativação/duplicação pela aplicação. Edições de itens usam a mesma reserva
de escrita do pai. Alterações de nome/dosagem e demais campos clínicos do medicamento
já utilizado em dispensação também são bloqueadas, preservando a referência histórica.

A administração não cria/edita vendas ou itens de venda; receitas encerradas são
somente leitura, e o formulário de itens permite apenas prescrições ativas sem
venda. Exclusão em massa de itens pelo admin fica bloqueada para não contornar
as verificações transacionais. SQL manual/QuerySet.update em código confiável não
é uma API de edição clínica; não constitui uma barreira contra administrador do banco.

Vencimento é calculado na leitura sem escrever status automaticamente, inclusive
no demo. Prescrições canceladas/dispensadas não são reativadas por expiração.
Não houve correção silenciosa de registros legados nem alteração de dados clínicos.

## Migration 0005 — aplicada com autorização em 02/12/2026

`usuarios/migrations/0005_qrcode_secure_dispensing.py`:

1. Adiciona token inicialmente nulo, gera um UUID por registro e depois exige
   unicidade/default UUIDv4; não usa um único default para todas as linhas.
2. Permite NULL nos valores financeiros de Venda/ItemVenda.
3. Adiciona `one_sale_per_prescription`. Antes disso, verifica duplicatas legadas;
   se existirem, interrompe a migração, sem apagar ou consolidar dados.

Validada numa cópia privada isolada do SQLite original: somente 0005 pendente;
15 UUIDs únicos; `integrity_check=ok`; zero violações referenciais. Comparação de
todas as colunas preexistentes, IDs, relacionamentos e hashes confirmou igualdade.
No original há cinco identidades e permanecem 11 medicamentos, 15 prescrições,
21 itens, 3 vendas e 5 itens de venda; não foram encontrados dispensados sem venda
nem duplicatas de venda vinculada. O SHA-256 original permaneceu inalterado durante a implementação pré-migração.
A aplicação autorizada do esquema/tokens consta no relatório específico.

**O original já está compatível com esta versão.** A aplicação da 0005 foi
concluída com backup, restauração de prova e repetição dos testes. Consulte
[MIGRACAO_0005.md](MIGRACAO_0005.md) para comparativos e a intercorrência do
check auxiliar. Migrações futuras continuam exigindo autorização e procedimento seguro.

O seed foi ajustado apenas para provisionar os itens dos registros fictícios
acabados de criar, inclusive situações encerradas, dentro de sua transação.
Ele não altera itens de receitas encerradas existentes. A exceção usa bulk_create
somente no provisionamento interno; não existe opção de bypass em views/forms.
Nenhum seed foi executado sobre o SQLite original. O build mantém seis contas.

## Dependências e infraestrutura

- `qrcode==8.2` e `Pillow==13.0.0` em requirements e pyproject.
- `zxing-cpp==2.3.0` apenas em requirements-dev para decodificação independente.
- html5-qrcode **2.3.8** minificado local, com licença e procedência em
  `static/vendor/html5-qrcode/`; câmera não depende de CDN externo.
- Python 3.12 e Django 6.0.10 preservados. Nenhuma mudança em backends, login,
  throttle de autenticação, credenciais ou arquivos de deploy.

Fontes: [SQLite — transações](https://www.sqlite.org/lang_transaction.html),
[html5-qrcode](https://github.com/mebjas/html5-qrcode/releases/tag/v2.3.8),
[python-qrcode](https://github.com/lincolnloop/python-qrcode),
[Pillow](https://pypi.org/project/pillow/13.0.0/).

## Validação executada

- **95 testes Django, zero falhas**: 76 anteriores e 19 novos, em banco isolado.
  Expectativas anteriores de acesso global e dispensação sem confirmação foram
  atualizadas para exigir a nova política, mantendo os testes de isolamento.
- **15 integrações, zero falhas**: 13 anteriores e duas novas, contra novo SQLite
  efetivamente aberto com `mode=ro&immutable=1`; seis contas preservadas.
- Decodificação real de PNG pelo decoder independente zxing-cpp.
- Concorrência com duas conexões e com dois POSTs HTTP simultâneos: uma venda e
  um conjunto de itens, com a segunda operação bloqueada. Falha injetada na criação
  de itens confirma rollback integral do status e da venda.
- Testes de QR por proprietário/perfil, códigos manipulados/inexistentes, IDOR,
  expiração e vínculo da concessão, limite de tentativas, CSRF, estados encerrados,
  datas futuras/vencidas, quantidades inválidas, ausência de itens e histórico.
- Build independente e migração da cópia isolada aprovados; não usam o banco
  original para produzir o demo. Coleta de estáticos inclui scanner e scripts.
- `check`, `makemigrations --check --dry-run`, `pip check` e `git diff --check`.

### Navegador real e imagens

Chromium real com Playwright e HTTPS localhost, dois servidores separados:
banco fictício gravável e demo somente leitura. Leitura com html5-qrcode real por
imagem e por stream de câmera sintético (canvas), sem mock do retorno do decoder.
Dois encerramentos de tracks confirmados (fechamento e leitura), fallback amigável
quando a câmera está indisponível, e nenhum erro de JavaScript no cenário final.
Nenhum POST para serviços externos; nenhum frame é enviado ao backend.

A câmera **física não foi testada**. Ainda é necessária validação com aparelho
real, iluminação, foco e permissões nos navegadores móveis usados na apresentação.
Câmera exige HTTPS/localhost e navegador compatível. O código manual permanece
como alternativa. Foram testadas viewports 1440×1000 e 390×844 e verificado que os
modais cabem na viewport; seu conteúdo pode exigir rolagem.

17 capturas reais em [screenshots/qrcode-dispensacao/](screenshots/qrcode-dispensacao/):

- [Prescrições do paciente](screenshots/qrcode-dispensacao/desktop-paciente-prescricoes.png)
- [Modal QR Code](screenshots/qrcode-dispensacao/desktop-modal-qrcode.png)
- [Dashboard farmácia](screenshots/qrcode-dispensacao/desktop-farmacia-dashboard.png)
- [Leitura pela câmera sintética](screenshots/qrcode-dispensacao/desktop-leitura-camera.png)
- [Consulta manual](screenshots/qrcode-dispensacao/desktop-consulta-manual.png)
- [Prescrição válida](screenshots/qrcode-dispensacao/desktop-prescricao-validada.png)
- [Vencida](screenshots/qrcode-dispensacao/desktop-prescricao-vencida.png)
- [Já dispensada](screenshots/qrcode-dispensacao/desktop-prescricao-dispensada.png)
- [Confirmação](screenshots/qrcode-dispensacao/desktop-confirmacao-dispensacao.png)
- [Dispensação registrada](screenshots/qrcode-dispensacao/desktop-dispensacao-registrada.png)
- [Demo somente leitura](screenshots/qrcode-dispensacao/desktop-vercel-validacao-somente-leitura.png)
- Versões mobile de dashboards, QR, validade, dispensada e câmera indisponível.

## Vercel e limites

O único POST novo permitido pela barreira de somente leitura é o lookup exato,
com autenticação/consentimento/CSRF. Não escreve no SQLite; o grant fica no cookie
assinado. Dispensação, confirmação e edições continuam bloqueadas. Build gera
novo SQLite com todas as migrations e as seis credenciais fictícias existentes.
`vercel.json` e `.vercelignore` permanecem na configuração já corrigida.

Nenhum bundle/deploy real foi produzido. Revalidar Preview após autorização, em
especial dependências binárias, inclusão de estáticos e limites da plataforma.
O schema original já contém a 0005 autorizada. Tokens não possuem rotação/revogação
individual nesta interface; um novo build gera novos tokens do demo. Revogação
imediata de cookies copiados e rate limit distribuído continuam limitações.
O sistema permanece acadêmico, sem validade clínica/jurídica certificada.

Arquivos desta implementação: [ARQUIVOS_QRCODE.txt](ARQUIVOS_QRCODE.txt).
A migration no original foi autorizada e concluída; commit, push e publicação
continuam aguardando autorização.


## Preparação do PR da versão 2.0

README reorganizado para HealthOn — Versão 2.0, mantendo as seis contas públicas,
incluindo o endereço oficial e selecionando evidências existentes sem remover
as capturas anteriores. Metadados Python atualizados para 2.0.0; isso não cria tag.
`excludeFiles` passa a 255 caracteres, consolidando extensões e excluindo também
testes/scripts de verificação do bundle. As exclusões privadas e o include do
SQLite demonstrativo foram preservados.

Validação local em ambiente limpo de produção: zxing-cpp ausente, dependências
instaladas, build fictício e geração de PNG aprovados. Site-packages medidos em
63,46 MiB; Pillow e suas bibliotecas nativas somam aproximadamente 20,69 MiB;
html5-qrcode minificado ocupa 375.364 bytes. O pacote local de inspeção contém 67,83 MiB extraídos (26,79 MiB em ZIP),
incluindo toda a instalação limpa e a seleção de fontes/assets do builder.
Esses valores não equivalem ao bundle final produzido pela plataforma. Sua validação
remota depende do Preview do PR. 95 testes Django e 15 integrações repetidos e
aprovados; o SQLite original permaneceu inalterado.
