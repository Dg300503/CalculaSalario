# Histórico de versões

## 1.1.0

- Docker Compose com serviços separados para aplicação e PostgreSQL 17.
- Volume persistente do PostgreSQL e healthchecks da aplicação e do banco.
- Imagem executada como usuário sem privilégios.
- Inicialização com espera do banco, migrações Alembic e seed idempotente.
- Migração inicial versionada de todo o esquema relacional.
- Configuração PostgreSQL segura por componentes `DB_*` e suporte a `DATABASE_URL`.
- Pool de conexões, timeout, reciclagem e `pool_pre-ping` configuráveis.
- Validação de credenciais e segredos para ambiente de produção.
- Gerador de `.env` com senhas aleatórias.
- Remoção da senha administrativa padrão do código de execução.
- Backup e restauração do PostgreSQL por Docker Compose.
- CI com testes, validação de migrações e integração Docker/PostgreSQL.
- Planilha real removida do código público e substituída por fixture sintética.
- Healthcheck passa a verificar a conexão com o banco.

## 1.0.0

- Aplicação web completa para o escopo da planilha original.
- CRUDs de funcionários, DSR, regras de HE, tabelas fiscais, parâmetros e usuários.
- Motor de cálculo com HE por faixas, DSR, INSS progressivo, IRRF e redução de 2026.
- Versionamento por vigência e bloqueio de cadastros usados por folhas fechadas.
- Fechamento idempotente, reabertura administrativa e snapshots de cálculo.
- Autenticação, perfis, CSRF e auditoria.
- API JSON, relatórios Excel e importador de planilhas.
- Scripts de inicialização local, backup, documentação e testes automatizados.
