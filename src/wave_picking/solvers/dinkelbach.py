"""Algoritmo de Dinkelbach com PLI para maximizar unidades por corredor.

O objetivo ``N(x) / D(y)`` (unidades / corredores) é fracionário. O método de
Dinkelbach o troca por uma sequência de problemas lineares: para ``λ`` igual à
razão da melhor solução conhecida, resolve-se

    F(λ) = max N(x) - λ D(y)

com as mesmas restrições (ver :mod:`wave_picking.pli`). Se ``F(λ) > 0``, a solução
encontrada tem razão maior que ``λ`` e se torna a nova referência; se ``F(λ) = 0``,
nenhuma solução supera ``λ`` e ela é ótima. A razão cresce a cada iteração e, em
geral, poucas iterações bastam.

Na prática o PLI das instâncias grandes não é resolvido até o fim no tempo
disponível. Por isso cada iteração tem um tempo máximo, para que ``λ`` suba assim que
o HiGHS encontra uma solução melhor. Se uma iteração esgota esse tempo sem melhorar,
a seguinte recebe todo o tempo restante; o método para quando o HiGHS prova que
``λ`` é ótimo ou o tempo acaba. A resposta nunca é pior que a solução inicial.
"""

from __future__ import annotations

import logging
import time

from ..avaliacao import avaliar
from ..instancia import Instancia
from ..pli import ModeloParametrico, ResultadoPLI
from ..preprocessamento import Preprocessamento, preprocessar
from ..refinamento import completar_pedidos, remover_corredores_redundantes
from ..solucao import Solucao
from .base import Solver

TEMPO_LIMITE_PADRAO = 300.0
"""Segundos para as iterações do PLI, além do tempo gasto pelo solver inicial."""

TEMPO_POR_ITERACAO_PADRAO = 60.0
"""Segundos máximos de cada resolução do subproblema ``F(λ)``."""

LIMITE_PARES_COBERTURA_PADRAO = 30_000
"""Pares (pedido, item) acima dos quais as restrições de cobertura são omitidas."""

TOLERANCIA_MELHORIA = 1e-9
"""Aumento mínimo da razão para que uma solução substitua a atual."""

logger = logging.getLogger(__name__)


class Dinkelbach:
    """Dinkelbach com o subproblema resolvido por PLI, a partir de outro solver.

    Attributes:
        solver_inicial: Solver que fornece a primeira solução (e o primeiro ``λ``).
        tempo_limite: Segundos para as iterações do PLI.
        tempo_por_iteracao: Segundos máximos de cada iteração.
        limite_pares_cobertura: Tamanho máximo para incluir as restrições de cobertura.
    """

    def __init__(
        self,
        solver_inicial: Solver,
        tempo_limite: float = TEMPO_LIMITE_PADRAO,
        tempo_por_iteracao: float = TEMPO_POR_ITERACAO_PADRAO,
        limite_pares_cobertura: int = LIMITE_PARES_COBERTURA_PADRAO,
    ) -> None:
        """Configura o método.

        Args:
            solver_inicial: Solver que fornece a primeira solução.
            tempo_limite: Segundos para as iterações do PLI.
            tempo_por_iteracao: Segundos máximos de cada iteração.
            limite_pares_cobertura: Pares (pedido, item) acima dos quais as restrições
                de cobertura são omitidas.

        Raises:
            ValueError: Se algum tempo for negativo.
        """
        if tempo_limite < 0 or tempo_por_iteracao < 0:
            raise ValueError("os tempos do Dinkelbach devem ser não negativos")
        self.solver_inicial = solver_inicial
        self.tempo_limite = tempo_limite
        self.tempo_por_iteracao = tempo_por_iteracao
        self.limite_pares_cobertura = limite_pares_cobertura

    def resolver(self, instancia: Instancia) -> Solucao:
        """Melhora a solução inicial por iterações de Dinkelbach.

        Args:
            instancia: Instância do problema.

        Returns:
            A melhor solução encontrada; a inicial, se ela for inviável ou se o PLI
            não a melhorar.
        """
        melhor = self.solver_inicial.resolver(instancia)
        if not avaliar(instancia, melhor).viavel:
            return melhor

        prazo = time.perf_counter() + self.tempo_limite
        preprocessamento = preprocessar(instancia)
        modelo = ModeloParametrico(
            instancia,
            preprocessamento.pedidos_candidatos,
            preprocessamento.corredores_uteis,
            self._usar_cobertura(instancia, preprocessamento),
        )
        tempo_iteracao = self.tempo_por_iteracao
        while (restante := prazo - time.perf_counter()) > 0:
            tempo = min(restante, tempo_iteracao)
            otimo, melhorada = self._iterar(instancia, preprocessamento, modelo, melhor, tempo)
            if melhorada is not None:
                melhor = melhorada
            elif otimo or tempo >= restante:
                break
            else:
                tempo_iteracao = restante
        return melhor

    def _usar_cobertura(self, instancia: Instancia, preprocessamento: Preprocessamento) -> bool:
        """Inclui as restrições de cobertura só quando o modelo continua pequeno."""
        pares = sum(len(instancia.pedidos[o]) for o in preprocessamento.pedidos_candidatos)
        return pares <= self.limite_pares_cobertura

    def _iterar(
        self,
        instancia: Instancia,
        preprocessamento: Preprocessamento,
        modelo: ModeloParametrico,
        atual: Solucao,
        tempo: float,
    ) -> tuple[bool, Solucao | None]:
        """Resolve ``F(λ)`` com ``λ`` = razão de ``atual``.

        Returns:
            Se o HiGHS provou a otimalidade do subproblema e uma solução de razão
            maior que ``λ``, ou ``None`` se não foi encontrada.
        """
        lambda_ = avaliar(instancia, atual).objetivo
        modelo.definir_lambda(lambda_)
        modelo.sugerir_solucao(atual)
        resultado = modelo.resolver(tempo)
        candidata = _refinar(instancia, preprocessamento, resultado)
        avaliacao = avaliar(instancia, candidata) if candidata is not None else None
        _registrar(instancia, lambda_, resultado, avaliacao.objetivo if avaliacao else None)

        if avaliacao is None or not avaliacao.viavel:
            return resultado.otimo, None
        if avaliacao.objetivo <= lambda_ + TOLERANCIA_MELHORIA:
            return resultado.otimo, None
        return resultado.otimo, candidata


def _refinar(
    instancia: Instancia, preprocessamento: Preprocessamento, resultado: ResultadoPLI
) -> Solucao | None:
    """Completa a solução do PLI com os pedidos que cabem e retira corredores sobrando.

    Quando o PLI para pelo tempo, a solução pode não ser ótima para o ``λ``; os dois
    refinamentos só aumentam a razão e custam pouco.
    """
    if resultado.solucao is None:
        return None
    completa = completar_pedidos(instancia, resultado.solucao, preprocessamento.pedidos_candidatos)
    return remover_corredores_redundantes(instancia, completa)


def _registrar(
    instancia: Instancia, lambda_: float, resultado: ResultadoPLI, razao: float | None
) -> None:
    """Registra no log o andamento de uma iteração."""
    situacao = "ótimo" if resultado.otimo else "tempo esgotado"
    logger.info(
        "%s: λ=%.4f (%s, limitante de F=%.3f) -> razão %s",
        instancia.nome,
        lambda_,
        situacao,
        resultado.limitante,
        f"{razao:.4f}" if razao is not None else "sem solução",
    )
