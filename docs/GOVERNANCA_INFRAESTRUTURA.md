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
| Aplicação Python 3.12, FastAPI e Uvicorn | Versionado | `Dockerfile`, `requirements.txt` e `app/`. |
| Compose com `app`, `db` e volume `postgres_data` | Versionado | `docker-compose.yml`. |
| PostgreSQL 17 sem porta publicada | Versionado | Serviço `db` no Compose. |
| Healthchecks da aplicação e do banco | Versionado | `Dockerfile` e `docker-compose.yml`. |
| Container da aplicação sem privilégio root | Versionado | Usuário `app`, UID 10001, no `Dockerfile`. |
| Migrations Alembic no entrypoint | Versionado | `docker/entrypoint.sh` e `migrations/`. |
| Testes e integração PostgreSQL no CI | Verificado | PR #2, execução GitHub Actions `31421145978`, aprovada em Python 3.12 com PostgreSQL. |
| Backup e restore PostgreSQL manuais | Versionado | `scripts/docker_db.py`. |
| Formatação, cobertura e auditoria de dependências no CI | Verificado | PR #2, execução GitHub Actions `31421145978`, aprovada. |
| Validação Bash e ShellCheck | Verificado | PR #2 e validação reproduzível executada no `srvinfra`. |
| Compose de produção com imagem versionada | Versionado | `compose.production.yaml` renderizado no `srvinfra` sem iniciar serviços. |
| Workflow de Release SemVer | Versionado | `.github/workflows/release.yml`; falta publicar e executar a primeira Release. |
| Runner dedicado de produção | Versionado | Instalador e contrato definidos; falta registro e serviço no host. |
| Deploy, backup, restore e rollback root-owned | Versionado | Scripts em `ops/`; falta instalar e testar como root no host. |
| Destino `srvinfra` em `192.168.100.15` | Verificado | Hostname e endereço confirmados por sessão SSH em 2026-08-10. |
| Portainer no host, sem stack do CalculaSalario | Pendente | Porta 9443 observada e ausência da stack informada pelo responsável; falta inspeção via Docker com `sudo`. |
| Restore drill, rollback e testes de falha | Pendente | Exigem ambiente isolado e evidência operacional. |
| Exportação de backup criptografado | Versionado | Scripts root-owned e PowerShell copiam somente `.backup.age` com checksum; falta instalar e executar. |
| Backup criptografado fora do host | Pendente | Destino e custódia definidos no `t001521`; falta instalar `age`, transferir, descriptografar e testar restauração isolada. |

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

### 2.3 Evidências do `srvinfra` em 2026-08-10

Inspeção SSH somente leitura:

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

Este fluxo está `Pendente`; o comando acima é um contrato proposto, não uma
capacidade atualmente instalada.

## 6. Contrato proposto do host

Os valores abaixo precisam ser aprovados e observados no host antes de passarem
de `Pendente` para `Verificado`.

| Recurso | Padrão proposto | Estado |
|---|---|---|
| Host | `srvinfra` (`192.168.100.15`) | Verificado |
| Clone | `/opt/calcula-salario/src` | Pendente — ausente no host |
| Compose | `/opt/calcula-salario/src/docker-compose.yml` | Pendente — ausente no host |
| Serviços | `app` e `db` | Versionado |
| Imagem da aplicação | `calcula-salario:<versão>` | Versionado |
| Volume lógico | `postgres_data:/var/lib/postgresql/data` | Versionado |
| Nome real do volume | Derivado de `COMPOSE_PROJECT_NAME`; confirmar no host | Pendente |
| Ambiente | `/etc/calcula-salario/calcula-salario.env`, modo `0600` | Pendente — ausente no host |
| Backups locais | `/var/backups/calcula-salario` | Pendente — ausente no host |
| Estado de deploys | `/var/lib/calcula-salario/deployments` | Pendente — ausente no host |
| Lock global | `/run/lock/calcula-salario-maintenance.lock` | Versionado |
| Log local | `/var/log/calcula-salario-deploy.log` | Pendente — ausente no host |
| Bind e porta | `192.168.100.15:5181` | Verificado — porta livre |
| URL por IP | `http://192.168.100.15:5181` | Pendente de deploy e teste |
| URL por nome opcional | `http://calcula-salario.centrasa.corp:5181` | Pendente de novo registro DNS, sem bloquear o deploy |
| Proxy e TLS iniciais | Sem proxy; HTTP; `HTTPS_ONLY=false` | Versionado |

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

