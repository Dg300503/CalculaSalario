# Governança padrão da infraestrutura do CalculaSalario

Documento independente para orientar futuras implementações de infraestrutura do
CalculaSalario. Os documentos operacionais existentes continuam sendo a fonte
detalhada dos procedimentos já disponíveis e não são substituídos por este texto.

## 1. Objetivo e princípios

- Todo trabalho começa em branch e é integrado por Pull Request revisado.
- O GitHub Actions coordena CI e releases; o host de produção constrói e executa as imagens.
- O Portainer, quando presente, serve para observação e contingência, não para controlar a stack no fluxo normal.
- O volume lógico `postgres_data` contém o banco PostgreSQL persistente e nunca deve ser removido por automação.
- Toda alteração deve ser revisável, observável, reversível e acompanhada de evidência sem dados sensíveis.
- Segredos, chaves privadas, bancos, backups, cookies, planilhas operacionais e dados pessoais não entram no Git nem nos logs do GitHub.
- Migrations já aplicadas não são alteradas. Evoluções de esquema usam novas revisões Alembic.
- Folhas fechadas, snapshots, auditoria e versões históricas das regras de cálculo devem ser preservados.

Em produção é proibido executar `docker compose down -v` ou qualquer comando
equivalente que remova volumes. A remoção deliberada de volume só é permitida em
ambiente descartável, com alvo explícito e sem dados que precisem ser preservados.

### 1.1 Responsabilidades

| Papel | Responsável | Estado |
|---|---|---|
| Proprietário funcional | Daniel Cruz | Versionado |
| Responsável técnico | Nauter Daguier | Versionado |
| Aprovador de produção | Daniel Cruz | Versionado |
| Substituto técnico | Bernardo Garcia Marques | Versionado |
| Custódia da cópia externa no `t001521` | Bernardo Garcia Marques | Versionado |

## 2. Estado de confiança

| Estado | Uso |
|---|---|
| Verificado | Observado no host ou demonstrado por teste reproduzível, com evidência registrada. |
| Versionado | Definido no repositório, mas ainda não confirmado no host de produção. |
| Pendente | Exige acesso, decisão, implementação ou teste adicional. |
| Obsoleto | Mantido apenas como histórico e não utilizado como procedimento atual. |

O estado deve qualificar a evidência, não a intenção. Um recurso presente no Git
é apenas `Versionado` até que sua execução no ambiente-alvo seja comprovada.

### 2.1 Inventário desta revisão

