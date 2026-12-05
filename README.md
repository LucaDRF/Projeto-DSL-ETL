# DSL ETL: compilador de pipelines de dados para SQL

**Disciplina:** Compiladores
**Professor:** Luís Carlos
**Equipe:** Luca de Roldão e Felipe Ramos

Este compilador, escrito em Python, traduz uma linguagem simples em português
para comandos SQL. No arquivo `.etl`, você indica qual planilha CSV quer usar e
quais são as colunas e os tipos dela. A partir disso, o compilador gera o SQL
que cria uma tabela com essas colunas e carrega nela os dados do CSV.

Os comandos de tratamento escritos no `.etl` (filtrar linhas, selecionar
colunas, converter tipos e renomear colunas) também viram comandos SQL, na
mesma ordem em que foram escritos. Por fim, o resultado pode ser exportado para
um novo arquivo CSV.

O compilador só gera o SQL. Quem executa esse SQL é o
[DuckDB](https://duckdb.org), um banco de dados que roda dentro do próprio
programa, sem precisar de servidor.

---

## Sumário

1. [Motivação: o código repetitivo](#1-motivação-o-código-repetitivo)
2. [Instalação](#2-instalação)
3. [Passo a passo: executando os exemplos](#3-passo-a-passo-executando-os-exemplos)
4. [A linguagem](#4-a-linguagem)
5. [Arquitetura do compilador](#5-arquitetura-do-compilador)
6. [Análise semântica e sistema de tipos](#6-análise-semântica-e-sistema-de-tipos)
7. [Geração de código](#7-geração-de-código)
8. [CLI e mensagens de erro](#8-cli-e-mensagens-de-erro)

---

## 1. Motivação: o código repetitivo

A atividade pede uma linguagem que facilite alguma tarefa tediosa do
estágio ou do trabalho. Escolhemos as **rotinas de importação e tratamento de
dados tabulares**, como a importação de leads a partir de planilhas CSV: ler o
arquivo com os tipos certos, descartar linhas inválidas, escolher colunas,
converter tipos, renomear campos e exportar o resultado.

Escrito à mão, cada passo vira uma consulta SQL que repete a lista de colunas,
os casts e as aliases, com aspas em todo lugar. Uma mudança simples, como
renomear uma coluna, obriga a reescrever a projeção inteira. Compare:

**Na DSL (`exemplos/completo.etl`):**

```text
fonte pedidos = csv "exemplos/dados/pedidos.csv" {
    id: inteiro,
    nome: texto,
    valor: decimal
}

transformar pedidos_final de pedidos {
    filtrar(valor > 10)
    selecionar([id, valor])
    converter(valor, inteiro)
    renomear(valor -> valor_inteiro)
}

destino pedidos_final = csv "exemplos/saida/completo.csv"
```

**SQL equivalente, que o compilador gera (`exemplos/completo.sql`):**

```sql
CREATE TABLE "pedidos" AS
SELECT * FROM read_csv('exemplos/dados/pedidos.csv',
    header = true, delim = ',', dateformat = '%Y-%m-%d',
    columns = {'id': 'INTEGER', 'nome': 'VARCHAR', 'valor': 'DOUBLE'});

CREATE TABLE "pedidos_final" AS
WITH "__etl_1" AS (
    SELECT * FROM "pedidos"
    WHERE ("valor" > 10)
), "__etl_2" AS (
    SELECT "id", "valor" FROM "__etl_1"
), "__etl_3" AS (
    SELECT "id", CAST("valor" AS INTEGER) AS "valor" FROM "__etl_2"
), "__etl_4" AS (
    SELECT "id", "valor" AS "valor_inteiro" FROM "__etl_3"
)
SELECT * FROM "__etl_4";

COPY "pedidos_final" TO 'exemplos/saida/completo.csv' (FORMAT CSV, HEADER TRUE);
```

Na DSL, cada operação ocupa uma linha e menciona só o que muda. Nomes
intermediários, projeções explícitas, casts, aspas e escapes ficam por conta
do compilador. Além disso, o compilador **verifica o programa antes de
executá-lo**: uma coluna removida, um tipo incompatível ou um destino que
sobrescreveria a entrada são detectados em tempo de compilação, com linha e
coluna.

---

## 2. Instalação

Requisitos: **Python 3.10 ou superior**. Dependências de execução: `lark` e
`duckdb`.

Escolha o ambiente: [Linux/macOS](#21-linux-e-macos),
[Windows](#22-windows) ou [GitHub Codespaces](#23-github-codespaces-sem-instalar-nada).

### 2.1 Linux e macOS

```bash
# na raiz do projeto
python3 -m venv .venv
source .venv/bin/activate           # ativa o ambiente neste terminal
pip install -r requisitos.txt       # lark + duckdb
```

> Se o Python do sistema for anterior ao 3.10, uma alternativa é o
> [uv](https://docs.astral.sh/uv/): `uv venv --python 3.12 .venv` seguido de
> `uv pip install --python .venv -r requisitos.txt`.

O ambiente virtual (`.venv`) isola as dependências do projeto. Ativá-lo apenas
faz o comando `python` apontar para o Python da `.venv`. Sem ativar, chame-o
diretamente: `.venv/bin/python main.py ...`.

### 2.2 Windows

No **PowerShell** (no `cmd`, troque a ativação por `.venv\Scripts\activate.bat`):

```powershell
py -3.12 -m venv .venv              # ou: python -m venv .venv, se já for 3.10+
.venv\Scripts\Activate.ps1
pip install -r requisitos.txt
python main.py exemplos\completo.etl --run
```

- Se o PowerShell bloquear o `Activate.ps1` (erro de *execution policy*), rode
  uma vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- Sem ativar: `.venv\Scripts\python.exe main.py exemplos\completo.etl --run`.
- Os demais comandos deste README funcionam iguais. No `cmd`, use `type` em
  vez de `cat`.

### 2.3 GitHub Codespaces (sem instalar nada)

O repositório inclui `.devcontainer/devcontainer.json`. O Codespace já é
criado com Python 3.12 e as dependências instaladas; não é preciso criar
`.venv`.

1. Entre no GitHub com a sua conta e abra a página do repositório
   (<https://github.com/LucaDRF/Projeto-DSL-ETL>). Clique no botão verde
   **Code** → aba **Codespaces** → **Create codespace on main**. O link
   <https://codespaces.new/LucaDRF/Projeto-DSL-ETL> leva direto à tela de
   criação.
2. Aguarde a criação. Na primeira vez leva alguns minutos, porque o
   `pip install -r requisitos.txt` roda automaticamente ao final.
3. Abra o terminal (**Terminal → New Terminal**, ou `` Ctrl+` ``). Ele já
   começa na raiz do projeto (`/workspaces/<nome-do-repositório>`).
4. Confira a instalação:

   ```bash
   python --version                                # Python 3.12.x
   python -c "import lark, duckdb; print('ok')"
   ```

5. Execute um exemplo e veja o resultado:

   ```bash
   python main.py exemplos/completo.etl --run
   cat exemplos/saida/completo.csv
   ```

Daí em diante, siga o [passo a passo](#3-passo-a-passo-executando-os-exemplos).
Os arquivos gerados (`.sql` e CSVs) aparecem no explorador de arquivos à
esquerda e podem ser abertos com um clique.

> Se as dependências não estiverem instaladas (por exemplo, num Codespace
> criado antes de existir o `.devcontainer`), rode
> `pip install -r requisitos.txt` no terminal. Para recriar o ambiente
> com a configuração, use **Ctrl+Shift+P → Codespaces: Rebuild Container**.

---

## 3. Passo a passo: executando os exemplos

> **Importante:** execute todos os comandos **a partir da raiz do projeto**.
> Os caminhos de CSV dentro dos programas (`exemplos/dados/...`) são
> resolvidos a partir do diretório de trabalho atual, tanto na execução pelo
> Python quanto ao rodar o `.sql` gerado diretamente no DuckDB.

### Passo 1: Conhecer os arquivos de exemplo

| Arquivo | O que demonstra |
|---|---|
| `exemplos/simples.etl` | Uma fonte, um filtro e um destino |
| `exemplos/composto.etl` | Condições com `e`, `ou`, `nao` e parênteses; dois filtros; `renomear` |
| `exemplos/completo.etl` | As quatro operações: `filtrar`, `selecionar`, `converter`, `renomear` |
| `exemplos/leads.etl` | Caso real de importação de leads: duas fontes, tipo `data`, conversão de texto para inteiro, transformações encadeadas e dois destinos |
| `exemplos/erro_semantico.etl` | Programa **propositalmente inválido**, para ver a análise semântica |
| `exemplos/dados/*.csv` | Arquivos de entrada |
| `exemplos/saida/` | Pasta onde os CSVs de resultado são gravados |

Dados de entrada (`exemplos/dados/pedidos.csv`):

```csv
id,nome,valor
1,João,150
2,Maria,5
3,Pedro,200
4,Ana,10
```

### Passo 2: Compilar (gerar apenas o SQL)

```bash
python main.py exemplos/completo.etl --compile
```

Saída:

```text
SQL gerado em exemplos/completo.sql
```

O `--compile` não lê nenhum CSV nem abre conexão com o DuckDB: funciona mesmo
que os arquivos de dados ainda não existam. Para escolher o nome do arquivo
SQL, use `-o`:

```bash
python main.py exemplos/completo.etl --compile -o pipeline.sql
```

### Passo 3: Ver a árvore de parsing e a AST (opcional, didático)

```bash
python main.py exemplos/completo.etl --compile --ast
```

Imprime primeiro a **árvore de parsing** produzida pelo Lark e depois a
**AST** própria do compilador:

```text
== Árvore de parsing (Lark) ==
programa
  fonte
    pedidos
    "exemplos/dados/pedidos.csv"
    decl_coluna
      id
      inteiro
    ...
== AST ==
Programa()
  declaracoes:
    Fonte(nome='pedidos', caminho='exemplos/dados/pedidos.csv')
      colunas:
        Coluna(nome='id', tipo='inteiro')
        ...
    Transformacao(nome='pedidos_final', origem='pedidos')
      etapas:
        Filtrar()
          condicao:
            Comparacao(operador='>')
              esquerda:
                ReferenciaColuna(nome='valor')
              direita:
                LiteralNumero(texto='10')
        Selecionar(colunas=['id', 'valor'])
        Converter(nome_coluna='valor', tipo='inteiro')
        Renomear(antigo='valor', novo='valor_inteiro')
    Destino(relacao='pedidos_final', caminho='exemplos/saida/completo.csv')
```

### Passo 4: Compilar e executar no DuckDB

```bash
python main.py exemplos/completo.etl --run
```

```text
SQL gerado em exemplos/completo.sql
CSV exportado: exemplos/saida/completo.csv
```

Resultado em `exemplos/saida/completo.csv`:

```csv
id,valor_inteiro
1,150
3,200
```

O CSV de entrada não é alterado.

### Passo 5: Executar os demais exemplos

```bash
python main.py exemplos/simples.etl  --run   # -> exemplos/saida/simples.csv
python main.py exemplos/composto.etl --run   # -> exemplos/saida/composto.csv
python main.py exemplos/leads.etl    --run   # -> exemplos/saida/leads_quentes.csv
                                             #    exemplos/saida/campanhas_ativas.csv
```

Resultado de `leads.etl` (`exemplos/saida/leads_quentes.csv`):

```csv
id,nome,email,pontuacao,data_cadastro
1,Lead Um,lead1@exemplo.com,85,2026-01-15
3,Lead Três,lead3@exemplo.com,40,2026-02-20
6,Lead Seis,lead6@exemplo.com,70,2026-04-12
```

O lead 2 (e-mail vazio) e o lead 4 (origem `teste`) foram descartados. O lead 3
tem pontuação baixa, mas entra por ter origem `indicacao`. A ordem das linhas
não é garantida, pois o SQL gerado não usa `ORDER BY`.

### Passo 6: Ver um erro semântico

```bash
python main.py exemplos/erro_semantico.etl --compile
```

```text
Erro semântico (linha 7, coluna 13): coluna 'valor' não existe neste ponto da transformação (colunas disponíveis: id, nome, preco)
```

O programa renomeia `valor` para `preco` e, em seguida, tenta filtrar por
`valor`. O compilador acompanha o esquema etapa por etapa e recusa o programa
antes de qualquer execução. O código de saída é diferente de zero e nenhum
arquivo `.sql` é gerado.

### Passo 7: Rodar o SQL gerado sem o compilador (opcional)

O arquivo `.sql` é independente. Pode ser executado pelo DuckDB, por exemplo
pelo Python:

```bash
python -c "import duckdb; duckdb.connect().execute(open('exemplos/completo.sql').read())"
```

ou, com a CLI do DuckDB instalada: `duckdb < exemplos/completo.sql`.

---

## 4. A linguagem

### 4.1 Declarações

| Construção | Finalidade | SQL gerado |
|---|---|---|
| `fonte nome = csv "arq.csv" { col: tipo, ... }` | Lê um CSV com esquema declarado | `CREATE TABLE ... AS SELECT * FROM read_csv(...)` |
| `transformar novo de origem { etapas }` | Aplica etapas, em ordem, sobre uma fonte ou transformação anterior | `CREATE TABLE ... AS WITH ... SELECT ...` |
| `destino nome = csv "saida.csv"` | Exporta uma relação para CSV | `COPY ... TO ... (FORMAT CSV, HEADER TRUE)` |

### 4.2 Etapas de uma transformação

| Etapa | Exemplo | Efeito no esquema | SQL |
|---|---|---|---|
| `filtrar(condição)` | `filtrar(valor > 10 e nome != "")` | Mantém | `WHERE` |
| `selecionar([c1, c2])` | `selecionar([id, valor])` | Reduz e reordena | `SELECT c1, c2` |
| `converter(col, tipo)` | `converter(valor, inteiro)` | Altera o tipo | `CAST` |
| `renomear(a -> b)` | `renomear(valor -> preco)` | Altera o nome, na mesma posição | `AS` |

Cada etapa enxerga apenas o esquema produzido pela etapa anterior.

### 4.3 Condições

- Comparações: `==`, `!=`, `>`, `<`, `>=`, `<=` entre colunas e literais.
- Operadores lógicos: `nao`, `e`, `ou`, além de parênteses.
- **Precedência**, da maior para a menor: parênteses/comparação, `nao`, `e`,
  `ou`. `e` e `ou` são associativos à esquerda:
  `a ou b e c` = `a ou (b e c)`; `a e b e c` = `(a e b) e c`.
- Não há aritmética nem comparações encadeadas (`a < b < c`).

### 4.4 Elementos léxicos

| Elemento | Regra |
|---|---|
| Identificadores | Minúsculas, `_`, dígitos (exceto no início) e acentos: `preço`, `situação` |
| Números | `10`, `-5` (inteiros); `3.14`, `-0.5` (decimais) |
| Strings | Aspas duplas, escapes no padrão JSON: `"d'água"`, `"aspas \" aqui"`, `"é"` |
| Comentários | `#` até o fim da linha |
| Palavras reservadas | `fonte csv transformar de destino filtrar selecionar converter renomear e ou nao inteiro decimal texto data` |

### 4.5 Gramática formal

A gramática completa está em [`gramatica.lark`](gramatica.lark) e é processada
pelo Lark com um parser **LALR(1)**. Trecho central:

```lark
start : declaracao+ -> programa
?declaracao : fonte | transformacao | destino

fonte         : "fonte" NOME "=" "csv" STRING "{" decl_coluna ("," decl_coluna)* "}"
transformacao : "transformar" NOME "de" NOME "{" etapa+ "}"
destino       : "destino" NOME "=" "csv" STRING

?etapa : filtrar | renomear | selecionar | converter

// precedência codificada na hierarquia das regras
?condicao : condicao "ou" termo_e -> ou     | termo_e
?termo_e  : termo_e "e" negacao   -> e      | negacao
?negacao  : "nao" negacao         -> nao    | comparacao | "(" condicao ")"
comparacao : operando OP operando
```

A recursão à esquerda em `condicao` e `termo_e`, que o LALR aceita, dá a
associatividade à esquerda. A ordem `ou` → `e` → `nao` → `comparacao`
determina a precedência sem ambiguidade.

---

## 5. Arquitetura do compilador

```text
Arquivo .etl
    -> Análise léxica e sintática (Lark, LALR)  sintatico.py  -> árvore de parsing
    -> Construção da AST (Transformer)          sintatico.py  -> AST (arvore.py)
    -> Análise semântica                        semantico.py  -> ProgramaAnalisado
    -> Geração de código (uma CTE por etapa)    gerador.py    -> texto SQL
    -> Arquivo .sql
    -> [opcional] execução no DuckDB            executor.py   -> CSVs
```

### Estrutura de arquivos

```text
Projeto-DSL-ETL/
  main.py              CLI (--compile, --run, -o, --ast); chama as fases em sequência
  gramatica.lark       gramática formal da DSL
  dsl_etl/
    erros.py           um tipo de erro por fase (leitura, sintaxe, semântica, execução)
    arvore.py          nós da AST (dataclasses) com linha/coluna de origem
    sintatico.py       Lark LALR + Transformer: árvore de parsing -> AST
    semantico.py       tabela de símbolos, esquemas e verificação de tipos
    gerador.py         geração do SQL e escape de nomes e strings
    executor.py        executar(sql): conexão DuckDB nova, em memória
  exemplos/            programas .etl, SQL gerado, CSVs de entrada e saída
  .devcontainer/       configuração do GitHub Codespaces (Python 3.12 + dependências)
```

### Funções de cada fase

O `main.py` chama uma função por fase, nesta ordem:

```python
analisar_sintaxe(texto: str) -> Tree                 # dsl_etl.sintatico
construir_ast(arvore_lark: Tree) -> Programa         # dsl_etl.sintatico
analisar(programa: Programa) -> ProgramaAnalisado    # dsl_etl.semantico
gerar_sql(programa: ProgramaAnalisado) -> str        # dsl_etl.gerador
executar(sql: str) -> None                           # dsl_etl.executor (só com --run)
```

**A árvore de parsing não é a AST.** A árvore do Lark espelha a gramática
(tokens e regras). A AST (`Programa`, `Fonte`, `Transformacao`, `Filtrar`, `Comparacao`,
`E`, `Ou`, `Nao`, `ReferenciaColuna`, `LiteralNumero`, ...) guarda só o
significado, com strings já decodificadas e a posição de cada nó.

**O compilador não executa nada.** Ele só produz texto. Quem lê CSV, filtra e
exporta é o DuckDB, chamado apenas no modo `--run` por um módulo separado
(`executor.py`).

---

## 6. Análise semântica e sistema de tipos

A análise percorre as declarações **na ordem do arquivo**, mantendo uma
**tabela de símbolos** `relação -> esquema` (lista ordenada de colunas com
tipos). Para cada transformação, calcula o esquema de entrada e de saída de
cada etapa. O resultado (`ProgramaAnalisado`) guarda esses esquemas, e o
gerador de SQL os consulta sem repetir nenhuma regra.

### 6.1 Tipos

| DSL | DuckDB | Observação |
|---|---|---|
| `inteiro` | `INTEGER` | Intervalo de 32 bits do DuckDB |
| `decimal` | `DOUBLE` | Ponto flutuante, não decimal financeiro exato |
| `texto` | `VARCHAR` | |
| `data` | `DATE` | Formato ISO `YYYY-MM-DD` no CSV |

Literais numéricos sem ponto são `inteiro`; com ponto, `decimal`. Não existe
literal de data.

### 6.2 Comparações permitidas

| Esquerda × direita | Permitido? |
|---|---|
| inteiro/decimal × inteiro/decimal | Sim |
| texto × texto | Sim |
| data × data | Sim |
| texto × número, data × texto, data × número | **Não** (sem coerção implícita) |

### 6.3 Conversões permitidas (`converter`)

Identidade, `inteiro ↔ decimal`, `texto ↔ inteiro`, `texto ↔ decimal`,
`texto ↔ data`. `data ↔ número` é rejeitado. O `CAST` é estrito: valores
inválidos (por exemplo, `"abc"` para inteiro) e overflow geram erro na
execução. A conversão de decimal para inteiro **arredonda** (semântica do
DuckDB: `10.6 → 11`), não trunca.


---

## 7. Geração de código

- **Fonte** → `CREATE TABLE ... AS SELECT * FROM read_csv(...)` com
  `header = true`, `delim = ','`, `dateformat = '%Y-%m-%d'` e o esquema
  explícito em `columns`. A leitura é tipada e estrita (não ignora erros).
  Usa `CREATE TABLE`, não `CREATE OR REPLACE`.
- **Transformação** → uma **CTE por etapa**, na ordem exata do programa, com
  nomes internos `__etl_1`, `__etl_2`, ... únicos em todo o arquivo. Para
  `converter` e `renomear`, a projeção lista todas as colunas na ordem atual e
  substitui apenas a afetada.
- **Destino** → `COPY "relação" TO 'arquivo' (FORMAT CSV, HEADER TRUE);`
- **Expressões**: `==` → `=`, `!=` → `<>`, `e` → `AND`, `ou` → `OR`,
  `nao` → `NOT`, com parênteses explícitos que preservam a estrutura da AST.
- Cada instrução termina com `;` e é precedida por um comentário com a linha
  de origem na DSL.

---

## 8. CLI e mensagens de erro

```text
python main.py PROGRAMA.etl (--compile | --run) [-o SAIDA.sql] [--ast]
```

| Opção | Efeito |
|---|---|
| `--compile` | Lê o programa (UTF-8), analisa e grava o `.sql`. Não lê dados nem abre o DuckDB. |
| `--run` | Faz o mesmo que `--compile` e executa o SQL em uma conexão DuckDB nova, em memória, fechada ao final. Os CSVs exportados ficam no disco. |
| `-o`, `--output` | Arquivo SQL de saída (padrão: ao lado do `.etl`, com extensão `.sql`). Não pode ser o próprio programa nem um CSV declarado. |
| `--ast` | Imprime a árvore de parsing e a AST antes de gerar o SQL. |

É obrigatório informar exatamente um modo (`--compile` ou `--run`).

Erros esperados viram uma mensagem objetiva em português no stderr, sem
traceback, e o programa sai com código 1:

```text
Erro de leitura: arquivo 'x.etl' não encontrado
Erro de sintaxe (linha 3, coluna 3): símbolo inesperado 'b'; esperado: ",", "}"
Erro semântico (linha 7, coluna 13): coluna 'valor' não existe neste ponto da transformação (...)
Erro de execução (DuckDB): Conversion Error: CSV Error on Line: 2 ...
```

Os destinos **sobrescrevem** arquivos de saída existentes (comportamento do
`COPY` do DuckDB). Os CSVs de entrada nunca são sobrescritos, porque o
analisador recusa destinos que coincidam com fontes. Se uma instrução falhar
no meio da execução, os CSVs já exportados antes dela permanecem (não há
rollback de arquivos).
