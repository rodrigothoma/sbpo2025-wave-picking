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
│   └── avaliacao.py            # verificação de viabilidade e objetivo
├── tests/                      # testes automatizados (pytest)
├── scripts/
│   └── avaliar.py              # compara solucoes/ com as referências
├── solucoes/{a,b,x}/           # arquivos de solução entregues (um por instância)
├── resultados/                 # saídas temporárias (ignoradas pelo git)
└── apresentacao/               # material da apresentação de 5 minutos
```

## Como usar

Pré-requisitos: Python ≥ 3.11 e [uv](https://docs.astral.sh/uv/).

```sh
uv sync                                  # cria o ambiente e instala dependências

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
e salva a tabela em `resultados/comparacao.csv`. Instâncias sem solução ou inviáveis
contam como 0 na razão média (mesma regra da avaliação do trabalho).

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
- **Apresentação (5 min):** 2 min de entendimento do problema + 3 min de abordagem e resultados
  comparados com os valores de referência.
