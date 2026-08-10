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
| Testes e integração PostgreSQL no CI | Versionado | `.github/workflows/ci.yml`. |
| Backup e restore PostgreSQL manuais | Versionado | `scripts/docker_db.py`. |
| Formatação, cobertura e auditoria de dependências no CI | Pendente | Gates ainda não existem no workflow. |
| Validação Bash e ShellCheck | Pendente | O entrypoint existe, mas o CI ainda não executa esses gates. |
| Workflow de Release SemVer | Pendente | Não existe workflow de produção no repositório. |
| Runner dedicado de produção | Pendente | Exige decisão e sessão administrativa no host. |
| Deploy, backup, restore e rollback root-owned | Pendente | Scripts e regras sudoers ainda não existem. |
| Estado real do host e do Portainer | Pendente | Exige inspeção administrativa no ambiente-alvo. |
| Restore drill, rollback e testes de falha | Pendente | Exigem ambiente isolado e evidência operacional. |
| Backup criptografado fora do host | Pendente | Destino, custódia, retenção e restauração precisam ser definidos. |

## 3. Acesso SSH e administração

O acesso humano deve usar chave SSH individual a partir de máquina autorizada.
Nunca registrar chave privada, senha ou token neste documento, no repositório ou
em logs de automação.

O endereço, usuário e porta SSH do host de produção ainda estão `Pendentes`.
Depois de aprovados, o acesso seguirá este formato, sem incluir credenciais:

```bash
ssh <usuario-individual>@<host-producao>
```

Para acessar uma porta publicada apenas em loopback:

```bash
ssh -L <porta-local>:127.0.0.1:<porta-remota> <usuario-individual>@<host-producao>
```

O usuário humano pode usar `sudo` interativo durante bootstrap e manutenção
autorizada. O runner não reutiliza a conta humana e não recebe sudo genérico.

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
| Clone | `/opt/calcula-salario/src` | Pendente |
| Compose | `/opt/calcula-salario/src/docker-compose.yml` | Pendente |
| Serviços | `app` e `db` | Versionado |
| Imagem da aplicação | `calcula-salario:<versão>` | Pendente |
| Volume lógico | `postgres_data:/var/lib/postgresql/data` | Versionado |
| Nome real do volume | Derivado de `COMPOSE_PROJECT_NAME`; confirmar no host | Pendente |
| Ambiente | `/etc/calcula-salario/calcula-salario.env`, modo `0600` | Pendente |
| Backups locais | `/var/backups/calcula-salario` | Pendente |
| Estado de deploys | `/var/lib/calcula-salario/deployments` | Pendente |
| Lock global | `/run/lock/calcula-salario-maintenance.lock` | Pendente |
| Log local | `/var/log/calcula-salario-deploy.log` | Pendente |
| Porta e bind IP | Definir conforme rede e proxy | Pendente |

O arquivo persistente de ambiente conterá segredos e configuração operacional,
ficará fora do clone, pertencerá a `root` e terá modo `0600`. O deploy deverá
alterar somente a variável da imagem, usando arquivo temporário no mesmo
filesystem, modo `0600`, `fsync` quando aplicável e rename atômico.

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

### 8.2 Restore

Restore é manual, destrutivo, autorizado e sempre precedido por backup
preventivo do estado atual. Deve ocorrer primeiro em ambiente isolado quando a
finalidade for drill. O processo para `app`, valida origem e checksum, restaura
o PostgreSQL, aplica a validação prevista e só então libera a aplicação.

O banco nunca é restaurado automaticamente durante deploy ou rollback de
imagem. Migrations incompatíveis exigem plano específico aprovado antes do
deploy.

### 8.3 Rollback de imagem

O rollback cria backup pré-rollback, valida a imagem anterior, altera a tag do
ambiente atomicamente, recria somente o necessário com Docker Compose e aguarda
healthcheck. Falha após troca de imagem tenta retornar à tag anterior, sem
restaurar automaticamente o PostgreSQL.

O Portainer não é requisito para backup, restore ou rollback.

## 9. Transição do Portainer

Esta seção só se aplica se a stack real estiver atualmente sob controle do
Portainer. O estado ainda precisa ser confirmado.

Em uma única janela controlada:

1. inspecionar projeto Compose, imagens, portas, bind IP, proxy, serviços e volume real;
2. identificar o commit, a versão e as migrations em execução;
3. executar e validar backup controlado;
4. criar o ambiente persistente com os valores observados, sem registrá-los em logs;
5. parar e remover somente os containers/stack, preservando o volume PostgreSQL;
6. subir a mesma versão pelo Compose root-owned;
7. validar healthchecks, login, funcionários, folhas, tabelas fiscais, auditoria e relatórios;
8. reiniciar os serviços e comprovar persistência;
9. confirmar observação no Portainer;
10. habilitar releases automatizadas somente após aceite formal.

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
| Definir host, rede, porta, proxy e TLS | Pendente | A definir | Alto | Infraestrutura e segurança | Inventário aprovado e teste de acesso | A definir |
| Consolidar lint, formato, cobertura e auditoria no CI | Pendente | A definir | Médio | Escolha das ferramentas e limiar | Workflow verde em PR | A definir |
| Incluir Bash e ShellCheck no CI | Pendente | A definir | Médio | ShellCheck no runner hospedado | Workflow rejeita script inválido | A definir |
| Implementar validação de Release, tag, `VERSION` e SHA | Pendente | A definir | Alto | Política SemVer | Releases válidas e inválidas testadas | A definir |
| Adaptar Compose para imagem versionada em produção | Pendente | A definir | Alto | Contrato do host | Compose renderizado sem build e deploy de teste | A definir |
| Instalar runner dedicado | Pendente | A definir | Alto | Host, GitHub Environment e token efêmero | Serviço, labels e job controlado | A definir |
| Instalar deploy e sudoers root-owned | Pendente | A definir | Crítico | Revisão de segurança | Permissões, validações e testes negativos | A definir |
| Implementar lock, backup, restore e rollback root-owned | Pendente | A definir | Crítico | Paths, retenção e janela | Testes de sucesso, falha e concorrência | A definir |
| Migrar controle do Portainer para Compose | Pendente | A definir | Alto | Confirmar estado atual | Persistência após restart e aceite | A definir |
| Testar idempotência, healthcheck falho e conflito de tag | Pendente | A definir | Alto | Ambiente de homologação | Logs locais e resultados registrados | A definir |
| Executar restore drill e rollback de imagem | Pendente | A definir | Crítico | Backup validado e homologação | Relatório com RPO/RTO medidos | A definir |
| Criar backup criptografado fora do host | Pendente | A definir | Crítico | Destino, chave e retenção | Restauração comprovada da cópia externa | A definir |
| Definir custódia e rotação de credenciais | Pendente | A definir | Crítico | Responsáveis e cofre | Procedimento aprovado sem expor segredo | A definir |
| Definir retenção de backups e logs | Pendente | A definir | Alto | Capacidade e requisitos legais | Política e expurgo testado | A definir |
| Planejar atualização de Python e dependências | Pendente | A definir | Médio | Política de suporte e auditoria | PR testado e plano periódico | A definir |

## 12. Informações necessárias antes da implementação

As decisões abaixo precisam ser fornecidas ou aprovadas para executar a
governança de produção sem suposições arriscadas:

1. hostname/IP do ambiente, usuário SSH humano e política de acesso;
2. confirmação de que o alvo é o `srvinfra` e do estado atual no Portainer;
3. caminhos definitivos do clone, ambiente, backups, estado e logs;
4. porta, bind IP, DNS, proxy reverso, certificado e política TLS;
5. nome real do projeto Compose e do volume PostgreSQL existente;
6. estratégia de imagem: build exclusivamente no host ou registry aprovado;
7. proprietários funcional e técnico, substituto e aprovadores de produção;
8. janela de mudança e canal de comunicação de incidentes;
9. RPO, RTO, retenção local, destino externo e responsável pelas chaves de backup;
10. ambiente disponível para restore drill e simulações de falha;
11. ferramentas aprovadas para lint, formato, cobertura e auditoria Python;
12. limiar mínimo de cobertura e política de atualização de dependências.

Até essas respostas existirem, é possível evoluir e testar CI e scripts em
ambiente isolado, mas não instalar runner, sudoers nem executar migração do
Portainer ou deploy de produção.

## 13. Checklist de aceite

- [ ] Branch e Pull Request identificados.
- [ ] CI, lint, formato, Bash, ShellCheck, testes, cobertura e auditoria aprovados.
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