| Item | Estado | Evidência ou pendência |
|---|---|---|
| Aplicação Python 3.12, FastAPI e Uvicorn | Verificado | Imagem `calcula-salario:1.1.1` construída e saudável no `srvinfra`. |
| Compose com `app`, `db` e volume `postgres_data` | Verificado | Serviços executados por `compose.production.yaml`; persistência comprovada após restart. |
| PostgreSQL 17 sem porta publicada | Verificado | `postgres:17-alpine` saudável e acessível apenas pela rede Compose. |
| Healthchecks da aplicação e do banco | Verificado | Aplicação e banco saudáveis antes e após backup, restart e restore drill. |
| Container da aplicação sem privilégio root | Versionado | Usuário `app`, UID 10001, no `Dockerfile`. |
| Migrations Alembic no entrypoint | Verificado | Revisão `ace8fb80912f` observada na produção e no restore drill. |
| Testes e integração PostgreSQL no CI | Verificado | PR #2, execução GitHub Actions `31421145978`, aprovada em Python 3.12 com PostgreSQL. |
| Backup e restore PostgreSQL root-owned | Verificado | Backup validado no host e restore concluído em PostgreSQL descartável isolado. |
| Formatação, cobertura e auditoria de dependências no CI | Verificado | PR #2, execução GitHub Actions `31421145978`, aprovada. |
| Validação Bash e ShellCheck | Verificado | PR #2 e validação reproduzível executada no `srvinfra`. |
| Compose de produção com imagem versionada | Verificado | Imagem `calcula-salario:1.1.1`, bind `192.168.100.15:5181` e volume nomeado observados. |
| Workflow de Release SemVer | Verificado | Releases `v1.1.0` e `v1.1.1`; execução `31426661570` concluiu o deploy da PATCH. |
| Runner dedicado de produção | Verificado | Runner `2.336.0`, serviço systemd ativo e habilitado, labels de produção e acessos negativos testados. |
| Deploy, backup, restore e rollback root-owned | Verificado | Instalação, idempotência, lock, backups, restore drill e rollback comprovados no host. |
| Rollback root-owned | Verificado | Retorno `1.1.1` para `1.1.0` e redeploy para `1.1.1` concluídos com healthcheck. |
| Destino `srvinfra` em `192.168.100.15` | Verificado | Hostname e endereço confirmados por sessão SSH em 2026-08-10. |
| Portainer no host, sem stack anterior do CalculaSalario | Verificado | Inventário Docker privilegiado confirmou Portainer e ausência de recursos anteriores do projeto. |
| Restore drill isolado | Verificado | PostgreSQL 17 sem rede, porta ou volume restaurou migration e usuário; container e plaintext removidos. |
| Rollback entre imagens | Verificado | Imagem `1.1.0` retomada com o mesmo volume; produção devolvida à `1.1.1` saudável. |
| Exportação de backup criptografado | Verificado | `.backup.age` e checksum exportados como `root:nauter 0640`; dump em claro permaneceu `root:root 0600`. |
| Backup criptografado fora do host | Verificado | Transferência, checksum, descriptografia, assinatura `PGDMP` e restore isolado comprovados. |

### 2.2 Evidências locais desta revisão

Executadas na branch `docs/governanca-infraestrutura`, sem acesso ao host de
produção:

| Verificação | Resultado |
|---|---|
| `pytest` com cobertura | 28 testes aprovados; cobertura total de 80,28%; aviso de transição futura de `httpx` para `httpx2`. |
| `ruff check app tests scripts migrations` | Aprovado, sem violações. |
| `pip-audit -r requirements.txt` | Aprovado após atualização das dependências vulneráveis. |
| `ruff format --check app tests scripts migrations` | Aprovado após baseline mecânica isolada no commit `f7ffb72`. |
| Bash `-n` | Aprovado no Bash do `srvinfra`, com scripts enviados apenas por stdin. |
| ShellCheck | Aprovado no `srvinfra` com pacote Debian extraído em diretório temporário sem `sudo`. |
| Compose de produção | `docker compose config --quiet` aprovado no `srvinfra`, sem iniciar containers ou criar volume. |

Os testes locais foram executados com Python 3.14. A confirmação oficial de
compatibilidade foi obtida no CI e na imagem com Python 3.12 na execução
`31421145978` do PR #2.

### 2.3 Evidências anteriores ao bootstrap em 2026-08-10

Inspeção SSH somente leitura registrada antes de qualquer alteração:

| Verificação | Resultado |
|---|---|
| Host | `srvinfra`, acessível em `192.168.100.15` por SSH na porta 22. |
| Conta humana | `nauter`, sem grupo `docker` e sem acesso direto ao socket Docker. |
| Disco raiz | 70 GB totais, 58 GB disponíveis e 13% utilizados. |
| Docker | Serviço ativo; cliente Docker 29.6.2; Compose 5.3.1. |
| Portas | `5180`, `9443` e `22` ocupadas; `5181` livre. |
| DNS | `centrasa.corp` é o domínio raiz e resolve para múltiplos endereços; não deve ser redirecionado para o `srvinfra`. |
| Caminhos propostos | Ainda ausentes, sem colisão observada. |
| Containers, imagens e volumes | Pendentes; a conta humana exige `sudo` para consultar o Docker Engine. |
| Serviço existente na porta 5180 | Acesso por `192.168.100.15:5180` respondeu HTTP 302; acesso por `centrasa.corp:5180` não conectou a partir do `t001521`. |

### 2.4 Evidências de produção em 2026-08-10

