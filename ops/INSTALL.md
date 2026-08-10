# Instalação da infraestrutura de produção

Estes comandos são executados por Nauter Daguier em terminal próprio. Senhas e
tokens são digitados somente nos prompts locais e nunca enviados ao chat ou ao
Git.

## Pré-inspeção

```bash
ssh nauter@192.168.100.15
hostname
df -h /
sudo docker ps --format '{{.Names}}|{{.Image}}|{{.Ports}}'
sudo docker volume ls --format '{{.Name}}'
sudo ss -ltnp
```

Confirmar que não existem recursos `calcula-salario`, que a porta 5181 está
livre e que nenhum comando proposto contém `down -v`, `volume rm` ou remoção de
dados.

## Bootstrap

Depois do merge em `main`:

```bash
git clone --branch main --single-branch https://github.com/Dg300503/CalculaSalario.git /tmp/calcula-salario-bootstrap
cd /tmp/calcula-salario-bootstrap
sudo bash ops/install.sh
```

O instalador exibe a senha inicial do administrador uma única vez. Guarde-a em
local seguro e troque-a no primeiro login.

## Primeiro deploy manual

Depois da publicação da tag estável `v1.1.0`:

```bash
git ls-remote https://github.com/Dg300503/CalculaSalario.git refs/tags/v1.1.0
sudo /usr/local/sbin/calcula-salario-deploy 1.1.0 <SHA_COMPLETO_DA_TAG>
curl --fail http://192.168.100.15:5181/api/health
```

## Runner de produção

No GitHub, abra `Settings > Actions > Runners > New self-hosted runner` e copie
o token temporário de registro. Em seguida:

```bash
cd /tmp/calcula-salario-bootstrap
sudo bash ops/install-runner.sh
```

Cole o token apenas no prompt. O instalador verifica o pacote oficial pelo
SHA-256, registra as labels e instala o serviço systemd. O runner não pertence
ao grupo `docker` e seu sudoers permite somente `calcula-salario-deploy`.

## Aceite

```bash
sudo docker compose \
  --env-file /etc/calcula-salario/calcula-salario.env \
  -f /opt/calcula-salario/src/compose.production.yaml ps
curl --fail http://192.168.100.15:5181/api/health
sudo /usr/local/sbin/calcula-salario-backup
sudo systemctl list-units --type=service | grep actions.runner
```

Do `t001521`, validar `http://192.168.100.15:5181`, efetuar login, trocar a
senha inicial e confirmar persistência após restart assistido.

## Cópia externa criptografada

Depois de instalar `age`, cadastrar somente o destinatário público em
`/etc/calcula-salario/backup-recipient.txt` e gerar um backup, execute no
PowerShell do `t001521`:

```powershell
.\ops\copy-encrypted-backup.ps1
```

O comando solicita `sudo` no próprio terminal, valida o checksum antes e depois
do SCP e copia somente `.backup.age` e seu checksum para
`C:\Users\t001521\Backups\CalculaSalario`. O backup PostgreSQL em claro continua
restrito a `root` no servidor. A exportação não remove arquivos nem aplica
retenção automaticamente.
