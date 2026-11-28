"""Fases léxica e sintática: texto .etl -> árvore Lark -> AST.

O Lark gera o lexer e o parser LALR(1) a partir de gramatica.lark. Um
Transformer converte a árvore de parsing (genérica) na AST própria (arvore.py).
"""

from __future__ import annotations

import json
from pathlib import Path

from lark import Lark, Token, Transformer, Tree, v_args
from lark.exceptions import UnexpectedCharacters, UnexpectedInput, UnexpectedToken, VisitError

from . import arvore
from .erros import ErroSintaxe

ARQUIVO_GRAMATICA = Path(__file__).resolve().parent.parent / "gramatica.lark"

_lark = Lark(
    ARQUIVO_GRAMATICA.read_text(encoding="utf-8"),
    parser="lalr",
    propagate_positions=True,
)

# Terminais que iniciam uma declaração: se o parser espera apenas um destes
# e encontrou o fim do arquivo, o programa está vazio.
_INICIO_DECLARACAO = {"FONTE", "TRANSFORMAR", "DESTINO"}


def _pos(item) -> dict:
    """Extrai linha/coluna de um Token ou de um nó com meta."""
    if isinstance(item, Token):
        return {"linha": item.line, "coluna": item.column}
    meta = getattr(item, "meta", item)
    if getattr(meta, "empty", True):
        return {}
    return {"linha": meta.line, "coluna": meta.column}


def decodificar_string(token: Token) -> str:
    """Decodifica uma STRING da DSL (aspas e escapes no padrão JSON)."""
    try:
        return json.loads(token)
    except json.JSONDecodeError as erro:
        raise ErroSintaxe(
            f"string inválida {token}: {erro.msg} (use escapes JSON, ex.: \\\" \\\\ \\n \\u00e9)",
            token.line,
            token.column,
        ) from None


@v_args(meta=True)
class ConstrutorArvore(Transformer):
    """Converte a árvore de parsing do Lark na AST (um método por regra)."""

    def programa(self, meta, filhos):
        return arvore.Programa(list(filhos), **_pos(meta))

    # Declarações
    def fonte(self, meta, filhos):
        nome, caminho, *colunas = filhos
        return arvore.Fonte(str(nome), decodificar_string(caminho), colunas, **_pos(meta))

    def decl_coluna(self, meta, filhos):
        nome, tipo = filhos
        return arvore.Coluna(str(nome), str(tipo), **_pos(meta))

    def transformacao(self, meta, filhos):
        nome, origem, *etapas = filhos
        return arvore.Transformacao(str(nome), str(origem), etapas, **_pos(meta))

    def destino(self, meta, filhos):
        relacao, caminho = filhos
        return arvore.Destino(str(relacao), decodificar_string(caminho), **_pos(meta))

    # Etapas
    def filtrar(self, meta, filhos):
        return arvore.Filtrar(filhos[0], **_pos(meta))

    def selecionar(self, meta, filhos):
        return arvore.Selecionar([str(nome) for nome in filhos], **_pos(meta))

    def converter(self, meta, filhos):
        coluna, tipo = filhos
        return arvore.Converter(str(coluna), str(tipo), **_pos(meta))

    def renomear(self, meta, filhos):
        antigo, novo = filhos
        return arvore.Renomear(str(antigo), str(novo), **_pos(meta))

    # Condições
    def ou(self, meta, filhos):
        return arvore.Ou(filhos[0], filhos[1], **_pos(meta))

    def e(self, meta, filhos):
        return arvore.E(filhos[0], filhos[1], **_pos(meta))

    def nao(self, meta, filhos):
        return arvore.Nao(filhos[0], **_pos(meta))

    def comparacao(self, meta, filhos):
        esquerda, operador, direita = filhos
        return arvore.Comparacao(esquerda, str(operador), direita, **_pos(meta))

    # Operandos
    def ref_coluna(self, meta, filhos):
        return arvore.ReferenciaColuna(str(filhos[0]), **_pos(filhos[0]))

    def literal_num(self, meta, filhos):
        return arvore.LiteralNumero(str(filhos[0]), **_pos(filhos[0]))

    def literal_txt(self, meta, filhos):
        return arvore.LiteralTexto(decodificar_string(filhos[0]), **_pos(filhos[0]))


def _descrever_esperado(nomes) -> str:
    """Traduz nomes internos de terminais do Lark para texto legível."""
    legiveis = []
    for nome in sorted(nomes):
        if nome == "$END":
            legiveis.append("fim do arquivo")
            continue
        padrao = _lark.get_terminal(nome).pattern
        if nome in ("NOME", "TIPO", "STRING", "NUMERO", "OP"):
            legiveis.append(nome.lower())
        else:
            legiveis.append(f'"{padrao.value}"')
    return ", ".join(legiveis)


def gerar_arvore_sintatica(texto: str) -> Tree:
    """Retorna a árvore de parsing do Lark (sem converter para AST)."""
    try:
        return _lark.parse(texto)
    except UnexpectedInput as erro:
        raise _erro_sintaxe(erro) from None


def analisar_sintaxe(texto: str) -> arvore.Programa:
    """Analisa o texto de um programa .etl e retorna sua AST."""
    arvore_lark = gerar_arvore_sintatica(texto)
    try:
        return ConstrutorArvore().transform(arvore_lark)
    except VisitError as erro:  # erro lançado dentro do Transformer
        if isinstance(erro.orig_exc, ErroSintaxe):
            raise erro.orig_exc from None
        raise


def _erro_sintaxe(erro: UnexpectedInput) -> ErroSintaxe:
    if isinstance(erro, UnexpectedCharacters):
        caractere = erro.char
        return ErroSintaxe(f"caractere inesperado {caractere!r}", erro.line, erro.column)

    if isinstance(erro, UnexpectedToken):
        esperado = _descrever_esperado(erro.expected)
        if erro.token.type == "$END":
            if set(erro.expected) <= _INICIO_DECLARACAO:
                return ErroSintaxe("programa vazio: declare ao menos uma fonte, transformação ou destino")
            return ErroSintaxe(f"fim de arquivo inesperado; esperado: {esperado}", erro.line, erro.column)
        return ErroSintaxe(f"símbolo inesperado {str(erro.token)!r}; esperado: {esperado}", erro.line, erro.column)

    return ErroSintaxe(str(erro), getattr(erro, "line", None), getattr(erro, "column", None))
