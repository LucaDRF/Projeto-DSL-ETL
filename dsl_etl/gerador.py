"""Geração de código: ProgramaAnalisado -> SQL (dialeto DuckDB).

Mapeamento:
    fonte        -> CREATE TABLE ... AS SELECT * FROM read_csv(...)
    transformar  -> CREATE TABLE ... AS WITH <uma CTE por etapa> SELECT ...
    destino      -> COPY ... TO ... (FORMAT CSV, HEADER TRUE)

Segurança: todo texto vindo do programa passa por sql_identificador ou
sql_string; tipos e operadores vêm de dicionários fechados; números vêm de
tokens já validados pela gramática. O texto bruto do programa nunca é copiado.
"""

from __future__ import annotations

from . import arvore
from .semantico import (
    PREFIXO_INTERNO,
    DestinoAnalisado,
    EtapaAnalisada,
    FonteAnalisada,
    ProgramaAnalisado,
    TransformacaoAnalisada,
)

TIPOS_SQL = {"inteiro": "INTEGER", "decimal": "DOUBLE", "texto": "VARCHAR", "data": "DATE"}
OPERADORES_SQL = {"==": "=", "!=": "<>", ">": ">", "<": "<", ">=": ">=", "<=": "<="}

RECUO = "    "


# ── Helpers de escape ─────────────────────────────────────────


def sql_identificador(nome: str) -> str:
    """Identificador SQL entre aspas duplas (aspas internas são duplicadas)."""
    return '"' + nome.replace('"', '""') + '"'


def sql_string(valor: str) -> str:
    """Literal de texto SQL entre aspas simples (apóstrofos são duplicados)."""
    return "'" + valor.replace("'", "''") + "'"


# ── Expressões ────────────────────────────────────────────────


def gerar_expressao(no: arvore.Condicao | arvore.Operando) -> str:
    """Converte uma condição da AST em SQL, com parênteses explícitos."""
    if isinstance(no, arvore.Comparacao):
        operador = OPERADORES_SQL[no.operador]
        return f"({gerar_expressao(no.esquerda)} {operador} {gerar_expressao(no.direita)})"
    if isinstance(no, arvore.E):
        return f"({gerar_expressao(no.esquerda)} AND {gerar_expressao(no.direita)})"
    if isinstance(no, arvore.Ou):
        return f"({gerar_expressao(no.esquerda)} OR {gerar_expressao(no.direita)})"
    if isinstance(no, arvore.Nao):
        return f"(NOT {gerar_expressao(no.operando)})"
    if isinstance(no, arvore.ReferenciaColuna):
        return sql_identificador(no.nome)
    if isinstance(no, arvore.LiteralNumero):
        return no.texto  # já validado pelo token NUMERO
    if isinstance(no, arvore.LiteralTexto):
        return sql_string(no.valor)
    raise AssertionError(f"nó de expressão desconhecido: {no!r}")


# ── Declarações ───────────────────────────────────────────────


def gerar_fonte(item: FonteAnalisada) -> str:
    fonte = item.fonte
    colunas = ", ".join(f"{sql_string(nome)}: {sql_string(TIPOS_SQL[tipo])}" for nome, tipo in item.esquema)
    return (
        f"CREATE TABLE {sql_identificador(fonte.nome)} AS\n"
        f"SELECT * FROM read_csv({sql_string(fonte.caminho)},\n"
        f"{RECUO}header = true, delim = ',', dateformat = '%Y-%m-%d',\n"
        f"{RECUO}columns = {{{colunas}}});"
    )


def gerar_etapa(item: EtapaAnalisada, origem: str) -> str:
    """SELECT de uma etapa, lendo da relação (ou CTE) 'origem'."""
    etapa = item.etapa
    de = f"FROM {sql_identificador(origem)}"

    if isinstance(etapa, arvore.Filtrar):
        return f"SELECT * {de}\n{RECUO}WHERE {gerar_expressao(etapa.condicao)}"

    if isinstance(etapa, arvore.Selecionar):
        colunas = [sql_identificador(nome) for nome in etapa.colunas]

    elif isinstance(etapa, arvore.Converter):
        # Projeção explícita de todas as colunas, na ordem atual.
        colunas = []
        for nome, _tipo in item.entrada:
            coluna = sql_identificador(nome)
            if nome == etapa.nome_coluna:
                coluna = f"CAST({coluna} AS {TIPOS_SQL[etapa.tipo]}) AS {coluna}"
            colunas.append(coluna)

    elif isinstance(etapa, arvore.Renomear):
        colunas = []
        for nome, _tipo in item.entrada:
            coluna = sql_identificador(nome)
            if nome == etapa.antigo and etapa.novo != etapa.antigo:
                coluna = f"{coluna} AS {sql_identificador(etapa.novo)}"
            colunas.append(coluna)

    else:
        raise AssertionError(f"etapa desconhecida: {etapa!r}")

    return f"SELECT {', '.join(colunas)} {de}"


def gerar_transformacao(item: TransformacaoAnalisada, contador: list[int]) -> str:
    """Uma CTE por etapa, na ordem exata do programa.

    'contador' é compartilhado entre transformações para que os nomes
    internos (__etl_1, __etl_2, ...) sejam únicos em todo o arquivo SQL.
    """
    transf = item.transformacao
    ctes = []
    origem = transf.origem
    for etapa in item.etapas:
        contador[0] += 1
        nome_cte = f"{PREFIXO_INTERNO}{contador[0]}"
        corpo = gerar_etapa(etapa, origem)
        ctes.append(f"{sql_identificador(nome_cte)} AS (\n{RECUO}{corpo}\n)")
        origem = nome_cte

    return (
        f"CREATE TABLE {sql_identificador(transf.nome)} AS\n"
        f"WITH {', '.join(ctes)}\n"
        f"SELECT * FROM {sql_identificador(origem)};"
    )


def gerar_destino(item: DestinoAnalisado) -> str:
    destino = item.destino
    return (
        f"COPY {sql_identificador(destino.relacao)} TO {sql_string(destino.caminho)} "
        f"(FORMAT CSV, HEADER TRUE);"
    )


def _comentario_origem(no: arvore.No, descricao: str) -> str:
    return f"-- linha {no.linha}: {descricao}"


def gerar_sql(programa: ProgramaAnalisado) -> str:
    """Gera o script SQL completo, uma instrução por declaração."""
    contador = [0]
    blocos = ["-- Gerado pelo compilador DSL ETL. Execute a partir do diretório do projeto:",
              "-- caminhos relativos são resolvidos a partir do diretório de trabalho atual."]
    for item in programa.declaracoes:
        if isinstance(item, FonteAnalisada):
            comentario = _comentario_origem(item.fonte, f"fonte {item.fonte.nome}")
            sql = gerar_fonte(item)
        elif isinstance(item, TransformacaoAnalisada):
            t = item.transformacao
            comentario = _comentario_origem(t, f"transformar {t.nome} de {t.origem}")
            sql = gerar_transformacao(item, contador)
        else:
            comentario = _comentario_origem(item.destino, f"destino {item.destino.relacao}")
            sql = gerar_destino(item)
        blocos.append(f"\n{comentario}\n{sql}")
    return "\n".join(blocos) + "\n"