| Verificação | Resultado |
|---|---|
| Inventário privilegiado | `centrasa`, Portainer e Nginx Proxy Manager preservados; porta 5181 e nomes do novo projeto sem colisão. |
| Primeiro deploy | Versão `1.1.0`, SHA `c6dbb9c640a7501845a38f7af6367d6a1eca88b5`, imagem e labels coincidentes. |
| Aplicação | `http://192.168.100.15:5181`, login HTTP 200 e healthcheck com PostgreSQL. |
| Persistência | Login com senha alterada e mesmo volume `calcula_salario_postgres_data` após restart. |
| Backup local | Dumps `pg_dump -Fc`, checksums válidos e aplicação saudável após parada controlada. |
| Cópia externa | `age` no host e no `t001521`, chave privada com ACL local, `.age` transferido e checksum válido. |
| Restore drill | Container PostgreSQL 17 com `network=none`, sem portas ou volume; migration `ace8fb80912f` e um usuário restaurados. |
| Lock e idempotência | Segunda manutenção rejeitada pelo lock; mesma versão saudável não recriou serviços. |
| Runner | Serviço systemd ativo/habilitado; sem Docker, ambiente ou backup; sudoers validado pelo `visudo`. |
| Release | Execução `31425477416` aprovada; job no host chamou somente o deploy root-owned e foi idempotente. |
| Release PATCH | Execução `31426661570` aprovou a `v1.1.1`; deploy terminou com SHA `42517200346483e3ce6805d5a02827bd63f10b30`. |
| Rollback real | Às 17:05, `1.1.1` retornou para `1.1.0`, SHA `c6dbb9c640a7501845a38f7af6367d6a1eca88b5`, preservando `calcula_salario_postgres_data`. |
| Retomada da produção | Às 17:06, o deploy root-owned devolveu a aplicação à `1.1.1`; healthcheck externo e página de login responderam com HTTP 200. |

## 3. Acesso SSH e administração

O acesso humano deve usar chave SSH individual a partir de máquina autorizada.
Nunca registrar chave privada, senha ou token neste documento, no repositório ou
em logs de automação.

O host de produção é o `srvinfra`, no endereço `192.168.100.15`. O acesso
humano verificado usa a conta individual `nauter` e SSH na porta 22, sem incluir
credenciais no comando ou neste documento:

```bash
ssh nauter@192.168.100.15
```

Para acessar uma porta publicada apenas em loopback:

```bash
ssh -L <porta-local>:127.0.0.1:<porta-remota> <usuario-individual>@<host-producao>
```

O usuário humano pode usar `sudo` interativo durante bootstrap e manutenção
autorizada. O runner não reutiliza a conta humana e não recebe sudo genérico.

O operador automatizado nunca solicita nem recebe senha por chat, arquivo ou
variável. Quando um comando exigir `sudo` interativo:

1. o operador prepara e revisa o comando ou script versionado;
2. Nauter Daguier o executa em um terminal próprio conectado ao `srvinfra`;
3. a senha é digitada somente no prompt do `sudo` e não é copiada para o chat;
4. apenas a saída sanitizada, sem segredos ou dados operacionais, retorna como evidência;
5. o operador continua as verificações não privilegiadas por SSH.

Antes de uma janela administrativa, registrar sem segredos:

```bash
hostname
df -h
docker version
docker compose version
docker compose ps
docker volume inspect <volume-real-do-postgres>
curl --fail http://127.0.0.1:<porta>/api/health
```

Toda ação destrutiva exige alvo resolvido explicitamente, backup identificado,
responsável presente e plano de retorno aprovado.

## 4. Desenvolvimento e CI

O fluxo obrigatório é:

```text
branch -> Pull Request -> CI -> revisão -> merge em main
```

O CI atual já executa testes, Alembic em base descartável e integração com
PostgreSQL via Docker Compose. O gate-alvo deve incluir também:

- instalação reproduzível das dependências;
- formatação e lint Python;
- testes unitários e de integração;
- cobertura mínima aprovada;
- auditoria de dependências;
- `alembic upgrade head` e `alembic check`;
- build e healthcheck da imagem com PostgreSQL;
- validação sintática dos scripts shell;
- ShellCheck para scripts shell.

