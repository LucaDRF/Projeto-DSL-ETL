"""Compilador da DSL ETL: programas .etl -> SQL (dialeto DuckDB).

Fases (uma por módulo):
    sintatico.py   análise léxica e sintática (Lark LALR) e construção da AST
    semantico.py   análise semântica (tabela de símbolos e esquemas)
    gerador.py     geração de código SQL
    executor.py    execução opcional do SQL no DuckDB (fora do compilador)

O main.py, na raiz do projeto, chama as fases em sequência.
"""
