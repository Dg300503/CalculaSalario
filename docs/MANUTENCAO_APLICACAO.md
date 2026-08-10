# Manutenção da Aplicação CalculaSalario

## 1. Objetivo

Este documento organiza as rotinas de manutenção preventiva, corretiva e evolutiva do **CalculaSalario**.

A aplicação manipula folha de pagamento, portanto qualquer alteração em cálculo, faixas fiscais, regras de horas extras ou banco de dados deve ser tratada como mudança sensível. Alterar regra tributária sem teste é uma forma particularmente eficiente de transformar uma segunda-feira comum em incidente financeiro.

---

## 2. Stack que deve ser considerada na manutenção

- Python 3.12
- FastAPI
- Uvicorn
- SQLAlchemy 2
- Jinja2
- HTML5 / CSS3 / JavaScript
- OpenPyXL
- SQLite para desenvolvimento local simples
- PostgreSQL recomendado para Docker/produção
- Docker e Docker Compose
- Pytest para testes automatizados

---

## 3. Áreas principais do sistema

### `app/main.py`

Entrada principal da aplicação FastAPI e configuração global.

### `app/database.py`

Configuração do SQLAlchemy, engine, sessões e inicialização do banco.

### `app/models.py`

Modelos persistidos no banco de dados.

### `app/calculations.py`

Motor das regras financeiras e trabalhistas da folha.

Mudanças aqui devem obrigatoriamente ser acompanhadas de testes, pois afetam pagamento líquido, INSS, IRRF, horas extras, DSR e descontos.

### `app/security.py`

Autenticação, autorização, hashing de senha, proteção de sessão e recursos relacionados à segurança.

### `app/web.py` e `app/routes/`

Rotas e operações web/CRUD.

### `app/templates/`

Templates Jinja2 da interface.

### `app/static/`

CSS, JavaScript e demais arquivos estáticos.

### `app/exports.py`

Geração de arquivos e relatórios Excel.

### `app/seed.py`

Carga inicial de tabelas e dados padrão.

### `tests/`

Testes automatizados do sistema.

---

## 4. Rotina antes de qualquer manutenção

Antes de alterar produção:

1. Identifique a versão atualmente executada.
2. Faça backup do banco.
3. Confirme que o repositório local está atualizado.
4. Crie uma branch específica.
5. Reproduza o problema ou requisito em ambiente de desenvolvimento.
6. Adicione ou ajuste testes antes de publicar.

Exemplo:

```bash
git checkout main
git pull origin main
git checkout -b feature/nome-da-alteracao
```

Para correções:

```bash
git checkout -b fix/descricao-do-problema
```

---

## 5. Testes obrigatórios

Execute:

```bash
python -m pytest
```

As seguintes áreas devem possuir cobertura de regressão:

- valor da hora;
- horas extras comuns;
- sábado;
- domingo;
- DSR;
- INSS progressivo;
- teto do INSS;
- IRRF;
- desconto simplificado;
- dependentes;
- redução do IRRF;
- salário líquido;
- descontos adicionais;
- adiantamento;
- fechamento e reabertura de folha;
- permissões de usuários;
- importação e exportação Excel.

Uma mudança de regra de negócio sem teste correspondente não deve ir para produção.

---

## 6. Manutenção das tabelas fiscais

### INSS

Quando uma nova tabela for publicada:

1. Não altere uma versão antiga já utilizada por folhas fechadas.
2. Cadastre uma nova versão com nova data de vigência.
3. Informe todas as faixas, alíquotas e limites.
4. Teste valores imediatamente antes e depois de cada limite.
5. Teste o teto de contribuição.
6. Recalcule somente folhas em rascunho cuja competência pertença à nova vigência.

### IRRF

Ao atualizar IRRF:

1. Cadastre a nova vigência.
2. Atualize faixas, alíquotas e parcelas a deduzir.
3. Atualize dedução por dependente quando aplicável.
4. Atualize desconto simplificado quando aplicável.
5. Atualize regras de redução do imposto quando houver mudança legal.
6. Teste transições entre faixas.

### Fontes

Os valores devem sempre ser validados em fontes oficiais, preferencialmente:

- Receita Federal;
- INSS / Ministério da Previdência;
- legislação publicada no Portal da Legislação/Planalto;
- normas e convenções coletivas aplicáveis à empresa.

