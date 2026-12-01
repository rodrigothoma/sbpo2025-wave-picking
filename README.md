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
│   ├── avaliacao.py            # verificação de viabilidade, objetivo e resumo das métricas
│   ├── preprocessamento.py     # descarta pedidos impossíveis e corredores inúteis
│   ├── refinamento.py          # remove corredores redundantes, completa a onda
│   ├── busca_local.py          # retira/acrescenta/troca corredores enquanto melhora
│   ├── pli.py                  # modelo de PLI do subproblema do Dinkelbach (HiGHS)
│   ├── empacotamento.py        # escolha ótima dos pedidos para corredores fixos (PLI)
│   ├── visualizacao.py         # monta figuras e o diagrama da onda a/0020
│   └── solvers/
│       ├── gulosa.py           # construtiva gulosa por abertura de corredores
│       ├── grasp.py            # gulosa aleatorizada repetida + busca local
│       ├── refino.py           # fecha corredores e remove pedidos que atrapalham a razão
│       ├── busca_exata.py      # busca local nos corredores com pedidos escolhidos por PLI
│       ├── k_fixo.py           # PLI com k corredores fixos, guiado pela relaxação linear
│       └── dinkelbach.py       # Dinkelbach com PLI, partindo do GRASP
├── tests/                      # testes automatizados (pytest)
├── scripts/
│   ├── gerar_solucoes.py       # resolve as instâncias e valida no checker oficial
│   ├── gerar_graficos.py       # gera as figuras e o diagrama da apresentação
│   └── avaliar.py              # compara solucoes/ com as referências
├── solucoes/{a,b,x}/           # arquivos de solução entregues (um por instância)
├── resultados/                 # saídas temporárias (ignoradas pelo git)
└── apresentacao/               # slides (index.html) e roteiro da apresentação
```

## Como usar

Pré-requisitos: Python ≥ 3.11 e [uv](https://docs.astral.sh/uv/).

```sh
uv sync                                  # cria o ambiente e instala dependências

# solver completo, o que gerou as soluções entregues: GRASP (até 100 s), busca local
# exata (até 200 s), PLI com k fixo (até 150 s) e Dinkelbach (até 100 s), dentro dos
# 600 s do desafio; só troca soluções publicadas por outras melhores (cada processo
# usa até ~1,2 GB de RAM)
uv run scripts/gerar_solucoes.py --solver completo --tempo 100 --tempo-busca 200 \
    --tempo-k-fixo 150 --tempo-pli 100 --apenas-melhorias --processos 3

# refino (padrão do gerador): rápido e determinístico, mas bem mais fraco que o completo
uv run scripts/gerar_solucoes.py --log-csv resultados/log_publicacao.csv

# outros solvers
uv run scripts/gerar_solucoes.py --solver grasp --processos 8
uv run scripts/gerar_solucoes.py --solver grasp --paciencia 30 --processos 8  # insiste mais
uv run scripts/gerar_solucoes.py --solver gulosa                             # diagnóstico (< 1 s)

# verificar uma solução com o checker oficial
uv run oficial/checker.py datasets/b/instance_0001.txt solucoes/b/instance_0001.txt

# avaliar todas as soluções contra os valores de referência
uv run scripts/avaliar.py                       # datasets a, b e x
uv run scripts/avaliar.py --datasets b x        # só os da fase final
uv run scripts/avaliar.py --checker-oficial     # confere também com o checker oficial

