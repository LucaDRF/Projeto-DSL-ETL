"""Análise semântica: tabela de símbolos, esquemas e verificação de tipos.

Percorre as declarações na ordem do arquivo, mantendo uma tabela de símbolos
"nome da relação -> esquema". Cada etapa de uma transformação recebe o esquema
resultante da etapa anterior e produz um novo esquema. O resultado
(ProgramaAnalisado) registra os esquemas de entrada e saída de cada etapa,
para que o gerador SQL não precise repetir nenhuma regra semântica.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from . import arvore
from .erros import ErroSemantico

# Esquema: lista ordenada de pares (nome da coluna, tipo da DSL).
Esquema = tuple[tuple[str, str], ...]

# Palavras-chave da DSL não podem ser usadas como nomes de relações ou colunas.
PALAVRAS_RESERVADAS = frozenset(
    {"fonte", "csv", "transformar", "de", "destino",
     "filtrar", "selecionar", "converter", "renomear",
     "e", "ou", "nao", *arvore.TIPOS}
)

# Prefixo dos nomes internos gerados pelo compilador (CTEs).
PREFIXO_INTERNO = "__etl_"

NUMERICOS = frozenset({"inteiro", "decimal"})

# Conversões permitidas (além da identidade), como pares (origem, destino).
CONVERSOES = frozenset({
    ("inteiro", "decimal"), ("decimal", "inteiro"),
    ("texto", "inteiro"), ("inteiro", "texto"),
    ("texto", "decimal"), ("decimal", "texto"),
    ("texto", "data"), ("data", "texto"),
})


# ── Representação analisada ───────────────────────────────────


@dataclass
class EtapaAnalisada:
    etapa: arvore.Etapa
    entrada: Esquema
    saida: Esquema


@dataclass
class FonteAnalisada:
    fonte: arvore.Fonte
    esquema: Esquema


@dataclass
class TransformacaoAnalisada:
    transformacao: arvore.Transformacao
    etapas: list[EtapaAnalisada]

    @property
    def esquema(self) -> Esquema:
        return self.etapas[-1].saida


@dataclass
class DestinoAnalisado:
    destino: arvore.Destino


@dataclass
class ProgramaAnalisado:
    declaracoes: list[FonteAnalisada | TransformacaoAnalisada | DestinoAnalisado]
    # Tabela de símbolos final: relação -> esquema.
    relacoes: dict[str, Esquema]
    # Caminhos de fontes e destinos, normalizados (usado também pela CLI).
    caminhos_fontes: set[str]
    caminhos_destinos: set[str]


# ── Utilitários ───────────────────────────────────────────────


def normalizar_caminho(caminho: str) -> str:
    """Normalização lexical (sem acessar o disco) relativa ao diretório atual."""
    return os.path.normpath(os.path.abspath(caminho))


def _erro(mensagem: str, no: arvore.No) -> ErroSemantico:
    return ErroSemantico(mensagem, no.linha, no.coluna)


def _verificar_nome_reservado(nome: str, tipo_nome: str, no: arvore.No) -> None:
    if nome in PALAVRAS_RESERVADAS:
        raise _erro(f"'{nome}' é palavra reservada da DSL e não pode ser nome de {tipo_nome}", no)


# ── Analisador ────────────────────────────────────────────────


class Analisador:
    def __init__(self) -> None:
        self.relacoes: dict[str, Esquema] = {}  # tabela de símbolos
        self.caminhos_fontes: set[str] = set()
        self.caminhos_destinos: set[str] = set()

    def analisar(self, programa: arvore.Programa) -> ProgramaAnalisado:
        analisadas = []
        for declaracao in programa.declaracoes:
            if isinstance(declaracao, arvore.Fonte):
                analisadas.append(self._fonte(declaracao))
            elif isinstance(declaracao, arvore.Transformacao):
                analisadas.append(self._transformacao(declaracao))
            else:
                analisadas.append(self._destino(declaracao))
        return ProgramaAnalisado(analisadas, dict(self.relacoes), self.caminhos_fontes, self.caminhos_destinos)

    # Declarações ──────────────────────────────────────────────

    def _declarar_relacao(self, nome: str, no: arvore.No) -> None:
        _verificar_nome_reservado(nome, "relação", no)
        if nome.startswith(PREFIXO_INTERNO):
            raise _erro(f"nomes de relação não podem começar com '{PREFIXO_INTERNO}' (reservado ao compilador)", no)
        if nome in self.relacoes:
            raise _erro(f"relação '{nome}' já foi declarada", no)

    def _buscar_relacao(self, nome: str, no: arvore.No) -> Esquema:
        if nome not in self.relacoes:
            raise _erro(f"relação '{nome}' não foi declarada anteriormente", no)
        return self.relacoes[nome]

    def _fonte(self, fonte: arvore.Fonte) -> FonteAnalisada:
        self._declarar_relacao(fonte.nome, fonte)
        vistas = set()
        for coluna in fonte.colunas:
            _verificar_nome_reservado(coluna.nome, "coluna", coluna)
            if coluna.nome in vistas:
                raise _erro(f"coluna '{coluna.nome}' declarada mais de uma vez na fonte '{fonte.nome}'", coluna)
            vistas.add(coluna.nome)

        caminho = normalizar_caminho(fonte.caminho)
        if caminho in self.caminhos_destinos:
            raise _erro(f"o arquivo '{fonte.caminho}' já é usado como destino", fonte)
        self.caminhos_fontes.add(caminho)

        esquema = tuple((c.nome, c.tipo) for c in fonte.colunas)
        self.relacoes[fonte.nome] = esquema
        return FonteAnalisada(fonte, esquema)

    def _transformacao(self, transf: arvore.Transformacao) -> TransformacaoAnalisada:
        self._declarar_relacao(transf.nome, transf)
        if transf.origem == transf.nome:
            raise _erro(f"a transformação '{transf.nome}' não pode usar a si mesma como origem", transf)
        esquema = self._buscar_relacao(transf.origem, transf)

        etapas = []
        for etapa in transf.etapas:
            saida = self._etapa(etapa, esquema)
            etapas.append(EtapaAnalisada(etapa, entrada=esquema, saida=saida))
            esquema = saida  # a próxima etapa só enxerga o esquema resultante

        self.relacoes[transf.nome] = esquema
        return TransformacaoAnalisada(transf, etapas)

    def _destino(self, destino: arvore.Destino) -> DestinoAnalisado:
        self._buscar_relacao(destino.relacao, destino)
        caminho = normalizar_caminho(destino.caminho)
        if caminho in self.caminhos_fontes:
            raise _erro(f"o destino '{destino.caminho}' sobrescreveria um arquivo de fonte", destino)
        if caminho in self.caminhos_destinos:
            raise _erro(f"o caminho '{destino.caminho}' já é usado por outro destino", destino)
        self.caminhos_destinos.add(caminho)
        return DestinoAnalisado(destino)

    # Etapas: cada uma recebe um esquema e devolve o esquema resultante ─

    def _etapa(self, etapa: arvore.Etapa, esquema: Esquema) -> Esquema:
        if isinstance(etapa, arvore.Filtrar):
            self._condicao(etapa.condicao, dict(esquema))
            return esquema  # filtrar mantém o esquema

        if isinstance(etapa, arvore.Selecionar):
            tipos = dict(esquema)
            vistas = set()
            for nome in etapa.colunas:
                self._tipo_coluna(nome, tipos, etapa)
                if nome in vistas:
                    raise _erro(f"coluna '{nome}' selecionada mais de uma vez", etapa)
                vistas.add(nome)
            return tuple((nome, tipos[nome]) for nome in etapa.colunas)  # reduz e reordena

        if isinstance(etapa, arvore.Converter):
            origem = self._tipo_coluna(etapa.nome_coluna, dict(esquema), etapa)
            if origem != etapa.tipo and (origem, etapa.tipo) not in CONVERSOES:
                raise _erro(f"conversão de {origem} para {etapa.tipo} não é suportada "
                            f"(coluna '{etapa.nome_coluna}')", etapa)
            return tuple((n, etapa.tipo if n == etapa.nome_coluna else t) for n, t in esquema)

        if isinstance(etapa, arvore.Renomear):
            tipos = dict(esquema)
            self._tipo_coluna(etapa.antigo, tipos, etapa)
            _verificar_nome_reservado(etapa.novo, "coluna", etapa)
            if etapa.novo != etapa.antigo and etapa.novo in tipos:
                raise _erro(f"não é possível renomear '{etapa.antigo}' para '{etapa.novo}': "
                            f"a coluna '{etapa.novo}' já existe", etapa)
            return tuple((etapa.novo if n == etapa.antigo else n, t) for n, t in esquema)

        raise AssertionError(f"etapa desconhecida: {etapa!r}")

    def _tipo_coluna(self, nome: str, tipos: dict[str, str], no: arvore.No) -> str:
        if nome not in tipos:
            disponiveis = ", ".join(tipos)
            raise _erro(f"coluna '{nome}' não existe neste ponto da transformação "
                        f"(colunas disponíveis: {disponiveis})", no)
        return tipos[nome]

    # Condições e expressões ──────────────────────────────────

    def _condicao(self, condicao: arvore.Condicao, tipos: dict[str, str]) -> None:
        """Verifica uma condição booleana (e/ou/nao combinam condições)."""
        if isinstance(condicao, (arvore.E, arvore.Ou)):
            self._condicao(condicao.esquerda, tipos)
            self._condicao(condicao.direita, tipos)
        elif isinstance(condicao, arvore.Nao):
            self._condicao(condicao.operando, tipos)
        else:
            self._comparacao(condicao, tipos)

    def _comparacao(self, comp: arvore.Comparacao, tipos: dict[str, str]) -> None:
        esquerda = self._tipo_operando(comp.esquerda, tipos)
        direita = self._tipo_operando(comp.direita, tipos)
        compativeis = esquerda == direita or {esquerda, direita} <= NUMERICOS
        if not compativeis:
            raise _erro(f"comparação incompatível: {esquerda} {comp.operador} {direita}", comp)

    def _tipo_operando(self, operando: arvore.Operando, tipos: dict[str, str]) -> str:
        if isinstance(operando, arvore.ReferenciaColuna):
            return self._tipo_coluna(operando.nome, tipos, operando)
        if isinstance(operando, arvore.LiteralNumero):
            return operando.tipo
        return "texto"


def analisar(programa: arvore.Programa) -> ProgramaAnalisado:
    """Valida o programa e calcula os esquemas de cada relação e etapa."""
    return Analisador().analisar(programa)
