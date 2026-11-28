"""CLI do compilador DSL ETL.

Uso:
    python main.py programa.etl --compile [-o saida.sql] [--ast]
    python main.py programa.etl --run     [-o saida.sql] [--ast]

Caminhos relativos (do programa e dentro do programa) são resolvidos a
partir do diretório de trabalho atual.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dsl_etl.arvore import formatar_arvore
from dsl_etl.gerador import gerar_sql
from dsl_etl.erros import ErroDSL, ErroLeitura
from dsl_etl.executor import executar
from dsl_etl.sintatico import analisar_sintaxe, gerar_arvore_sintatica
from dsl_etl.semantico import DestinoAnalisado, analisar, normalizar_caminho


def ler_argumentos(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Compila programas da DSL ETL (.etl) para SQL do DuckDB.",
    )
    parser.add_argument("programa", help="arquivo .etl (UTF-8)")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--compile", action="store_true", help="apenas gera o arquivo .sql")
    modo.add_argument("--run", action="store_true", help="gera o .sql e o executa no DuckDB")
    parser.add_argument("-o", "--output", help="arquivo SQL de saída (padrão: programa com extensão .sql)")
    parser.add_argument("--ast", action="store_true", help="imprime a árvore de parsing e a AST (didático)")
    args = parser.parse_args(argv)
    if not (args.compile or args.run):
        parser.error("informe exatamente um modo: --compile ou --run")
    return args


def ler_programa(caminho: Path) -> str:
    try:
        return caminho.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ErroLeitura(f"arquivo '{caminho}' não encontrado") from None
    except UnicodeDecodeError:
        raise ErroLeitura(f"arquivo '{caminho}' não está em UTF-8") from None
    except OSError as erro:
        raise ErroLeitura(f"não foi possível ler '{caminho}': {erro.strerror}") from None


def gravar_sql(caminho: Path, sql: str) -> None:
    try:
        caminho.write_text(sql, encoding="utf-8")
    except OSError as erro:
        raise ErroLeitura(f"não foi possível gravar '{caminho}': {erro.strerror}") from None


def principal(argv: list[str] | None = None) -> int:
    args = ler_argumentos(argv)
    entrada = Path(args.programa)
    saida = Path(args.output) if args.output else entrada.with_suffix(".sql")

    try:
        texto = ler_programa(entrada)

        # Fases do compilador, uma a uma.
        programa = analisar_sintaxe(texto)  # 1. léxica + sintática -> AST
        if args.ast:
            print("== Árvore de parsing (Lark) ==")
            print(gerar_arvore_sintatica(texto).pretty())
            print("== AST ==")
            print(formatar_arvore(programa))
            print()
        analisado = analisar(programa)  # 2. semântica
        sql = gerar_sql(analisado)  # 3. geração de código

        # O arquivo SQL não pode sobrescrever o programa nem os CSVs declarados.
        protegidos = {normalizar_caminho(str(entrada))} | analisado.caminhos_fontes | analisado.caminhos_destinos
        if normalizar_caminho(str(saida)) in protegidos:
            raise ErroLeitura(f"a saída '{saida}' iria sobrescrever o programa ou um CSV declarado; use -o")

        gravar_sql(saida, sql)
        print(f"SQL gerado em {saida}")

        if args.run:
            executar(sql)  # 4. (opcional) execução no DuckDB
            for item in analisado.declaracoes:
                if isinstance(item, DestinoAnalisado):
                    print(f"CSV exportado: {item.destino.caminho}")
    except ErroDSL as erro:
        print(erro, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(principal())
