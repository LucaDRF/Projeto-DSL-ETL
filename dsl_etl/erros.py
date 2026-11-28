"""Erros do compilador, um tipo para cada fase.

Todos herdam de ErroDSL, o que permite à CLI tratá-los de forma uniforme
(mensagem em português, sem traceback) e diferenciar a fase em que ocorreram.
"""

from __future__ import annotations


class ErroDSL(Exception):
    """Erro esperado do compilador, com posição opcional no código-fonte."""

    fase = "erro"

    def __init__(self, mensagem: str, linha: int | None = None, coluna: int | None = None):
        self.mensagem = mensagem
        self.linha = linha
        self.coluna = coluna
        super().__init__(str(self))

    def __str__(self) -> str:
        if self.linha is not None:
            return f"{self.fase} (linha {self.linha}, coluna {self.coluna}): {self.mensagem}"
        return f"{self.fase}: {self.mensagem}"


class ErroLeitura(ErroDSL):
    """Falha ao ler ou gravar arquivos (programa .etl ou saída .sql)."""

    fase = "Erro de leitura"


class ErroSintaxe(ErroDSL):
    """Falha das análises léxica ou sintática (programa malformado)."""

    fase = "Erro de sintaxe"


class ErroSemantico(ErroDSL):
    """Programa bem formado, mas sem significado válido (tipos, nomes, esquemas)."""

    fase = "Erro semântico"


class ErroExecucao(ErroDSL):
    """Falha do DuckDB ao executar o SQL gerado (CSV inválido, CAST inválido...)."""

    fase = "Erro de execução (DuckDB)"
