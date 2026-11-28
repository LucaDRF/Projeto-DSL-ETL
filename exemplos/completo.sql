-- Gerado pelo compilador DSL ETL. Execute a partir do diretório do projeto:
-- caminhos relativos são resolvidos a partir do diretório de trabalho atual.

-- linha 3: fonte pedidos
CREATE TABLE "pedidos" AS
SELECT * FROM read_csv('exemplos/dados/pedidos.csv',
    header = true, delim = ',', dateformat = '%Y-%m-%d',
    columns = {'id': 'INTEGER', 'nome': 'VARCHAR', 'valor': 'DOUBLE'});

-- linha 9: transformar pedidos_final de pedidos
CREATE TABLE "pedidos_final" AS
WITH "__etl_1" AS (
    SELECT * FROM "pedidos"
    WHERE ("valor" > 10)
), "__etl_2" AS (
    SELECT "id", "valor" FROM "__etl_1"
), "__etl_3" AS (
    SELECT "id", CAST("valor" AS INTEGER) AS "valor" FROM "__etl_2"
), "__etl_4" AS (
    SELECT "id", "valor" AS "valor_inteiro" FROM "__etl_3"
)
SELECT * FROM "__etl_4";

-- linha 16: destino pedidos_final
COPY "pedidos_final" TO 'exemplos/saida/completo.csv' (FORMAT CSV, HEADER TRUE);
