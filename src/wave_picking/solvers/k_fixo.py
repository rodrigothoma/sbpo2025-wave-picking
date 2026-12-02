"""PLI com número fixo de corredores, restrito aos indicados pela relaxação linear.

Com ``k`` corredores fixos, maximizar a razão equivale a maximizar as unidades. O PLI
com todos os corredores é grande demais nas instâncias b e x, mas a sua relaxação
linear (variáveis contínuas) é resolvida em segundos e indica quais corredores são
promissores: os de maior ``y_a`` fracionário. O método:

1. resolve a relaxação com ``k`` = número de corredores da solução atual e ordena
   os corredores pelo valor de ``y_a``;
2. monta um conjunto com os ``tamanho_conjunto`` primeiros e os corredores atuais;
3. para ``k - 1``, ``k`` e ``k + 1``, resolve o PLI restrito a esse conjunto,
   maximizando unidades sem exigir ``LB`` (assim o HiGHS sempre tem uma solução);
4. fica com a melhor solução que atinge ``LB``, sem corredores redundantes.

O passo resolve casos em que os bons corredores têm pouca oferta útil global e ficam
fora da vizinhança da :class:`~wave_picking.solvers.busca_exata.BuscaLocalExata`.
Nunca devolve algo pior que a solução inicial.
"""

from __future__ import annotations

import time
from collections.abc import Sequence

from ..avaliacao import avaliar
from ..empacotamento import pedidos_atendiveis
from ..instancia import Instancia
from ..pli import ModeloParametrico
from ..preprocessamento import Preprocessamento, preprocessar
from ..refinamento import remover_corredores_redundantes
from ..solucao import Solucao
from .base import Solver

TEMPO_LIMITE_PADRAO = 180.0
"""Segundos para a relaxação e os PLIs, além do tempo gasto pelo solver inicial."""

TAMANHO_CONJUNTO_PADRAO = 20
"""Corredores mais bem colocados pela relaxação que entram no PLI restrito."""

VARIACOES_DE_K = (-1, 0, 1)
"""Números de corredores testados, relativos ao da solução atual."""

FRACAO_DO_TEMPO_PARA_RELAXACAO = 0.5
"""Parte do tempo limite reservada à relaxação linear com todos os corredores."""

TOLERANCIA_MELHORIA = 1e-9
"""Aumento mínimo da razão para que uma solução substitua a atual."""


class PliComKFixo:
    """Reescolhe os corredores por PLI com ``k`` fixo, guiado pela relaxação linear.

    Attributes:
        solver_inicial: Solver que fornece a solução de partida.
        tempo_limite: Segundos para a relaxação e os PLIs.
        tamanho_conjunto: Corredores da relaxação que entram no PLI restrito.
    """

    def __init__(
        self,
        solver_inicial: Solver,
        tempo_limite: float = TEMPO_LIMITE_PADRAO,
        tamanho_conjunto: int = TAMANHO_CONJUNTO_PADRAO,
    ) -> None:
        """Configura o método.

        Args:
            solver_inicial: Solver que fornece a solução de partida.
            tempo_limite: Segundos para a relaxação e os PLIs.
            tamanho_conjunto: Corredores da relaxação que entram no PLI restrito.

        Raises:
            ValueError: Se o tempo limite for negativo.
        """
        if tempo_limite < 0:
            raise ValueError(f"tempo_limite deve ser não negativo, recebido {tempo_limite}")
        self.solver_inicial = solver_inicial
        self.tempo_limite = tempo_limite
        self.tamanho_conjunto = tamanho_conjunto

    def resolver(self, instancia: Instancia) -> Solucao:
        """Testa ``k - 1``, ``k`` e ``k + 1`` corredores a partir da solução inicial.

        Args:
            instancia: Instância do problema.

        Returns:
            A melhor solução encontrada; a inicial, se ela for inviável ou não melhorar.
        """
        melhor = self.solver_inicial.resolver(instancia)
        avaliacao = avaliar(instancia, melhor)
        if not avaliacao.viavel or self.tempo_limite == 0:
            return melhor
        prazo = time.perf_counter() + self.tempo_limite
        preprocessamento = preprocessar(instancia)
        atuais = list(dict.fromkeys(melhor.corredores))
        tempo_relaxacao = self.tempo_limite * FRACAO_DO_TEMPO_PARA_RELAXACAO
        ordem = _ordenar_pela_relaxacao(instancia, preprocessamento, len(atuais), tempo_relaxacao)
        conjunto = sorted(set(ordem[: self.tamanho_conjunto]) | set(atuais))
        modelo = _modelo_restrito(instancia, preprocessamento, conjunto)

        for k in _numeros_de_corredores(len(atuais), len(conjunto)):
            restante = prazo - time.perf_counter()
            if restante <= 0:
                break
            candidata = _melhor_com_k(instancia, modelo, k, restante)
            if candidata is not None and _supera(instancia, candidata, melhor):
                melhor = candidata
        return melhor


def _supera(instancia: Instancia, candidata: Solucao, atual: Solucao) -> bool:
    """Indica se a candidata é viável e tem razão maior que a solução atual."""
    avaliacao = avaliar(instancia, candidata)
    limiar = avaliar(instancia, atual).objetivo + TOLERANCIA_MELHORIA
    return avaliacao.viavel and avaliacao.objetivo > limiar


def _numeros_de_corredores(k_atual: int, tamanho_conjunto: int) -> list[int]:
    """Valores de ``k`` testados, dentro de ``[1, tamanho_conjunto]``."""
    return [
        k_atual + variacao
        for variacao in VARIACOES_DE_K
        if 1 <= k_atual + variacao <= tamanho_conjunto
    ]


def _ordenar_pela_relaxacao(
    instancia: Instancia, preprocessamento: Preprocessamento, k: int, tempo_limite: float
) -> list[int]:
    """Ordena os corredores úteis pelo valor de ``y_a`` na relaxação com ``k`` fixo."""
    modelo = ModeloParametrico(
        instancia,
        preprocessamento.pedidos_candidatos,
        preprocessamento.corredores_uteis,
        com_cobertura=False,
    )
    modelo.fixar_numero_de_corredores(k)
    modelo.exigir_lb(False)
    modelo.relaxar_integralidade(True)
    modelo.resolver(tempo_limite)
    valores = modelo.valores_dos_corredores()
    return sorted(valores, key=lambda a: (-valores[a], a))


def _modelo_restrito(
    instancia: Instancia, preprocessamento: Preprocessamento, conjunto: Sequence[int]
) -> ModeloParametrico:
    """PLI que maximiza unidades com os corredores do conjunto, sem exigir ``LB``."""
    pedidos = pedidos_atendiveis(instancia, preprocessamento.pedidos_candidatos, conjunto)
    modelo = ModeloParametrico(instancia, pedidos, conjunto, com_cobertura=False)
    modelo.exigir_lb(False)
    return modelo


def _melhor_com_k(
    instancia: Instancia, modelo: ModeloParametrico, k: int, tempo_limite: float
) -> Solucao | None:
    """Resolve o PLI restrito com ``k`` corredores e retira os que sobrarem."""
    modelo.fixar_numero_de_corredores(k)
    resultado = modelo.resolver(tempo_limite)
    if resultado.solucao is None:
        return None
    return remover_corredores_redundantes(instancia, resultado.solucao)
