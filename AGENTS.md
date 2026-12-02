# Diretrizes do projeto

Regras para quem escreve código neste repositório, seja pessoa ou agente de IA
(Claude, Copilot, Codex etc.). O `CLAUDE.md` apenas importa este arquivo, então
qualquer mudança de padrão deve ser feita **aqui**.

## Contexto

Trabalho prático da UNIPAMPA sobre o Problema de Seleção de Pedidos em Ondas
(Desafio SBPO 2025 / Mercado Livre). Descrição do problema, formatos de arquivo e
comandos de uso estão no [README](README.md).

- A nota é competitiva e uma solução inviável vale zero: **toda solução entregue
  deve passar no `oficial/checker.py`**.
- O grupo apresenta e defende o código para a banca: prefira soluções que possam
  ser explicadas em poucas frases a truques obscuros.

## Regras invioláveis

1. Não modificar `oficial/checker.py`; ele é o juiz oficial.
2. Não copiar, versionar nem entregar as `best_solutions/` do repositório oficial
   do Mercado Livre. Elas só podem ser usadas, fora do repositório, para validar
   ferramentas.
3. Toda solução em `solucoes/` deve ser gerada pelo solver do grupo.
4. Idioma: código, comentários, docstrings, mensagens de commit e documentação em
   **português**. Termos técnicos consagrados (ex.: `warm start`, `solver`) podem
   ficar em inglês.

## Padrões de código

### Clean Code

- **Nomes que revelam a intenção**, em português e sem abreviações obscuras:
  `unidades_por_corredor`, não `upc`. Letras isoladas só para índices com o mesmo
  significado da notação do problema (`o` pedido, `i` item, `a` corredor).
- **Funções pequenas com uma única responsabilidade.** Se o nome precisa de "e"
  (`ler_e_validar`), divida. Prefira até ~20 linhas e no máximo 3 níveis de
  indentação.
- **Sem números mágicos:** tempos limite, tolerâncias, sementes e pesos viram
  constantes nomeadas (`TOLERANCIA_OBJETIVO = 1e-6`) ou parâmetros de configuração.
- **Sem duplicação:** lógica repetida vira função.
- **Comentários explicam o porquê**, não o quê. Código que precisa de comentário
  para ser entendido deve ser reescrito primeiro.
- **Erros explícitos:** lance exceções com mensagens claras; nunca engula exceções
  em silêncio.
- **Funções puras sempre que possível:** cálculo separado de E/S (leitura de
  arquivos, `print`).

### SOLID

| Princípio | Como se aplica aqui |
|-----------|---------------------|
| **S**: responsabilidade única | Leitura (`instancia.py`), representação e E/S de solução (`solucao.py`), verificação (`avaliacao.py`), algoritmos (um módulo por estratégia) e scripts de linha de comando ficam separados. |
| **O**: aberto/fechado | Nova estratégia de solução = nova classe que implementa a interface de solver, sem editar as existentes. |
| **L**: substituição de Liskov | Qualquer solver deve poder ser trocado por outro no script de execução sem mudar o comportamento esperado: recebe uma `Instancia` e devolve uma `Solucao` viável. |
| **I**: segregação de interfaces | Interfaces pequenas (`typing.Protocol`), com apenas os métodos de que o chamador precisa. |
| **D**: inversão de dependência | Quem orquestra depende da abstração (`Solver`), não da implementação; parâmetros como tempo limite e solver de PLI são injetados pelo construtor. |

### Type hints

- Obrigatórios em **todas** as assinaturas (parâmetros e retorno, inclusive
  `-> None`) e em atributos de classes.
- Sintaxe moderna: `list[int]`, `dict[int, int]`, `X | None`.
- `Any` só com justificativa em comentário.
- O código deve passar em `uv run mypy` (modo `strict`).

### Docstrings

- Obrigatórias em todo módulo, classe, método e função pública, no **estilo
  Google**, em português.
- A primeira linha é um resumo curto no imperativo ou descritivo, terminado em
  ponto. Seções `Args`, `Returns`, `Raises` e `Attributes` quando se aplicarem.
- Algoritmos devem citar a ideia matemática (ex.: qual restrição do modelo está
  sendo verificada, ou qual iteração do Dinkelbach).