O Compose de produção deverá usar `image: calcula-salario:${CALCULA_SALARIO_IMAGE_TAG}`
e não `build:` durante a troca. A adaptação do Compose atual para esse contrato
ainda está `Pendente` e deve manter um caminho de desenvolvimento separado ou
um arquivo override explícito.

## 7. Runner e segurança

Padrão proposto para o runner:

- usuário `github-runner-calcula-salario`;
- serviço systemd dedicado;
- labels `self-hosted`, `linux`, `x64` e `calcula-salario-prod`;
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

O runner, serviço e sudoers estão `Pendentes` e exigem sessão administrativa.

## 8. Lock, backup, restore e rollback

Backup, deploy, restore e rollback compartilharão um lock global não bloqueante.
Chamadas manuais adquirem o lock; chamadas internas herdam o lock. Uma segunda
manutenção simultânea falha antes de alterar imagem, ambiente ou dados.

### 8.1 Backup

O repositório possui backup lógico em formato custom do `pg_dump`, mas o script
atual não para a aplicação. Portanto ele é `Versionado` como backup online e
não deve ser descrito como backup frio.

O procedimento root-owned de produção deverá:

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

O destino e o custodiante externos estão definidos abaixo. A proteção permanece
`Pendente` até a primeira cópia ser transferida, descriptografada e restaurada
com sucesso em ambiente isolado.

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
executar a tarefa de cópia ao menos uma vez por dia. Este fluxo permanece
`Pendente` até comprovar geração, transferência, descriptografia e restore.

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

O `srvinfra` possui Portainer, mas ainda não existe stack do CalculaSalario.
Portanto não há migração nem volume preexistente deste projeto a remover. A
primeira implantação será criada diretamente pelo Compose root-owned e apenas
observada no Portainer.

Em uma janela controlada:

1. confirmar no host que não existem containers, projeto Compose ou volume com nomes conflitantes;
2. confirmar que `5181` está livre;
3. instalar diretórios, ambiente, scripts e permissões root-owned;
4. construir a imagem versionada no `srvinfra`;
5. criar o volume PostgreSQL e subir `db` e `app` pelo Compose;
6. validar healthchecks, Alembic, login e troca da senha inicial;
7. criar e validar o primeiro backup;
8. reiniciar os serviços e comprovar persistência;
9. confirmar que o Portainer observa a stack sem controlá-la;
10. executar restore drill em ambiente isolado antes de habilitar releases automáticas.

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

## 11. Demandas atuais não concluídas

Nenhum item desta tabela pode ser marcado como `Verificado` sem evidência no
host ou teste reproduzível. Donos e datas devem ser preenchidos pelos
responsáveis, não inferidos pela automação.

