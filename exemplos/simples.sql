-- Gerado pelo compilador DSL ETL. Execute a partir do diretório do projeto:
-- caminhos relativos são resolvidos a partir do diretório de trabalho atual.

-- linha 3: fonte pedidos
CREATE TABLE "pedidos" AS
SELECT * FROM read_csv('exemplos/dados/pedidos.csv',
    header = true, delim = ',', dateformat = '%Y-%m-%d',
    columns = {'id': 'INTEGER', 'nome': 'VARCHAR', 'valor': 'DOUBLE'});

-- linha 5: transformar pedidos_acima_de_10 de pedidos
CREATE TABLE "pedidos_acima_de_10" AS
WITH "__etl_1" AS (
    SELECT * FROM "pedidos"
    WHERE ("valor" > 10)
)
SELECT * FROM "__etl_1";

-- linha 9: destino pedidos_acima_de_10
COPY "pedidos_acima_de_10" TO 'exemplos/saida/simples.csv' (FORMAT CSV, HEADER TRUE);
