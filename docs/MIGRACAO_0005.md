# Aplicação da migration 0005 ao SQLite original

Relatório da etapa de migração, anterior à preparação do PR da versão 2.0.

Concluída em **02/12/2026**, na branch `feature/qrcode-dispensacao`, mediante
aprovação. Não houve commit, push, merge ou deploy.

## Resultado

Aplicada exclusivamente `usuarios.0005_qrcode_secure_dispensing`. SQLite íntegro,
zero violações referenciais e nenhuma migration pendente. Os dados clínicos,
IDs, relacionamentos, contadores clínicos e cinco hashes de credenciais foram
preservados. As 15 prescrições anteriores receberam tokens UUIDv4 únicos.
Nenhum token, senha ou hash de credencial é reproduzido neste documento.

| Registro | Antes | Depois |
| --- | ---: | ---: |
| Identidades locais / credenciais nativas | 5 | 5 |
| Médicos | 1 | 1 |
| Pacientes | 2 | 2 |
| Farmácias | 1 | 1 |
| Medicamentos | 11 | 11 |
| Prescrições | 15 | 15 |
| Itens de prescrição | 21 | 21 |
| Vendas / dispensações | 3 | 3 |
| Itens de venda | 5 | 5 |
| Tokens de consulta | Campo inexistente | 15 UUIDv4 distintos |

Somente os acréscimos/alterações de esquema previstos foram aplicados: token por
prescrição, aceitação de NULL para valores financeiros desconhecidos e constraint
de uma venda por prescrição não nula. Valores financeiros anteriores não foram
transformados em NULL. O histórico de migrations recebeu uma única entrada.

## Backup e restauração de prova

Novo backup privado principal, fora do Git:
`/home/joaovictor/HealthOnBackups/qrcode-migration-2026-12-02-c1384177/`.

Diretório com permissões **700**, `before.sqlite3` com **600**. Mantidos também
os backups anteriores. O diretório contém código aprovado preservado, código
anterior compatível, manifests privados com quantitativos/IDs/relacionamentos,
fingerprints das credenciais, planos e resultados de testes. Nenhum desses arquivos
foi adicionado ao repositório ou excluído.

A restauração foi exercitada em cópia isolada com o código anterior da main,
compatível com a estrutura 0004. Foram verificados os cinco hashes e login,
logout, dashboard, Meu Perfil e consentimento dos três perfis. Após esse teste,
a cópia foi novamente restaurada do backup e comparada integralmente.

Também houve ensaio da 0005 em outra cópia, com os mesmos dados e credenciais.
A comparação de todas as colunas preexistentes confirmou preservação de valores,
IDs e vínculos; a geração/decodificação dos QR Codes e a consulta autenticada
funcionaram na cópia migrada com sessões locais graváveis.

## Ausência de uso concorrente

Nenhum servidor HealthOn ou processo com o banco identificado foi encontrado.
A inspeção ampliada encontrou processos de serviços não dumpáveis cujos descritores
não podiam ser consultados; não se afirmou uma inspeção irrestrita de todo o sistema.
Para garantir ausência de acesso concorrente durante a alteração, foi adquirida
uma transação exclusiva de prova e a execução real manteve
`PRAGMA locking_mode=EXCLUSIVE`, na mesma conexão da migration, até o encerramento.
Não houve falha de aquisição de lock nem outro escritor durante a migração.

## Intercorrência e repetição segura

Na primeira execução, os testes e as comparações de registros passaram. Uma
verificação auxiliar adicional comparou todos os contadores de autoincremento
sem distinguir `django_migrations`. Ela sinalizou seu avanço esperado de 22 para
23 como divergência; **nenhum contador clínico havia divergido**.

Foi feito rollback preventivo, conforme a condição autorizada: banco anterior
restaurado, todas as tabelas e contadores comparados e código anterior compatível
reposto. A implementação aprovada e o estado migrado ficaram preservados
privadamente. Não houve perda de dados nem alteração do código da funcionalidade.

Identificado o falso positivo, a comparação auxiliar foi corrigida fora do projeto:
exige contadores clínicos inalterados, preserva todas as entradas anteriores e
permite somente a nova entrada esperada da 0005 em `django_migrations`.
O código aprovado foi recuperado integralmente, foi criado **outro backup privado**
e todo o procedimento de preparação, restauração, ensaio, migração e testes foi
repetido com sucesso. Não foram corrigidos dados clínicos ou contadores silenciosamente.

