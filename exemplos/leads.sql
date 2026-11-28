-- Gerado pelo compilador DSL ETL. Execute a partir do diretório do projeto:
-- caminhos relativos são resolvidos a partir do diretório de trabalho atual.

-- linha 4: fonte leads
CREATE TABLE "leads" AS
SELECT * FROM read_csv('exemplos/dados/leads.csv',
    header = true, delim = ',', dateformat = '%Y-%m-%d',
    columns = {'id': 'INTEGER', 'nome': 'VARCHAR', 'email': 'VARCHAR', 'origem': 'VARCHAR', 'pontuacao': 'VARCHAR', 'cadastro': 'DATE'});

-- linha 13: fonte campanhas
CREATE TABLE "campanhas" AS
SELECT * FROM read_csv('exemplos/dados/campanhas.csv',
    header = true, delim = ',', dateformat = '%Y-%m-%d',
    columns = {'codigo': 'VARCHAR', 'canal': 'VARCHAR', 'orcamento': 'DOUBLE'});

-- linha 20: transformar leads_validos de leads
CREATE TABLE "leads_validos" AS
WITH "__etl_1" AS (
    SELECT * FROM "leads"
    WHERE (("email" <> '') AND (NOT ("origem" = 'teste')))
), "__etl_2" AS (
    SELECT "id", "nome", "email", "origem", CAST("pontuacao" AS INTEGER) AS "pontuacao", "cadastro" FROM "__etl_1"
), "__etl_3" AS (
    SELECT "id", "nome", "email", "origem", "pontuacao", "cadastro" AS "data_cadastro" FROM "__etl_2"
)
SELECT * FROM "__etl_3";

-- linha 27: transformar leads_quentes de leads_validos
CREATE TABLE "leads_quentes" AS
WITH "__etl_4" AS (
    SELECT * FROM "leads_validos"
    WHERE (("pontuacao" >= 70) OR ("origem" = 'indicacao'))
), "__etl_5" AS (
    SELECT "id", "nome", "email", "pontuacao", "data_cadastro" FROM "__etl_4"
)
SELECT * FROM "__etl_5";

-- linha 32: transformar campanhas_ativas de campanhas
CREATE TABLE "campanhas_ativas" AS
WITH "__etl_6" AS (
    SELECT * FROM "campanhas"
    WHERE ("orcamento" > 0)
), "__etl_7" AS (
    SELECT "canal", "orcamento" FROM "__etl_6"
)
SELECT * FROM "__etl_7";

-- linha 37: destino leads_quentes
COPY "leads_quentes" TO 'exemplos/saida/leads_quentes.csv' (FORMAT CSV, HEADER TRUE);

-- linha 38: destino campanhas_ativas
COPY "campanhas_ativas" TO 'exemplos/saida/campanhas_ativas.csv' (FORMAT CSV, HEADER TRUE);