As ferramentas Python adotadas são:

| Finalidade | Ferramenta | Comando-base |
|---|---|---|
| Lint e imports | Ruff | `ruff check .` |
| Formatação | Ruff | `ruff format --check .` |
| Cobertura | pytest-cov | `pytest --cov=app --cov-report=term-missing` |
| Dependências vulneráveis | pip-audit | `pip-audit -r requirements.txt` |

As versões ficam fixadas em `requirements-dev.txt`. A linha de base medida foi
de 80%; portanto o piso inicial de cobertura será 80% e não poderá diminuir sem
justificativa e aprovação explícitas.

Quando existir o diretório `ops/`, os scripts devem ser validados com:

```bash
find ops -type f -name '*.sh' -print0 | xargs -0 -r -n1 bash -n
find ops -type f -name '*.sh' -print0 | xargs -0 -r shellcheck
```

O `docker/entrypoint.sh` também deve participar dessas validações. Merge em
`main` exige todos os gates obrigatórios aprovados. Mudanças em models,
migrations, Dockerfile, Compose, scripts operacionais, permissões ou workflows
exigem revisão técnica e de infraestrutura.

Mudanças no motor de folha exigem ainda teste automatizado, caso numérico
validado e revisão das regras de negócio.

## 5. Release e deploy

Fluxo-alvo:

```text
Pull Request -> CI -> merge em main -> Release vX.Y.Z
-> validação hospedada -> runner de produção -> comando root-owned
-> lock -> backup -> build no host -> Compose -> healthcheck -> evidência local
```

O workflow de produção aceitará somente Release publicada, não prerelease e com
tag SemVer estrita `vMAJOR.MINOR.PATCH`. A etapa hospedada deve:

1. confirmar que a tag aponta para um commit pertencente a `main`;
2. confirmar que o conteúdo de `VERSION` corresponde à versão sem `v`;
3. executar testes, auditoria, migrations em base descartável e build Docker;
4. produzir como saída a versão sem `v` e o SHA completo do commit;
5. não enviar segredo ou conteúdo operacional ao job hospedado.

O job no host não deve executar código arbitrário vindo do checkout da Release
nem actions externas. Depois de instalado e validado, ele chamará somente:

```bash
sudo /usr/local/sbin/calcula-salario-deploy "$VERSION" "$COMMIT_SHA"
```

O comando root-owned deve validar usuário chamador, quantidade e formato dos
argumentos, versão, SHA, tag, ancestralidade em `main`, lock global, backup,
build, troca atômica do ambiente, Compose sem build na etapa de subida,
healthcheck e imagem efetivamente executada. Repetir a mesma versão saudável
deve ser idempotente.

Este fluxo foi `Verificado` pelas Releases `v1.1.0` e `v1.1.1`, execuções
`31425477416` e `31426661570`. O job no host executou somente o comando
root-owned; a PATCH foi implantada e posteriormente participou do ensaio real
de rollback e retomada da produção.

## 6. Contrato do host

Os valores abaixo precisam ser aprovados e observados no host antes de passarem
de `Pendente` para `Verificado`.

| Recurso | Padrão efetivo | Estado |
|---|---|---|
| Host | `srvinfra` (`192.168.100.15`) | Verificado |
| Clone | `/opt/calcula-salario/src` | Verificado |
| Compose | `/opt/calcula-salario/src/compose.production.yaml` | Verificado |
| Serviços | `app` e `db` | Verificado |
| Imagem da aplicação | `calcula-salario:<versão>` | Verificado |
| Volume lógico | `postgres_data:/var/lib/postgresql/data` | Verificado |
| Nome real do volume | `calcula_salario_postgres_data` | Verificado |
| Ambiente | `/etc/calcula-salario/calcula-salario.env`, modo `0600` | Verificado |
| Backups locais | `/var/backups/calcula-salario`, diretório `0700` | Verificado |
| Estado de deploys | `/var/lib/calcula-salario/deployments` | Verificado |
| Lock global | `/run/lock/calcula-salario-maintenance.lock` | Verificado |
| Log local | `/var/log/calcula-salario-deploy.log`, modo `0600` | Verificado |
| Bind e porta | `192.168.100.15:5181` | Verificado |
| URL por IP | `http://192.168.100.15:5181` | Verificado |
| URL por nome opcional | `http://calcula-salario.centrasa.corp:5181` | Pendente de novo registro DNS, sem bloquear o deploy |
| Proxy e TLS iniciais | Sem proxy; HTTP; `HTTPS_ONLY=false` | Verificado |