| Demanda | Estado | Dono | Risco | Dependências | Evidência esperada | Revalidar em |
|---|---|---|---|---|---|---|
| Validar host, porta 5181 e HTTP sem proxy | Pendente | Nauter Daguier | Alto | Acesso ao `srvinfra` | Inventário e healthcheck pela URL por IP | A definir |
| Consolidar lint, formato, cobertura e auditoria no CI | Verificado | Nauter Daguier | Médio | Publicação da branch | Workflow verde no PR #2, execução `31421145978` | A definir |
| Incluir Bash e ShellCheck no CI | Verificado | Nauter Daguier | Médio | Publicação da branch | Gates verdes no PR #2 e validação reproduzível no host | A definir |
| Implementar validação de Release, tag, `VERSION` e SHA | Versionado | Nauter Daguier | Alto | Primeira Release | Releases válidas e inválidas testadas | A definir |
| Adaptar Compose para imagem versionada em produção | Versionado | Nauter Daguier | Alto | Bootstrap do host | Compose renderizado e deploy de teste | A definir |
| Instalar runner dedicado | Pendente | Nauter Daguier | Alto | Host, GitHub Environment e token efêmero | Serviço, labels e job controlado | A definir |
| Instalar deploy e sudoers root-owned | Pendente | Nauter Daguier | Crítico | Revisão de segurança | Permissões, validações e testes negativos | A definir |
| Implementar lock, backup, restore e rollback root-owned | Pendente | Nauter Daguier | Crítico | Paths, retenção e janela | Testes de sucesso, falha e concorrência | A definir |
| Fazer primeira implantação pelo Compose e observar no Portainer | Pendente | Nauter Daguier | Alto | Host preparado e porta livre | Persistência após restart e aceite | A definir |
| Testar idempotência, healthcheck falho e conflito de tag | Pendente | Nauter Daguier | Alto | Ambiente de homologação | Logs locais e resultados registrados | A definir |
| Executar restore drill e rollback de imagem | Pendente | Nauter Daguier | Crítico | Backup validado e homologação | Relatório com RPO/RTO medidos | A definir |
| Criar backup criptografado no `t001521` | Pendente | Bernardo Garcia Marques | Crítico | `age`, chave, SCP e retenção | Restauração comprovada da cópia externa | A definir |
| Definir custódia e rotação de credenciais | Pendente | Nauter Daguier | Crítico | Responsáveis e cofre | Procedimento aprovado sem expor segredo | A definir |
| Definir retenção de backups e logs | Pendente | Nauter Daguier | Alto | Capacidade e requisitos legais | Política e expurgo testado | A definir |
| Planejar atualização de Python e dependências | Pendente | Nauter Daguier | Médio | Política de suporte e auditoria | PR testado e plano periódico | A definir |
| Migrar o cliente de testes de `httpx` para `httpx2` | Pendente | Nauter Daguier | Baixo | Compatibilidade FastAPI/Starlette | Suíte sem aviso de depreciação | A definir |

## 12. Informações necessárias antes da implementação

Os pontos abaixo ainda precisam ser confirmados durante a preparação para
executar a governança de produção sem suposições arriscadas:

1. sessão administrativa com `sudo` para inventariar Docker/Portainer e executar o bootstrap;
2. janela de mudança e canal de comunicação de incidentes;
3. instalação do `age` no `srvinfra` e no `t001521`, seguida da geração local da chave;
4. ambiente disponível para restore drill e simulações de falha;
5. opcionalmente, criação do registro A `calcula-salario.centrasa.corp`.

Até essas respostas existirem, é possível evoluir e testar CI e scripts em
ambiente isolado, mas não instalar runner ou sudoers nem executar deploy de
produção.

## 13. Checklist de aceite

- [x] Branch e Pull Request identificados: PR #2 integrado em `main`.
- [x] CI, lint, formato, Bash, ShellCheck, testes, cobertura e auditoria aprovados na execução `31421145978`.
- [ ] Release estável aponta para commit de `main` e coincide com `VERSION`.
- [ ] Backup validado foi criado antes da troca.
- [ ] Imagem contém versão e SHA esperados.
- [ ] Serviços `app` e `db` estão saudáveis, com porta e volume esperados.
- [ ] Alembic está na revisão esperada.
- [ ] Login, funcionários, folhas, regras, auditoria e relatórios persistem após restart.
- [ ] Falha simulada preserva backup e volume.
- [ ] Lock concorrente falha antes de qualquer alteração.
- [ ] Rollback de imagem e restore drill foram testados.
- [ ] Logs locais e do GitHub não expõem conteúdo operacional ou segredos.
- [ ] Responsável, substituto, pendências e próxima revisão estão registrados.
- [ ] Evidências foram anexadas sem dados pessoais ou financeiros.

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
