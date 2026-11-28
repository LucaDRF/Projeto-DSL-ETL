-- Gerado pelo compilador DSL ETL. Execute a partir do diretório do projeto:
-- caminhos relativos são resolvidos a partir do diretório de trabalho atual.

-- linha 3: fonte pedidos
CREATE TABLE "pedidos" AS
SELECT * FROM read_csv('exemplos/dados/pedidos.csv',
    header = true, delim = ',', dateformat = '%Y-%m-%d',
    columns = {'id': 'INTEGER', 'nome': 'VARCHAR', 'valor': 'DOUBLE'});

-- linha 5: transformar pedidos_limpos de pedidos
CREATE TABLE "pedidos_limpos" AS
WITH "__etl_1" AS (
    SELECT * FROM "pedidos"
    WHERE (("valor" > 10) AND ("nome" <> ''))
), "__etl_2" AS (
    SELECT * FROM "__etl_1"
    WHERE ((NOT ("valor" > 1000)) OR ("id" = 1))
), "__etl_3" AS (
    SELECT "id", "nome", "valor" AS "valor_pedido" FROM "__etl_2"
)
SELECT * FROM "__etl_3";

-- linha 11: destino pedidos_limpos
COPY "pedidos_limpos" TO 'exemplos/saida/composto.csv' (FORMAT CSV, HEADER TRUE);
