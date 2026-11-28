"""Execução opcional do SQL gerado no DuckDB.

Fica separada do compilador de propósito: o compilador só produz texto SQL;
quem processa os dados é o DuckDB.
"""

from __future__ import annotations

import duckdb

from .erros import ErroExecucao


def executar(sql: str) -> None:
    """Executa o script em uma conexão DuckDB nova, em memória.

    As tabelas existem só durante a execução; os CSVs exportados pelos
    destinos permanecem no disco. Caminhos relativos são resolvidos a
    partir do diretório de trabalho atual.
    """
    conexao = duckdb.connect(":memory:")
    try:
        conexao.execute(sql)
    except duckdb.Error as erro:
        raise ErroExecucao(str(erro).strip()) from None
    finally:
        conexao.close()