O arquivo persistente de ambiente conterá segredos e configuração operacional,
ficará fora do clone, pertencerá a `root` e terá modo `0600`. O deploy deverá
alterar somente a variável da imagem, usando arquivo temporário no mesmo
filesystem, modo `0600`, `fsync` quando aplicável e rename atômico.

Configuração não secreta inicial:

```dotenv
COMPOSE_PROJECT_NAME=calcula-salario
CALCULA_SALARIO_IMAGE_TAG=<versao-sem-v>
CALCULA_SALARIO_BIND_IP=192.168.100.15
APP_PORT=5181
APP_ENV=production
HTTPS_ONLY=false
PROXY_HEADERS=false
```

O domínio raiz `centrasa.corp` resolve para múltiplos endereços da infraestrutura
e não será alterado. A URL inicial e canônica desta fase será
`http://192.168.100.15:5181`. Se for desejado acesso por nome, deve ser criado um
novo registro A dedicado, `calcula-salario.centrasa.corp`, apontando para
`192.168.100.15`. Como não haverá proxy inicialmente, a porta `5181` fará parte
da URL. A porta `5180` permanece reservada para o serviço já existente.

O Compose de produção usa `image: calcula-salario:${CALCULA_SALARIO_IMAGE_TAG}`
e não `build:` durante a troca. O caminho de desenvolvimento permanece separado
em `docker-compose.yml`.

## 7. Runner e segurança

Padrão efetivo para o runner:

- usuário `github-runner-calcula-salario`;
- serviço systemd dedicado;
- labels `self-hosted`, `linux`, `x64` e `centrasa-prod`;
- sem participação no grupo `docker`;
- sem acesso ao volume PostgreSQL, `.env`, backups ou credenciais da aplicação;
- sem sudo genérico.

O sudoers permitirá exclusivamente:

```sudoers
github-runner-calcula-salario ALL=(root) NOPASSWD: /usr/local/sbin/calcula-salario-deploy *
```

O script root-owned validará rigorosamente os dois argumentos antes de qualquer
operação. Não conceder ao runner acesso direto a shell administrativo, Docker,
Git, instalação de pacotes, backup, restore ou rollback. Validar a regra com
`visudo -cf` e testar comandos permitidos e negados.

Runner, serviço e sudoers estão `Verificados`. O usuário não pertence ao grupo
Docker, não lê ambiente ou backups e o sudoers passou em `visudo -cf`.

## 8. Lock, backup, restore e rollback

Backup, deploy, restore e rollback compartilham um lock global não bloqueante.
Chamadas manuais adquirem o lock; chamadas internas herdam o lock. Uma segunda
manutenção simultânea falha antes de alterar imagem, ambiente ou dados.

### 8.1 Backup

O backup root-owned usa formato custom do `pg_dump`, para a aplicação antes da
cópia lógica e mantém apenas o PostgreSQL ativo. O dump é consistente e foi
validado com `pg_restore --list`; não é snapshot físico nem cópia fria do volume.

O procedimento root-owned de produção:

1. adquirir ou herdar o lock;
2. parar `app` para impedir novas gravações;
3. manter `db` ativo para executar `pg_dump` consistente;
4. criar o backup em arquivo temporário com permissões restritas;
5. validar o arquivo com ferramentas PostgreSQL adequadas;
6. gerar checksum e metadados mínimos sem conteúdo de negócio;
7. promover o arquivo atomicamente para o diretório de backups;
8. reiniciar `app` mesmo após falha e validar o healthcheck;
9. preservar o backup anterior à troca de imagem ou configuração.