Registre a URL da fonte e a data da atualização na documentação ou no cadastro de versão.

---

## 7. Manutenção das regras de horas extras

Nunca edite retroativamente uma regra utilizada em folha fechada.

Quando houver mudança de percentual:

1. crie uma nova versão da regra;
2. defina sua vigência;
3. mantenha a versão anterior preservada;
4. valide cálculos unitários;
5. valide DSR associado;
6. teste uma folha completa antes do deploy.

Exemplos de regras atualmente modeladas:

- HE comum 60%;
- HE comum 65%;
- HE comum 85%;
- sábado;
- domingo.

---

## 8. Manutenção do DSR

O calendário de DSR deve ser revisado mensalmente por competência.

Verifique:

- quantidade de dias úteis;
- domingos;
- feriados nacionais;
- feriados estaduais;
- feriados municipais quando aplicáveis;
- convenções coletivas que alterem o tratamento.

O DSR não deve ser calculado com uma contagem genérica fixa para todos os meses.

---

## 9. Banco de dados

### Produção

Utilize PostgreSQL.

### Desenvolvimento

SQLite pode continuar disponível para execução simples e testes locais, desde que isso não esconda diferenças de comportamento relevantes para PostgreSQL.

### Alterações de schema

Evite depender indefinidamente de `Base.metadata.create_all()` para evolução de banco.

Adote **Alembic** antes de mudanças frequentes de schema.

Fluxo esperado depois da adoção:

```bash
alembic revision --autogenerate -m "descricao"
alembic upgrade head
```

Nunca aplique migration destrutiva em produção sem backup e teste de restauração.

---

## 10. Backup

### Frequência recomendada

Para uma aplicação de folha:

- backup diário automático;
- backup adicional antes de cada deploy;
- backup adicional antes de migration;
- retenção de múltiplos pontos históricos.

### Backup PostgreSQL

```bash
docker compose exec -T db pg_dump \
  -U calcula_salario \
  -d calcula_salario \
  -Fc > backups/calcula_salario_$(date +%Y%m%d_%H%M%S).dump
```

### Teste de backup

Backup que nunca foi restaurado é apenas um arquivo com autoestima elevada.

Periodicamente restaure uma cópia em ambiente separado e confirme:

- usuários;
- funcionários;
- folhas fechadas;
- tabelas fiscais;
- regras de HE;
- auditoria;
- relatórios.

---

## 11. Atualização das dependências Python

Revise periodicamente:

```bash
pip list --outdated
```

Não atualize todas as dependências de uma vez em produção.

Fluxo recomendado:

1. atualizar uma biblioteca ou grupo relacionado;
2. executar testes;
3. construir a imagem Docker;
4. testar aplicação;
5. revisar changelog da dependência;
6. publicar por Pull Request.

Atenção especial a atualizações de:

- FastAPI;
- Starlette;
- SQLAlchemy;
- Uvicorn;
- Jinja2;
- OpenPyXL;
- psycopg;
- bibliotecas de segurança.

---

## 12. Segurança

Verifique periodicamente:

- `SECRET_KEY` não versionada;
- senha inicial do administrador alterada;
- usuários inativos desabilitados;
- privilégios administrativos mínimos;
- HTTPS ativo em produção;
- cookies seguros quando HTTPS estiver habilitado;
- logs sem senhas ou dados sensíveis;
- `.env` incluído no `.gitignore`;
- imagem Docker executando com usuário não-root;
- PostgreSQL não exposto publicamente sem necessidade.

Se uma chave ou senha entrar acidentalmente no Git, simplesmente removê-la no próximo commit não basta. A credencial deve ser considerada comprometida e substituída.

---

## 13. Logs e diagnóstico

### Ver logs da aplicação

```bash
docker compose logs -f app
```

### Últimas linhas

```bash
docker compose logs --tail=200 app
```

### Banco

```bash
docker compose logs --tail=200 db
```

### Estado dos serviços

```bash
docker compose ps
```

### Healthcheck

```bash
curl http://localhost:8000/api/health
```

Ao investigar erro, registre:

- horário;
- usuário afetado;
- competência;
- funcionário, quando aplicável;
- operação executada;
- mensagem de erro;
- logs relacionados;
- versão do sistema.

