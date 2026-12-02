"""Modelo de PLI do subproblema paramétrico do Dinkelbach, resolvido pelo HiGHS.

Para um ``λ`` fixo, o subproblema é::

    F(λ) = max  Σ_o u_o x_o - λ Σ_a y_a
           s.a. LB ≤ Σ_o u_o x_o ≤ UB                          (2) e (3)
                Σ_o u_oi x_o ≤ Σ_a min(u_ai, D_i) y_a   ∀ i     (4)
                x_o ≤ Σ_{a ∈ A_i} y_a                   ∀ o, i ∈ I_o   (cobertura)
                x, y ∈ {0, 1}

em que ``x_o`` indica se o pedido ``o`` entra na onda, ``y_a`` se o corredor ``a``
é visitado e ``D_i`` é a demanda total do item ``i`` entre os pedidos do modelo.

Trocar ``u_ai`` por ``min(u_ai, D_i)`` não elimina nenhuma solução inteira (a onda
nunca usa mais que ``D_i`` unidades), mas aperta a relaxação linear. As restrições
de cobertura também são redundantes para soluções inteiras e apertam a relaxação,
mas criam uma linha por par (pedido, item); por isso são opcionais.

Entre as iterações do Dinkelbach só muda o custo ``-λ`` dos corredores, então o
mesmo modelo é reaproveitado. O modelo também aceita fixar o número de corredores
(``Σ_a y_a = k``), deixar de exigir ``LB`` e resolver só a relaxação linear, usados
pela busca com número fixo de corredores.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import highspy
import numpy as np

from .avaliacao import demanda_por_item
from .instancia import Instancia
from .solucao import Solucao

Coluna = list[tuple[int, float]]
"""Coeficientes não nulos de uma variável: pares (linha, valor)."""

LINHA_TAMANHO_ONDA = 0
"""Índice da linha das restrições (2) e (3); as linhas de itens vêm em seguida."""

LIMIAR_BINARIO = 0.5
"""Valor acima do qual uma variável binária da solução do HiGHS é lida como 1."""


@dataclass(frozen=True)
class ResultadoPLI:
    """Resultado de uma resolução do subproblema paramétrico.

    Attributes:
        solucao: Melhor solução inteira encontrada, ou ``None`` se não houver.
        otimo: Se o HiGHS provou que ``solucao`` é ótima para o ``λ`` atual.
        limitante: Limitante superior de ``F(λ)`` informado pelo HiGHS.
    """

    solucao: Solucao | None
    otimo: bool
    limitante: float


class ModeloParametrico:
    """Subproblema ``F(λ)`` do Dinkelbach montado uma vez e resolvido várias vezes.

    Attributes:
        pedidos: Pedidos do modelo; ``x_o`` é a coluna ``pedidos.index(o)``.
        corredores: Corredores do modelo; as colunas ``y_a`` vêm depois das ``x_o``.
    """

    def __init__(
        self,
        instancia: Instancia,
        pedidos: Sequence[int],
        corredores: Sequence[int],
        com_cobertura: bool,
    ) -> None:
        """Monta o modelo no HiGHS com ``λ = 0``.

        Args:
            instancia: Instância do problema.
            pedidos: Pedidos que podem entrar na onda.
            corredores: Corredores que podem ser visitados.
            com_cobertura: Se inclui as restrições de cobertura.
        """
        self.pedidos = list(pedidos)
        self.corredores = list(corredores)
        self._lb = instancia.lb
        self._ub = instancia.ub
        self._linha_numero_corredores: int | None = None
        # O construtor do highspy não tem anotação de tipos; o restante da API tem.
        self._highs = highspy.Highs()  # type: ignore[no-untyped-call]
        self._highs.setOptionValue("output_flag", False)
        self._highs.passModel(_montar_lp(instancia, self.pedidos, self.corredores, com_cobertura))

    @property
    def n_colunas(self) -> int:
        """Total de variáveis do modelo (pedidos e corredores)."""
        return len(self.pedidos) + len(self.corredores)

    def definir_lambda(self, lambda_: float) -> None:
        """Define o custo ``-λ`` de cada corredor visitado."""
        indices = np.arange(len(self.pedidos), self.n_colunas, dtype=np.int32)
        custos = np.full(len(self.corredores), -lambda_, dtype=np.float64)
        self._highs.changeColsCost(len(self.corredores), indices, custos)

    def sugerir_solucao(self, solucao: Solucao) -> None:
        """Informa ao HiGHS uma solução inicial (*warm start*).

        Pedidos e corredores fora do modelo são ignorados.
        """
        pedidos = set(solucao.pedidos)
        corredores = set(solucao.corredores)
        valores = [1.0 if o in pedidos else 0.0 for o in self.pedidos]
        valores += [1.0 if a in corredores else 0.0 for a in self.corredores]
        sugestao = highspy.HighsSolution()
        sugestao.col_value = valores
        sugestao.value_valid = True
        self._highs.setSolution(sugestao)

    def fixar_numero_de_corredores(self, k: int) -> None:
        """Exige exatamente ``k`` corredores visitados (``Σ_a y_a = k``)."""
        if self._linha_numero_corredores is None:
            n = len(self.corredores)
            indices = np.arange(len(self.pedidos), self.n_colunas, dtype=np.int32)
            self._highs.addRow(k, k, n, indices, np.ones(n, dtype=np.float64))
            self._linha_numero_corredores = self._highs.getNumRow() - 1
        else:
            self._highs.changeRowBounds(self._linha_numero_corredores, k, k)

    def exigir_lb(self, exigir: bool) -> None:
        """Liga ou desliga a restrição (2); sem ela, a onda vazia é sempre viável."""
        self._highs.changeRowBounds(LINHA_TAMANHO_ONDA, self._lb if exigir else 0.0, self._ub)

    def relaxar_integralidade(self, relaxar: bool) -> None:
        """Alterna entre o PLI e a sua relaxação linear, com variáveis contínuas em [0, 1]."""
        tipo = highspy.HighsVarType.kContinuous if relaxar else highspy.HighsVarType.kInteger
        indices = np.arange(self.n_colunas, dtype=np.int32)
        tipos = np.full(self.n_colunas, int(tipo), dtype=np.uint8)
        self._highs.changeColsIntegrality(self.n_colunas, indices, tipos)

    def valores_dos_corredores(self) -> dict[int, float]:
        """Valor de cada ``y_a`` na última resolução (fracionário na relaxação linear)."""
        valores = self._highs.getSolution().col_value[len(self.pedidos) :]
        return dict(zip(self.corredores, valores, strict=True))

    def resolver(self, tempo_limite: float) -> ResultadoPLI:
        """Resolve o subproblema para o ``λ`` atual.

        Args:
            tempo_limite: Segundos disponíveis para o HiGHS.

        Returns:
            A melhor solução inteira, se ela foi provada ótima e o limitante de ``F(λ)``.
        """
        self._highs.setOptionValue("time_limit", tempo_limite)
        self._highs.run()
        info = self._highs.getInfo()
        otimo = self._highs.getModelStatus() == highspy.HighsModelStatus.kOptimal
        tem_solucao = info.primal_solution_status == highspy.SolutionStatus.kSolutionStatusFeasible
        solucao = self._ler_solucao() if tem_solucao else None
        return ResultadoPLI(solucao, otimo, info.mip_dual_bound)

    def _ler_solucao(self) -> Solucao:
        """Converte os valores das variáveis do HiGHS em uma solução."""
        valores = self._highs.getSolution().col_value
        n_pedidos = len(self.pedidos)
        return Solucao(
            _selecionados(self.pedidos, valores[:n_pedidos]),
            _selecionados(self.corredores, valores[n_pedidos:]),
        )


def _selecionados(indices: list[int], valores: Sequence[float]) -> list[int]:
    """Filtra os índices cujas variáveis binárias valem 1 na solução."""
    return [
        indice for indice, valor in zip(indices, valores, strict=True) if valor > LIMIAR_BINARIO
    ]


def _montar_lp(
    instancia: Instancia, pedidos: list[int], corredores: list[int], com_cobertura: bool
) -> highspy.HighsLp:
    """Monta o modelo em formato de matriz esparsa por colunas, com ``λ = 0``."""
    demanda = demanda_por_item(instancia, pedidos)
    linha_item = {item: LINHA_TAMANHO_ONDA + 1 + k for k, item in enumerate(sorted(demanda))}
    linhas_cobertura = (
        _linhas_de_cobertura(instancia, pedidos, primeira_linha=1 + len(linha_item))
        if com_cobertura
        else {}
    )

    colunas = [_coluna_pedido(instancia, o, linha_item, linhas_cobertura) for o in pedidos]
    colunas += [
        _coluna_corredor(instancia, a, linha_item, demanda, linhas_cobertura) for a in corredores
    ]
    n_linhas = 1 + len(linha_item) + sum(len(linhas) for linhas in linhas_cobertura.values())

    lp = highspy.HighsLp()
    lp.num_col_ = len(colunas)
    lp.num_row_ = n_linhas
    lp.sense_ = highspy.ObjSense.kMaximize
    lp.col_cost_ = np.array(
        [instancia.unidades_pedido[o] for o in pedidos] + [0.0] * len(corredores), dtype=np.float64
    )
    lp.col_lower_ = np.zeros(len(colunas))
    lp.col_upper_ = np.ones(len(colunas))
    # Os atributos do HighsLp devolvem cópias: os vetores são montados antes da atribuição.
    limites_inferiores = np.full(n_linhas, -highspy.kHighsInf)
    limites_superiores = np.zeros(n_linhas)
    limites_inferiores[LINHA_TAMANHO_ONDA] = instancia.lb
    limites_superiores[LINHA_TAMANHO_ONDA] = instancia.ub
    lp.row_lower_ = limites_inferiores
    lp.row_upper_ = limites_superiores
    _preencher_matriz(lp, colunas)
    lp.integrality_ = [highspy.HighsVarType.kInteger] * len(colunas)
    return lp


def _linhas_de_cobertura(
    instancia: Instancia, pedidos: list[int], primeira_linha: int
) -> dict[int, dict[int, int]]:
    """Numera uma linha de cobertura para cada par (pedido, item).

    Returns:
        ``linhas[item][o]`` = linha da restrição ``x_o ≤ Σ_{a ∈ A_i} y_a``.
    """
    linhas: dict[int, dict[int, int]] = defaultdict(dict)
    proxima = primeira_linha
    for o in pedidos:
        for item in instancia.pedidos[o]:
            linhas[item][o] = proxima
            proxima += 1
    return linhas


def _coluna_pedido(
    instancia: Instancia,
    pedido: int,
    linha_item: dict[int, int],
    linhas_cobertura: dict[int, dict[int, int]],
) -> Coluna:
    """Coeficientes de ``x_o``: unidades na onda, demanda de cada item e cobertura."""
    coluna: Coluna = [(LINHA_TAMANHO_ONDA, instancia.unidades_pedido[pedido])]
    for item, unidades in instancia.pedidos[pedido].items():
        coluna.append((linha_item[item], unidades))
        if item in linhas_cobertura:
            coluna.append((linhas_cobertura[item][pedido], 1.0))
    return coluna


def _coluna_corredor(
    instancia: Instancia,
    corredor: int,
    linha_item: dict[int, int],
    demanda: dict[int, int],
    linhas_cobertura: dict[int, dict[int, int]],
) -> Coluna:
    """Coeficientes de ``y_a``: oferta apertada de cada item e cobertura dos pedidos."""
    coluna: Coluna = []
    for item, unidades in instancia.corredores[corredor].items():
        if item not in linha_item:
            continue
        coluna.append((linha_item[item], -min(unidades, demanda[item])))
        coluna.extend((linha, -1.0) for linha in linhas_cobertura.get(item, {}).values())
    return coluna


def _preencher_matriz(lp: highspy.HighsLp, colunas: list[Coluna]) -> None:
    """Grava as colunas no formato esparso por colunas (CSC) do HiGHS."""
    inicios = np.cumsum([0] + [len(coluna) for coluna in colunas], dtype=np.int32)
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = inicios
    lp.a_matrix_.index_ = np.array(
        [linha for coluna in colunas for linha, _ in coluna], dtype=np.int32
    )
    lp.a_matrix_.value_ = np.array(
        [valor for coluna in colunas for _, valor in coluna], dtype=np.float64
    )