O volume PostgreSQL nunca é copiado enquanto o banco está escrevendo sem uma
estratégia de snapshot suportada. Backups devem ter retenção definida e cópia
criptografada fora do host.

Objetivos operacionais iniciais definidos para o projeto:

- RPO normal de até 24 horas, com backup adicional obrigatório antes de deploy, migration, restore ou rollback;
- RTO de até 4 horas durante janela assistida;
- retenção local de 30 backups diários e 12 backups mensais;
- ao menos uma cópia criptografada fora do `srvinfra`.

O backup primário permanece no próprio `srvinfra` para restaurações rápidas.
Entretanto, uma cópia somente no mesmo servidor não protege contra perda do
disco, comprometimento, exclusão acidental abrangente ou indisponibilidade total
do host. Por isso a governança mantém uma segunda cópia fora do servidor.

O destino e o custodiante externos estão definidos abaixo. A proteção foi
`Verificada` por transferência, checksum, descriptografia e restore isolado.

### 8.2 Cópia externa provisória no `t001521`

Na ausência de NAS, servidor de backup ou storage dedicado, o destino externo
provisório é o computador Windows `t001521`, no diretório:

```text
C:\Users\t001521\Backups\CalculaSalario
```

O fluxo será iniciado pelo PC, nunca por compartilhamento aberto no servidor:

1. gerar no `t001521` uma identidade exclusiva com `age-keygen`;
2. proteger a chave privada com ACL restrita ao usuário e mantê-la fora do Git e da pasta sincronizada;
3. instalar somente a chave pública no `srvinfra`;
4. o backup root-owned gera `pg_dump`, valida, calcula checksum e produz um arquivo `.backup.age` com `age`;
5. uma tarefa no `t001521` usa SCP para baixar o arquivo criptografado e seu checksum;
6. validar checksum após transferência e aplicar retenção local de 30 diários e 12 mensais;
7. executar periodicamente descriptografia e restore drill em ambiente isolado.

O contrato dos passos 4 a 6 está versionado em
`calcula-salario-backup`, `calcula-salario-export-backup` e
`copy-encrypted-backup.ps1`. A exportação cria uma área somente para o grupo
humano `nauter`, contendo exclusivamente o artefato `.age` e seu checksum; o
arquivo PostgreSQL em claro permanece em diretório `0700` pertencente a `root`.

A chave privada nunca fica no `srvinfra`. O servidor precisa apenas do recipient
público do `age`, que não permite descriptografar backups. Se o `t001521` estiver
desligado, o backup local no servidor é preservado e a cópia externa é retomada
na próxima execução. Para atender ao RPO externo de 24 horas, o PC precisa
executar a tarefa de cópia ao menos uma vez por dia. A primeira execução foi
comprovada; agendamento e retenção automática permanecem pendentes.

### 8.3 Restore

Restore é manual, destrutivo, autorizado e sempre precedido por backup
preventivo do estado atual. Deve ocorrer primeiro em ambiente isolado quando a
finalidade for drill. O processo para `app`, valida origem e checksum, restaura
o PostgreSQL, aplica a validação prevista e só então libera a aplicação.

O banco nunca é restaurado automaticamente durante deploy ou rollback de
imagem. Migrations incompatíveis exigem plano específico aprovado antes do
deploy.

### 8.4 Rollback de imagem

O rollback cria backup pré-rollback, valida a imagem anterior, altera a tag do
ambiente atomicamente, recria somente o necessário com Docker Compose e aguarda
healthcheck. Falha após troca de imagem tenta retornar à tag anterior, sem
restaurar automaticamente o PostgreSQL.

O Portainer não é requisito para backup, restore ou rollback.

## 9. Portainer e primeira implantação

