"""AST (árvore sintática abstrata) da DSL.

A árvore de parsing do Lark reflete a gramática (inclusive tokens e regras
auxiliares). A AST abaixo guarda apenas o significado do programa, em
dataclasses simples, e é a entrada da análise semântica e da geração de código.
Cada nó registra linha e coluna de origem para mensagens de erro.
"""

from __future__ import annotations

from dataclasses import dataclass, field

# Tipos da DSL (lista fechada, garantida pelo token TIPO da gramática).
TIPOS = ("inteiro", "decimal", "texto", "data")

# Operadores de comparação da DSL (lista fechada, garantida pelo token OP).
OPERADORES = ("==", "!=", ">", "<", ">=", "<=")


@dataclass
class No:
    """Base de todos os nós: posição no código-fonte (não entra na comparação)."""

    linha: int | None = field(default=None, kw_only=True, compare=False, repr=False)
    coluna: int | None = field(default=None, kw_only=True, compare=False, repr=False)


# ── Expressões (condições de filtrar) ─────────────────────────


@dataclass
class ReferenciaColuna(No):
    nome: str


@dataclass
class LiteralNumero(No):
    texto: str  # texto original do token, ex.: "-10" ou "3.5"

    @property
    def tipo(self) -> str:
        return "decimal" if "." in self.texto else "inteiro"


@dataclass
class LiteralTexto(No):
    valor: str  # valor já decodificado (sem aspas, escapes resolvidos)


Operando = ReferenciaColuna | LiteralNumero | LiteralTexto


@dataclass
class Comparacao(No):
    esquerda: Operando
    operador: str
    direita: Operando


@dataclass
class E(No):
    esquerda: "Condicao"
    direita: "Condicao"


@dataclass
class Ou(No):
    esquerda: "Condicao"
    direita: "Condicao"


@dataclass
class Nao(No):
    operando: "Condicao"


Condicao = Comparacao | E | Ou | Nao


# ── Etapas de uma transformação ───────────────────────────────


@dataclass
class Filtrar(No):
    condicao: Condicao


@dataclass
class Selecionar(No):
    colunas: list[str]


@dataclass
class Converter(No):
    nome_coluna: str
    tipo: str


@dataclass
class Renomear(No):
    antigo: str
    novo: str


Etapa = Filtrar | Selecionar | Converter | Renomear


# ── Declarações ───────────────────────────────────────────────


@dataclass
class Coluna(No):
    nome: str
    tipo: str


@dataclass
class Fonte(No):
    nome: str
    caminho: str
    colunas: list[Coluna]


@dataclass
class Transformacao(No):
    nome: str
    origem: str
    etapas: list[Etapa]


@dataclass
class Destino(No):
    relacao: str
    caminho: str


Declaracao = Fonte | Transformacao | Destino


@dataclass
class Programa(No):
    declaracoes: list[Declaracao]


def formatar_arvore(no, nivel: int = 0) -> str:
    """Representação indentada da AST, usada pela opção --ast da CLI."""
    recuo = "  " * nivel
    if isinstance(no, list):
        return "\n".join(formatar_arvore(item, nivel) for item in no)
    if not isinstance(no, No):
        return f"{recuo}{no!r}"

    nome = type(no).__name__
    simples, filhos = [], []
    for campo, valor in vars(no).items():
        if campo in ("linha", "coluna"):
            continue
        eh_lista_de_nos = isinstance(valor, list) and any(isinstance(v, No) for v in valor)
        if isinstance(valor, No) or eh_lista_de_nos:
            filhos.append((campo, valor))
        else:
            simples.append(f"{campo}={valor!r}")

    linhas = [f"{recuo}{nome}({', '.join(simples)})"]
    for campo, valor in filhos:
        linhas.append(f"{recuo}  {campo}:")
        linhas.append(formatar_arvore(valor, nivel + 2))
    return "\n".join(linhas)
