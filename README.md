# Trabalho Prático — Seleção de Pedidos em Ondas (Desafio SBPO 2025 / Mercado Livre)

Implementação de algoritmos para o **Wave Order Picking Problem**, baseado no
[desafio oficial do Mercado Livre no SBPO 2025](https://github.com/mercadolibre/challenge-sbpo-2025).

## O problema

Dado um *backlog* de pedidos `O` e um conjunto de corredores `A` com estoque, escolher
uma **onda** `O' ⊆ O` e um conjunto de corredores `A' ⊆ A` que

$$\max \; \frac{\sum_{o \in O'} \sum_{i \in I_o} u_{oi}}{|A'|} \qquad \text{(unidades coletadas por corredor visitado)}$$

sujeito a:

| # | Restrição | Significado |
|---|-----------|-------------|
| (2) | $\sum_{o\in O'}\sum_{i} u_{oi} \ge LB$ | a onda tem um tamanho mínimo |
| (3) | $\sum_{o\in O'}\sum_{i} u_{oi} \le UB$ | a onda tem um tamanho máximo |
| (4) | $\sum_{o\in O'} u_{oi} \le \sum_{a\in A'} u_{ai},\ \forall i$ | os corredores visitados têm estoque para todos os itens da onda |

Descrição completa: [docs/pt_problem_description.pdf](docs/pt_problem_description.pdf).

## Estrutura do repositório

```text
sbpo2025-wave-picking/
├── README.md
├── AGENTS.md                   # padrões de código e commits (pessoas e agentes de IA)
├── CLAUDE.md                   # importa o AGENTS.md para o Claude Code
├── pyproject.toml              # projeto Python (gerenciado com uv)
├── datasets/{a,b,x}/           # instâncias oficiais (a: 20, b: 15, x: 15)
├── docs/                       # descrição do problema, regras e resultados da fase final
├── oficial/checker.py          # checker oficial do desafio (sem modificações)
├── referencias/
│   └── best_objectives.csv     # melhores valores conhecidos por instância
├── src/wave_picking/           # código do grupo
│   ├── instancia.py            # leitura das instâncias
│   ├── solucao.py              # representação e leitura/escrita de soluções
│   ├── avaliacao.py            # viabilidade, objetivo e resumo das métricas
│   ├── preprocessamento.py     # descarta pedidos impossíveis e corredores inúteis
│   ├── refinamento.py          # remove corredores redundantes, completa a onda
│   ├── busca_local.py          # retira/acrescenta/troca corredores enquanto melhora
│   ├── visualizacao.py         # preparação pura dos dados das figuras
│   └── solvers/
│       ├── gulosa.py           # construtiva gulosa por abertura de corredores
│       ├── grasp.py            # gulosa aleatorizada repetida + busca local
│       └── refino.py           # remove corredores e pedidos redundantes
├── tests/                      # testes automatizados (pytest)
├── scripts/
│   ├── gerar_solucoes.py       # resolve as instâncias e valida no checker oficial
│   ├── gerar_graficos.py       # gera as figuras da apresentação (grupo viz)
│   └── avaliar.py              # compara solucoes/ com as referências
├── solucoes/{a,b,x}/           # arquivos de solução entregues (um por instância)
├── resultados/                 # saídas temporárias (ignoradas pelo git)
└── apresentacao/               # material da apresentação (mínimo 10 min)
```

## Como usar

Pré-requisitos: Python ≥ 3.11 e [uv](https://docs.astral.sh/uv/).

```sh
uv sync                                  # cria o ambiente e instala dependências

# gerar as soluções entregues com o refino e registrar o log determinístico
uv run scripts/gerar_solucoes.py --solver refino --log-csv resultados/log_publicacao.csv

# gerar com o GRASP (8 instâncias em paralelo) ou só com a construtiva
uv run scripts/gerar_solucoes.py --solver grasp --processos 8
uv run scripts/gerar_solucoes.py --solver grasp --paciencia 30 --processos 8
uv run scripts/gerar_solucoes.py --solver gulosa               # diagnóstico (< 1 s)

# gerar as cinco figuras (matplotlib fica apenas no grupo opcional viz)
uv sync --group viz
uv run scripts/gerar_graficos.py

# verificar uma solução com o checker oficial
uv run oficial/checker.py datasets/b/instance_0001.txt solucoes/b/instance_0001.txt

# avaliar todas as soluções contra os valores de referência
uv run scripts/avaliar.py                       # datasets a, b e x
uv run scripts/avaliar.py --datasets b x        # só os da fase final
uv run scripts/avaliar.py --checker-oficial     # confere também com o checker oficial
```

Verificações de qualidade (instaladas pelo `uv sync` no grupo `dev`):

```sh
uv run ruff check        # estilo, docstrings, type hints, complexidade
uv run ruff format       # formatação automática
uv run mypy              # checagem estática de tipos (modo strict)
uv run pytest            # testes automatizados
```

O `avaliar.py` imprime, por instância, o objetivo obtido, o melhor conhecido e o gap,
e salva a tabela em `resultados/comparacao.csv`. O `resumir_metricas` resume as duas
razões oficiais (média por instância e razão das somas) e a perda absoluta entre elas.
Instâncias sem solução ou inviáveis contam como 0 na razão média (mesma regra da
avaliação do trabalho).

## Estratégia

1. **Gulosa por corredores** (`solvers/gulosa.py`): abre os corredores do que tem
   mais estoque útil para o que tem menos; a cada abertura, coloca na onda os pedidos
   que passaram a caber. Fica com o melhor passo e retira corredores que sobraram.
2. **GRASP** (`solvers/grasp.py`): repete a gulosa com a ordem dos corredores
   levemente aleatorizada e critérios diferentes de entrada dos pedidos, completa
   cada onda com os pedidos que ainda cabem e guarda a melhor. Na segunda metade do
   tempo, uma **busca local** (`busca_local.py`) tenta retirar, acrescentar ou trocar
   um corredor, reescolhendo os pedidos, e aceita qualquer mudança que aumente
   unidades/corredor.

O GRASP começa pela gulosa original e só aceita melhorias, então nunca fica pior que ela.
Cada fase para quando passa `--paciencia` segundos (padrão 10) sem melhorar; o
`--tempo` (padrão 570 s) é só um teto abaixo dos 10 minutos do desafio.

3. **Refino por remoção** (`solvers/refino.py`): enumera a remoção de um corredor
   seguida da remoção de um pedido, reavalia cada candidata com o verificador do
   grupo e para após 32 avaliações sem melhoria. É determinístico e fácil de explicar
   na banca: troca menos unidades por um corredor a menos.
4. **Porteiro de entrega** (`scripts/gerar_solucoes.py`): valida cada candidata no
   `checker.py` antes de gravar, mantém a solução anterior quando não há melhoria
   além da tolerância e usa a gulosa como fallback se o refino for rejeitado.

As soluções publicadas usam o refino e passam 50/50 no `checker.py`: razão média
`0,9369` e razão das somas `0,9632`, contra `0,9194` e `0,9613` da gulosa.

## Figuras e apresentação

`scripts/gerar_graficos.py` grava cinco figuras em `resultados/graficos/`, cada uma
em PNG e SVG:

- `diagrama_a0020`: onda da gulosa, do refino e do ótimo didático de `a/0020`.
- `evolucao_instancias`: objetivo por instância, antes e depois do refino.
- `ganhos_dataset`: ganho absoluto do refino em cada dataset.
- `metricas_dataset`: razão média e razão das somas por dataset.
- `perdas_absolutas`: distância entre as duas razões oficiais.

Roteiro da apresentação (mínimo 10 min):

- **0–5 min:** entendimento do problema, objetivo e restrições da onda.
- **5–20 min:** abordagem (gulosa, GRASP, refino, porteiro) e resultados, incluindo
  o diagrama de `a/0020`, as cinco figuras e a comparação com os valores de referência.

## Formatos

**Instância** (`datasets/*/instance_XXXX.txt`):

```text
o i a                         # nº de pedidos, itens, corredores
k item qtd item qtd ...       # o linhas: um pedido por linha
k item qtd item qtd ...       # a linhas: um corredor por linha
LB UB
```

**Solução** (`solucoes/*/instance_XXXX.txt`):

```text
n_pedidos
<índice de pedido>            # n_pedidos linhas
n_corredores
<índice de corredor>          # n_corredores linhas
```

## Avaliação do trabalho

- **Qualidade da solução (competitiva):** `nota = 10 × desempenho_do_grupo / melhor_desempenho_da_turma`;
  solução inviável no `checker.py` vale zero na instância.
- **Apresentação (mínimo 10 min):** 0–5 min de entendimento do problema; 5–20 min de
  abordagem e resultados comparados com os valores de referência.