## Validação do banco original

- `integrity_check`: `ok`; `foreign_key_check`: zero violações.
- Todas as colunas preexistentes comparadas com o backup, inclusive informações
  clínicas, vendas, itens, usuários, hashes e metadados de autenticação.
- UUIDs de todas as 15 prescrições: formato válido, versão 4, variante RFC 4122 e
  unicidade. O gerador aprovado usa `uuid.uuid4`, com fonte aleatória do sistema;
  não deriva os códigos de IDs sequenciais ou de informações clínicas.
- Cinco hashes nativos reconhecidos e verificados com referência privada, sem
  redefinição. A identidade legada sem domínio continua preservada sem ganhar
  acesso indevido; as quatro identidades vinculadas cobrem os três perfis.
- Nenhum campo legado `senha` reintroduzido.
- Constraint `one_sale_per_prescription` confirmada.
- Nenhum seed ou dispensação de teste executado no banco original.

As verificações funcionais no original usaram uma conexão **somente leitura**,
com cookies assinados temporários de teste, para não modificar sessões,
`last_login`, limitadores ou outros registros. Os três perfis, login/logout,
Meu Perfil e aceite obrigatório do termo **v1.1** foram verificados. Foram gerados
e decodificados 30 PNGs: as 15 prescrições sob o médico e as mesmas prescrições
pelos respectivos pacientes. A consulta por código da farmácia passou. O SQL
capturado não contém operações de escrita e o hash do arquivo não mudou durante
essa validação. O fluxo local com sessões em banco foi validado na cópia isolada.

## Consistência histórica

Nenhuma inconsistência encontrada nas verificações executadas:

- Vendas duplicadas para a mesma prescrição.
- Prescrições dispensadas sem venda ou vendas com prescrição fora desse status.
- Validade anterior à emissão.
- Paciente da venda diferente do paciente da prescrição.
- Quantidades prescritas ou vendidas não positivas.
- Divergência de medicamentos/quantidades entre a prescrição e os itens vendidos.

Essas verificações estruturais não são validação farmacológica ou clínica.
Nenhum registro histórico foi corrigido ou removido.

## Testes finais

| Verificação | Antes da execução final | Depois |
| --- | --- | --- |
| Suíte Django em banco isolado | 95 aprovados | 95 aprovados |
| Integrações com novo SQLite fictício somente leitura | 15 aprovadas | 15 aprovadas |
| Geração e decodificação independente do QR | Aprovada | Aprovada |
| Duas dispensações simultâneas / POSTs concorrentes isolados | Aprovados | Aprovados |
| Django check | Sem problemas | Sem problemas |
| makemigrations --check --dry-run | Sem mudanças | Sem mudanças |
| migrate --plan | Somente 0005 | Sem operações pendentes |
| pip check / git diff --check | Aprovados | Aprovados |

O banco demonstrativo foi regenerado separadamente antes e depois, usando apenas
os dados fictícios do build. As seis contas, o termo 1.1, consultas, QR Code,
autorização e bloqueio de dispensação foram validados pelas 15 integrações. O arquivo
permaneceu inalterado durante os testes; autenticação, geração e consulta por código
não exigiram escrita. As verificações de segurança do Django em produção simulada
também passaram. Nenhum teste de dispensação ou concorrência usou o banco original.

## Limitações e situação final

- SEC-06/SEC-07: fluxo aprovado agora dispõe do esquema necessário no original,
  com proteção de duplicidade, estado e histórico; testes executados em isolamento.
- Continua pendente validação com câmera física. A etapa anterior validou decoder
  real e câmera sintética no Chromium; não houve novos testes em aparelhos reais.
- O limitador do demo é por processo; proteção distribuída depende da plataforma.
- Cookies assinados copiados na Vercel não possuem revogação individual imediata.
- Não houve build/bundle remoto, publicação ou alteração de variáveis da Vercel.
- O sistema permanece acadêmico, sem certificação clínica ou jurídica.

O banco original está íntegro e compatível com a implementação aprovada da branch.
Publicação, commit, push e integração continuam aguardando autorização.