O `srvinfra` possui Portainer, mas não existia stack ou volume do CalculaSalario
antes desta implantação. O projeto foi criado diretamente pelo Compose
root-owned; o Portainer não participa de deploy, backup, restore ou rollback.

Resultado da janela controlada:

1. inventário privilegiado confirmou ausência de nomes e volumes conflitantes;
2. porta `5181` foi confirmada livre;
3. diretórios, ambiente, scripts e permissões root-owned foram instalados;
4. imagem versionada foi construída no `srvinfra`;
5. volume PostgreSQL, `db` e `app` foram criados pelo Compose;
6. healthchecks, Alembic, login e troca da senha inicial foram validados;
7. backups local e criptografado externo foram validados;
8. restart preservou volume, login e saúde;
9. Release automatizada executou somente o contrato root-owned;
10. restore drill isolado foi concluído e removido sem tocar na produção.

A confirmação visual no Portainer permanece opcional e pendente; o inventário
do Docker Engine já prova os recursos efetivos e o Portainer não os controla.

O primeiro deploy automatizado deve ser uma versão PATCH pequena, sem migration
destrutiva e com rollback previamente ensaiado.

## 10. Padrão para novos projetos e ambientes

Antes de iniciar um projeto ou novo ambiente, registrar:

- proprietário funcional, responsável técnico e substituto;
- classificação dos dados pessoais e financeiros;
- portas, hosts, DNS, proxy e TLS;
- volumes, RPO, RTO, backups, retenção e custódia externa;
- imagem base, runtime e política de atualização;
- contrato de deploy, rollback e restore;
- usuários, grupos, sudoers e segregação de funções;
- workflows, ambientes GitHub, aprovadores e janela de mudança;
- observabilidade, alertas e retenção de logs.

Antes da primeira publicação, o projeto deve fornecer Dockerfile sem root,
Compose sem credenciais, healthchecks, scripts root-owned, runbook, testes de
persistência, restore drill e evidência de rollback.

## 11. Demandas e revisão

Nenhum item desta tabela pode ser marcado como `Verificado` sem evidência no
host ou teste reproduzível. A próxima revisão operacional foi definida para
`2026-09-10`; itens de segurança ainda pendentes devem ser reavaliados antes.

| Demanda | Estado | Dono | Risco | Dependências | Evidência esperada | Revalidar em |
|---|---|---|---|---|---|---|
| Validar host, porta 5181 e HTTP sem proxy | Verificado | Nauter Daguier | Alto | Acesso ao `srvinfra` | Inventário, login e healthcheck pelo IP | 2026-09-10 |
| Consolidar lint, formato, cobertura e auditoria no CI | Verificado | Nauter Daguier | Médio | Publicação da branch | Workflows verdes nos PRs #2 a #5 | 2026-09-10 |
| Incluir Bash e ShellCheck no CI | Verificado | Nauter Daguier | Médio | Publicação da branch | Gates verdes e validação reproduzível no host | 2026-09-10 |
| Implementar validação de Release, tag, `VERSION` e SHA | Verificado | Nauter Daguier | Alto | Primeira Release | Execuções `31425477416` e `31426661570` aprovadas | 2026-09-10 |
| Adaptar Compose para imagem versionada em produção | Verificado | Nauter Daguier | Alto | Bootstrap do host | Imagem, bind, volume e healthcheck observados | 2026-09-10 |
| Instalar runner dedicado | Verificado | Nauter Daguier | Alto | Token efêmero | Serviço, labels e job controlado aprovados | 2026-09-10 |
| Instalar deploy e sudoers root-owned | Verificado | Nauter Daguier | Crítico | Revisão de segurança | Permissões e testes negativos aprovados | 2026-09-10 |
| Implementar lock, backup e restore root-owned | Verificado | Nauter Daguier | Crítico | Paths e janela | Sucesso, checksum, restore e concorrência testados | 2026-09-10 |
| Fazer primeira implantação pelo Compose | Verificado | Nauter Daguier | Alto | Host preparado e porta livre | Persistência após restart e aceite funcional | 2026-09-10 |
| Testar idempotência e lock concorrente | Verificado | Nauter Daguier | Alto | Produção assistida | Logs locais e resultado da Release | 2026-09-10 |
| Testar healthcheck falho e conflito real de tag | Pendente | Nauter Daguier | Alto | Homologação descartável | Falhas simuladas sem impacto na produção | 2026-08-17 |
| Executar restore drill isolado | Verificado | Nauter Daguier | Crítico | Backup validado | Migration e usuário restaurados sem acesso à produção | 2026-09-10 |
| Executar rollback de imagem | Verificado | Nauter Daguier | Crítico | Imagens `1.1.0` e `1.1.1` saudáveis | Retorno à `1.1.0` e redeploy da `1.1.1` com healthcheck | 2026-09-10 |
| Criar backup criptografado no `t001521` | Verificado | Bernardo Garcia Marques | Crítico | `age`, chave e SCP | Checksum, descriptografia e restore comprovados | 2026-09-10 |
| Definir custódia e rotação de credenciais | Pendente | Nauter Daguier | Crítico | Responsáveis e cofre | Procedimento aprovado sem expor segredo | 2026-08-17 |
| Automatizar retenção de backups e logs | Pendente | Nauter Daguier | Alto | Capacidade e requisitos legais | Política e expurgo testado em alvos descartáveis | 2026-08-17 |
| Planejar atualização de Python e dependências | Pendente | Nauter Daguier | Médio | Política de suporte e auditoria | PR testado e plano periódico | 2026-09-10 |
| Migrar o cliente de testes de `httpx` para `httpx2` | Pendente | Nauter Daguier | Baixo | Compatibilidade FastAPI/Starlette | Suíte sem aviso de depreciação | 2026-09-10 |