Não copie senhas, tokens ou dados pessoais desnecessários para issues públicas.

---

## 14. Atualização em produção

Antes:

```bash
docker compose ps
```

Faça backup.

Depois atualize:

```bash
git pull origin main
docker compose build --pull
docker compose up -d
```

Quando houver migrations:

```bash
docker compose run --rm app alembic upgrade head
```

Depois valide:

```bash
docker compose ps
docker compose logs --tail=200 app
curl http://localhost:8000/api/health
```

Execute também um teste funcional manual:

1. login;
2. consultar funcionário;
3. abrir uma folha em rascunho;
4. recalcular um caso conhecido;
5. conferir INSS, IRRF, HE e DSR;
6. gerar um relatório de teste.

---

## 15. Rollback

Se a atualização falhar:

1. pare a aplicação;
2. retorne ao commit/tag anterior;
3. restaure o banco se houve alteração incompatível de schema ou dados;
4. reconstrua os containers;
5. valide o healthcheck.

Exemplo de retorno de código:

```bash
git checkout <tag-ou-commit-estavel>
docker compose build
docker compose up -d
```

Se houve migration, o plano de rollback deve ser definido **antes** do deploy.

---

## 16. Manutenção dos usuários

Periodicamente:

- desative contas que não são mais utilizadas;
- revise administradores;
- confirme que existe ao menos um administrador válido;
- não compartilhe conta administrativa;
- prefira contas individuais para auditoria adequada.

---

## 17. Auditoria

Preserve registros de:

- criação e alteração de cadastros;
- atualização das tabelas fiscais;
- cálculos;
- fechamento de folha;
- reabertura;
- exclusões;
- alterações de usuários e permissões.

Eventos de auditoria não devem ser apagados como parte de uma limpeza comum do banco.

---

## 18. Manutenção dos relatórios Excel

Após mudanças em `app/exports.py`:

1. gere um relatório consolidado;
2. abra o arquivo em Excel ou LibreOffice;
3. valide datas;
4. valide moeda;
5. valide fórmulas e totais;
6. confira nomes e competência;
7. compare com dados exibidos no sistema.

Para importadores, teste também arquivos incompletos e linhas inválidas para evitar gravação parcial.

---

## 19. Checklist mensal

- [ ] Conferir publicação de novas regras INSS/IRRF.
- [ ] Conferir calendário e DSR da nova competência.
- [ ] Confirmar feriados relevantes.
- [ ] Validar backup recente.
- [ ] Revisar espaço do volume Docker.
- [ ] Verificar logs de erro.
- [ ] Revisar usuários ativos.
- [ ] Executar suíte de testes na versão atual.
- [ ] Conferir atualizações de segurança das dependências.

---

## 20. Checklist antes de fechar uma competência

- [ ] Tabelas fiscais corretas para a competência/data de pagamento.
- [ ] Calendário DSR conferido.
- [ ] Salários e jornadas conferidos.
- [ ] Horas extras lançadas.
- [ ] Descontos lançados.
- [ ] Dependentes atualizados.
- [ ] Adiantamentos conferidos.
- [ ] Cálculos revisados por amostragem.
- [ ] Backup realizado.
- [ ] Somente então fechar a folha.

---

## 21. Melhorias recomendadas

### Prioridade alta

1. PostgreSQL no Compose de produção.
2. Alembic para migrations.
3. CI com Pytest no GitHub Actions.
4. Backup automático.
5. HTTPS por proxy reverso.

### Prioridade média

6. testes de integração usando PostgreSQL real;
7. observabilidade e métricas;
8. política de retenção de auditoria;
9. gerenciamento seguro de secrets;
10. release tags e changelog automatizado.

### Evolução funcional

- férias;
- 13º salário;
- FGTS;
- rescisão;
- empréstimo consignado;
- integrações contábeis;
- integrações com eSocial, após levantamento legal e técnico específico.

---

## 22. Regra de ouro da manutenção

Para qualquer alteração que possa mudar um valor pago a um funcionário:

```text
regra documentada
+ teste automatizado
+ caso numérico validado
+ backup
+ revisão
= mudança apta a produção
```

Sem esse conjunto, a alteração deve permanecer em desenvolvimento.
