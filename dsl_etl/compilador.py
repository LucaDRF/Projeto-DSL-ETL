"""Ponto de entrada do compilador: encadeia as fases.

    texto .etl --analisar_sintaxe--> AST --analisar--> ProgramaAnalisado --gerar_sql--> SQL

A compilação não abre arquivos de dados nem conexões com o DuckDB.
"""

from __future__ import annotations

from .gerador import gerar_sql
from .sintatico import analisar_sintaxe
from .semantico import analisar


def compilar(texto: str) -> str:
    """Compila o texto de um programa .etl para um script SQL (DuckDB)."""
    programa = analisar_sintaxe(texto)  # análise léxica e sintática
    analisado = analisar(programa)  # análise semântica
    return gerar_sql(analisado)  # geração de código