# figuras de análise do refino (gulosa × refino): ver a seção "Figuras e apresentação"
```

**Como as soluções entregues foram geradas:** com o solver `completo` e
`--apenas-melhorias`, em rodadas sucessivas; cada rodada só trocou uma solução
publicada por outra melhor e aprovada pelo checker oficial.

A gulosa e o refino são determinísticos: a mesma instância dá sempre a mesma solução, e
o tempo informado no relatório e no CSV é só diagnóstico. O GRASP, o Dinkelbach e o
completo param por tempo sem melhoria, então o resultado depende da máquina e pode
mudar de uma rodada para outra; o gerador avisa isso ao começar. Para `--solver
gulosa`, `--saida` não pode ser `solucoes/` nem estar dentro dela, para não
sobrescrever a entrega oficial.

Verificações de qualidade (instaladas pelo `uv sync` no grupo `dev`):

```sh
uv run ruff check        # estilo, docstrings, type hints, complexidade
uv run ruff format       # formatação automática
uv run mypy              # checagem estática de tipos (modo strict)
uv run pytest            # testes automatizados
```

O `avaliar.py` imprime, por instância, o objetivo obtido, o melhor conhecido e o gap,
e salva a tabela em `resultados/comparacao.csv`. Ele também imprime a **razão média
obj/melhor** e a **razão das somas**, além de resumir as duas no módulo de avaliação.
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

3. **Dinkelbach com PLI** (`solvers/dinkelbach.py` e `pli.py`): o objetivo
   unidades/corredores é uma razão. Com `λ` igual à razão da melhor solução, o HiGHS
   resolve o PLI `max unidades − λ · corredores` sujeito às restrições (2)–(4).
   Valor positivo significa uma solução de razão maior que `λ`, que vira a nova
   referência; valor zero prova que `λ` é ótimo. O modelo usa a oferta de cada item
   limitada à demanda total e, nas instâncias menores, restrições de cobertura
   (um pedido só entra se cada item seu estiver em algum corredor visitado), que
   apertam a relaxação linear. Cada iteração tem até `--tempo-iteracao` segundos
   (padrão 60); se uma iteração não melhora, a seguinte recebe todo o tempo que resta.
   O método parte da solução do GRASP e nunca devolve algo pior que ela.
4. **Busca local exata** (`solvers/busca_exata.py` e `empacotamento.py`): com os
   corredores fixos, o PLI que escolhe os pedidos é pequeno e resolvido em frações de
   segundo, e encontra ondas maiores que a escolha gulosa. A busca tenta retirar,
   trocar e acrescentar um corredor (entre os 60 de maior oferta útil), escolhendo os
   pedidos de cada vizinho por esse PLI, e aceita o primeiro vizinho de razão maior.
   Nas instâncias b e x, onde o PLI completo do Dinkelbach é grande demais, foi esse
   passo que levou a maioria das soluções ao melhor valor conhecido.

5. **PLI com número fixo de corredores** (`solvers/k_fixo.py`): com `k` corredores
   fixos, maximizar a razão é maximizar unidades. A relaxação linear desse PLI com
   todos os corredores indica os promissores (maior `y` fracionário); o PLI inteiro
   restrito aos 20 primeiros e aos atuais testa `k − 1`, `k` e `k + 1`. Resolve casos
   em que os bons corredores têm pouca oferta útil e ficam fora da busca local
   (em x/0008, levou de 0,962 ao melhor valor conhecido).

O solver `completo` encadeia GRASP → busca local exata → PLI com k fixo → Dinkelbach:
cada etapa parte da solução da anterior e só a substitui por uma melhor.

6. **Refino por remoção** (`solvers/refino.py`, padrão do gerador): parte da gulosa e
   alterna dois passos enquanto a razão melhorar: **fechar um corredor**, retirando os
   pedidos que deixam de ter estoque, e **remover um pedido** que só atrapalha a razão.
   Não acrescenta corredores nem pedidos e não usa o HiGHS, por isso é rápido, mas bem
   mais fraco que o solver completo. Para em `MAX_AVALIACOES` candidatas; as melhorias
   já aceitas ficam guardadas, então o limite não perde a melhor solução encontrada.

O gerador é um **porteiro de entrega**: só publica uma candidata aprovada pelo
`oficial/checker.py`. No refino, e nos demais solvers com `--apenas-melhorias`, ela
também precisa melhorar a razão da solução já publicada em mais de `1e-6`. Candidatas
inviáveis são descartadas sem tocar no arquivo anterior; se nem o refino nem a gulosa
passarem, a instância é relatada como erro e o lote continua. O arquivo final é gravado por substituição atômica, e `--log-csv`
registra objetivo, avaliações, tempo e decisão de cada instância.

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

## Figuras e apresentação

Os slides (`apresentacao/index.html`) e o roteiro (`apresentacao/roteiro.md`) cobrem
a introdução ao problema, as estratégias, a comparação de resultados e uma conclusão,
com pelo menos 10 minutos de apresentação e 5 minutos dedicados só ao problema.

Os gráficos dos slides são desenhados no próprio `index.html`, com os resultados das
soluções entregues; não dependem de nenhum arquivo gerado.

À parte, `scripts/gerar_graficos.py` gera figuras de **análise do refino**: comparam a
gulosa ("antes") com o refino ("depois") e **não** são usadas nos slides. As duas
tabelas de entrada são produzidas pelo `avaliar.py` a partir das soluções de cada
solver, gravadas em `resultados/` para não tocar na entrega em `solucoes/`:

```sh
uv run scripts/gerar_solucoes.py --solver gulosa --saida resultados/solucoes_gulosa
uv run scripts/avaliar.py --solucoes resultados/solucoes_gulosa --saida resultados/antes.csv
uv run scripts/gerar_solucoes.py --solver refino --saida resultados/solucoes_refino
uv run scripts/avaliar.py --solucoes resultados/solucoes_refino --saida resultados/depois.csv

uv run --group viz scripts/gerar_graficos.py   # instala o matplotlib (grupo viz) e gera
uv sync                                        # volta ao ambiente padrão, sem matplotlib
```

| Arquivo (em `resultados/graficos/`) | Conteúdo |
|---|---|
| `metricas_dataset.png` | as duas métricas por dataset, gulosa × refino |
| `evolucao_instancias.png` | razão de cada instância, gulosa × refino |
| `ganhos_dataset.png` | ganho médio e contagem de melhorias por dataset |
| `perdas_absolutas.png` | maiores perdas absolutas restantes |
| `diagrama_a0020.png` | gulosa, refino e um ótimo de a/0020 (corredor 4, pedidos 1 e 2) |

O ótimo do diagrama é diferente do mostrado nos slides (corredores 1 e 3, pedidos 0, 1,
2 e 4), mas também vale 5: a/0020 tem mais de uma solução ótima. Como são artefatos
derivados, as tabelas e as figuras ficam em `resultados/`, fora do repositório.

## Avaliação do trabalho

- **Qualidade da solução (competitiva):** `nota = 10 × desempenho_do_grupo / melhor_desempenho_da_turma`;
  solução inviável no `checker.py` vale zero na instância.
- **Resultado das soluções entregues:** 50/50 viáveis no checker oficial, razão média
  `0,9984` e razão das somas `0,9998` (a soma das razões por dataset também é
  computada pelo avaliador).
- **Apresentação (10 a 20 min por grupo):** pelo menos 5 min dedicados só à descrição do
  problema; o restante para a abordagem e os resultados comparados com os valores de
  referência. Sem necessidade de formalismos: slides visuais (figuras e gráficos) e
  explicações em alto nível, com coerência e qualidade técnica.