```python
def unidades_da_onda(instancia: Instancia, pedidos: Iterable[int]) -> int:
    """Soma as unidades de todos os itens dos pedidos da onda.

    Corresponde ao lado esquerdo das restrições (2) e (3) do modelo.

    Args:
        instancia: Instância do problema.
        pedidos: Índices dos pedidos selecionados (sem repetição).

    Returns:
        Total de unidades da onda.
    """
```

### Testes

- Testes com `pytest` em `tests/`, espelhando os módulos de `src/` (ex.:
  `tests/test_avaliacao.py`).
- Toda funcionalidade nova vem com testes; o exemplo do PDF do desafio (ótimo = 5)
  serve de caso de referência.
- Testes também seguem os padrões acima (nomes descritivos, docstrings, type hints).

### Verificação antes de cada commit

```sh
uv run ruff check && uv run ruff format --check && uv run mypy && uv run pytest
```

Todos os comandos devem terminar sem erros.

## Commits

Padrão [Conventional Commits 1.0.0](https://www.conventionalcommits.org/pt-br/v1.0.0/):

```text
<tipo>(<escopo>): <descrição no imperativo, minúscula, sem ponto final>

<corpo opcional: o quê e por quê, quebrado em ~72 colunas>

<rodapé opcional: BREAKING CHANGE: ..., Refs: ...>
```

**Tipos:**

| Tipo | Uso |
|------|-----|
| `feat` | nova funcionalidade (ex.: novo solver, nova heurística) |
| `fix` | correção de bug |
| `refactor` | mudança de código sem alterar comportamento |
| `perf` | melhoria de desempenho sem alterar o resultado |
| `test` | adição ou ajuste de testes |
| `docs` | apenas documentação (README, docstrings, AGENTS.md) |
| `build` | dependências, `pyproject.toml`, ferramentas |
| `chore` | tarefas de manutenção que não se encaixam acima |

**Escopos sugeridos:** `instancia`, `solucao`, `avaliacao`, `solver`, `heuristica`,
`pli`, `scripts`, `solucoes`, `qualidade`, `repo`, `apresentacao`.

**Regras:**

- **Atômicos:** um commit = uma mudança lógica. Refatoração, nova funcionalidade e
  formatação nunca vão juntas. Se a descrição precisa de "e", provavelmente são
  dois commits.
- **Cada commit deixa o projeto funcionando:** a verificação acima passa (exceto
  quando o próprio commit introduz a ferramenta que aponta os problemas
  pré-existentes).
- Mudanças incompatíveis usam `!` (`feat(solver)!: ...`) e rodapé `BREAKING CHANGE:`.
- Soluções geradas entram em commits próprios: `feat(solucoes): atualiza soluções
  do dataset b com o solver X`.
- **Autoria:** o grupo é o único autor. Agentes de IA **não** adicionam
  `Co-Authored-By`, "Generated with ..." ou assinaturas semelhantes em commits
  nem PRs.
- Agentes só fazem commit ou push quando o grupo pedir explicitamente.

Exemplos:

```text
feat(heuristica): adiciona construtiva gulosa por produtividade de corredor
fix(avaliacao): ignora pedidos repetidos ao somar unidades
refactor(solucao): extrai verificação de estoque para função própria
test(avaliacao): cobre o exemplo do enunciado com ótimo igual a 5
```

## Branches

| Branch | Papel |
|--------|-------|
| `<nome-do-membro>` (ex.: `rodrigo`) | trabalho individual; cada membro tem a sua e só ele faz commits nela |
| `development` | integração contínua do grupo; recebe as branches individuais |
| `main` | versão final; recebe `development` apenas quando o trabalho estiver pronto para entrega |

Fluxo:

1. A branch individual nasce de `development` e é atualizada com frequência
   (`git merge origin/development`) para reduzir conflitos.
2. A integração é feita por pull request da branch individual para `development`,
   com a verificação de qualidade passando e as soluções geradas viáveis no
   `oficial/checker.py`.
3. Ninguém faz commit diretamente em `development` nem em `main`.
4. A entrega é um único pull request de `development` para `main`, quando o grupo
   der o trabalho por concluído.