## 12. Pendências posteriores à primeira implantação

Bootstrap, deploy, runner, backup, restore drill e rollback foram concluídos.
Permanecem:

1. definir cofre, rotação de credenciais e canal de incidentes;
2. automatizar retenção e agendamento da cópia externa;
3. criar homologação descartável para falhas de healthcheck e conflito de tag;
4. opcionalmente, criar `calcula-salario.centrasa.corp`, sem alterar o domínio raiz.

Essas pendências não invalidam a primeira implantação, mas não devem ser
promovidas para `Verificado` sem a evidência indicada na tabela.

## 13. Checklist de aceite

- [x] Branches e Pull Requests #2 a #5 identificados e integrados.
- [x] CI, lint, formato, Bash, ShellCheck, testes, cobertura e auditoria aprovados.
- [x] Releases `v1.1.0` e `v1.1.1` apontam para commits de `main` e coincidem com `VERSION` das tags.
- [x] Backup validado foi criado antes e depois das manutenções assistidas.
- [x] Imagem contém versão e SHA esperados.
- [x] Serviços `app` e `db` estão saudáveis, com porta e volume esperados.
- [x] Alembic está na revisão `ace8fb80912f`.
- [x] Login e senha alterada persistiram após restart; dados estruturais foram preservados.
- [x] Lock concorrente falhou antes de qualquer alteração.
- [x] Restore drill isolado foi testado e totalmente removido.
- [x] Rollback real de `1.1.1` para `1.1.0` e retomada da `1.1.1` foram testados.
- [x] Logs locais e do GitHub inspecionados sem segredos ou conteúdo de negócio.
- [x] Responsáveis, substituto, pendências e revisão em `2026-09-10` registrados.
- [x] Evidências registradas sem dados pessoais ou financeiros.

## Referências

- [Arquitetura](ARQUITETURA.md)
- [Docker e PostgreSQL](DOCKER.md)
- [Pipeline Docker](PIPELINE_DOCKER.md)
- [Manutenção](MANUTENCAO_APLICACAO.md)
- [Regras de negócio](REGRAS_NEGOCIO.md)
- [Validação técnica](VALIDACAO.md)
- `docker-compose.yml`
- `Dockerfile`
- `.github/workflows/ci.yml`
- `scripts/docker_db.py`
- `docker/entrypoint.sh`
