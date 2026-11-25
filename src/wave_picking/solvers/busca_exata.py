"""Busca local sobre os corredores com escolha ótima dos pedidos.

Parte da solução de outro solver e procura, entre os conjuntos de corredores
vizinhos, um de razão maior. A vizinhança tem três movimentos (ver
:class:`~wave_picking.busca_local.Movimento`), percorridos nesta ordem:

1. **retirar** um corredor visitado;
2. **trocar** um corredor visitado por um de fora;
3. **acrescentar** um corredor de fora.

Os corredores de fora considerados são os de maior oferta útil. A diferença em
relação à :class:`~wave_picking.busca_local.BuscaLocalPorCorredores` é a avaliação
de cada vizinho: os pedidos são escolhidos pelo PLI de
:func:`~wave_picking.empacotamento.empacotar_otimo`, e não de forma gulosa. Isso
permite, por exemplo, retirar um corredor e ainda assim atingir ``LB`` com outra
combinação de pedidos, o que a escolha gulosa raramente encontra.

A busca aceita o primeiro vizinho melhor (*first improvement*) e termina em um
ótimo local ou quando o tempo acaba. Nunca devolve algo pior que a solução inicial.
"""

from __future__ import annotations

import time
from collections.abc import Iterator, Sequence

from ..avaliacao import avaliar
from ..busca_local import Movimento
from ..empacotamento import empacotar_otimo
from ..instancia import Instancia
from ..preprocessamento import preprocessar
from ..refinamento import remover_corredores_redundantes
from ..solucao import Solucao
from .base import Solver
from .gulosa import ordenar_por_oferta_util

TEMPO_LIMITE_PADRAO = 200.0
"""Segundos para a busca, além do tempo gasto pelo solver inicial."""

TAMANHO_VIZINHANCA_PADRAO = 60
"""Corredores de fora (os de maior oferta útil) considerados em trocas e acréscimos.

Com 20, a busca parou em ótimos locais piores em b/0009, b/0011, x/0001 e x/0007;
com 60, todas melhoraram e o ótimo local ainda foi atingido em menos de 2 minutos.
"""

TEMPO_POR_EMPACOTAMENTO = 10.0
"""Segundos máximos do PLI que escolhe os pedidos de um vizinho."""

TOLERANCIA_MELHORIA = 1e-9
"""Aumento mínimo da razão para que um vizinho seja aceito."""


class BuscaLocalExata:
    """Busca local nos corredores, com os pedidos de cada vizinho escolhidos por PLI.

    Attributes:
        solver_inicial: Solver que fornece a solução de partida.
        tempo_limite: Segundos para a busca.
        tamanho_vizinhanca: Corredores de fora considerados em cada passo.
    """

    def __init__(
        self,
        solver_inicial: Solver,
        tempo_limite: float = TEMPO_LIMITE_PADRAO,
        tamanho_vizinhanca: int = TAMANHO_VIZINHANCA_PADRAO,
    ) -> None:
        """Configura a busca.

        Args:
            solver_inicial: Solver que fornece a solução de partida.
            tempo_limite: Segundos para a busca.
            tamanho_vizinhanca: Corredores de fora considerados em cada passo.

        Raises:
            ValueError: Se o tempo limite for negativo.
        """
        if tempo_limite < 0:
            raise ValueError(f"tempo_limite deve ser não negativo, recebido {tempo_limite}")
        self.solver_inicial = solver_inicial
        self.tempo_limite = tempo_limite
        self.tamanho_vizinhanca = tamanho_vizinhanca

    def resolver(self, instancia: Instancia) -> Solucao:
        """Melhora a solução inicial até um ótimo local ou até o tempo acabar.

        Args:
            instancia: Instância do problema.

        Returns:
            A melhor solução encontrada; a inicial, se ela for inviável.
        """
        inicial = self.solver_inicial.resolver(instancia)
        if not avaliar(instancia, inicial).viavel:
            return inicial
        prazo = time.perf_counter() + self.tempo_limite
        preprocessamento = preprocessar(instancia)
        busca = _Busca(
            instancia,
            preprocessamento.pedidos_candidatos,
            ordenar_por_oferta_util(instancia, preprocessamento),
            self.tamanho_vizinhanca,
            prazo,
        )
        return busca.executar(inicial)


class _Busca:
    """Estado de uma execução da busca em uma instância."""

    def __init__(
        self,
        instancia: Instancia,
        candidatos: Sequence[int],
        corredores_por_oferta: Sequence[int],
        tamanho_vizinhanca: int,
        prazo: float,
    ) -> None:
        """Guarda os dados da instância usados em todos os passos."""
        self._instancia = instancia
        self._candidatos = candidatos
        self._corredores_por_oferta = corredores_por_oferta
        self._tamanho_vizinhanca = tamanho_vizinhanca
        self._prazo = prazo
        self._avaliados: dict[frozenset[int], tuple[Solucao, float] | None] = {}

    def executar(self, inicial: Solucao) -> Solucao:
        """Aplica movimentos de melhoria a partir da solução inicial."""
        atual = (inicial, avaliar(self._instancia, inicial).objetivo)
        reempacotada = self._avaliar(list(dict.fromkeys(inicial.corredores)))
        if reempacotada is not None and reempacotada[1] > atual[1] + TOLERANCIA_MELHORIA:
            atual = reempacotada
        while (melhoria := self._primeira_melhoria(atual)) is not None:
            atual = melhoria
        return remover_corredores_redundantes(self._instancia, atual[0])

    def _primeira_melhoria(self, atual: tuple[Solucao, float]) -> tuple[Solucao, float] | None:
        """Devolve o primeiro vizinho de razão maior, ou ``None`` se não houver."""
        corredores = list(dict.fromkeys(atual[0].corredores))
        for movimento in self._vizinhanca(corredores):
            if time.perf_counter() >= self._prazo:
                return None
            vizinho = self._avaliar(movimento.aplicar(corredores))
            if vizinho is not None and vizinho[1] > atual[1] + TOLERANCIA_MELHORIA:
                return vizinho
        return None

    def _vizinhanca(self, corredores: list[int]) -> Iterator[Movimento]:
        """Gera retiradas, depois trocas e, por fim, acréscimos."""
        de_fora = self._corredores_de_fora(corredores)
        if len(corredores) > 1:
            yield from (Movimento(a, None) for a in corredores)
        yield from (Movimento(a, b) for b in de_fora for a in corredores)
        yield from (Movimento(None, b) for b in de_fora)

    def _corredores_de_fora(self, corredores: list[int]) -> list[int]:
        """Os corredores não visitados de maior oferta útil."""
        visitados = set(corredores)
        fora = (a for a in self._corredores_por_oferta if a not in visitados)
        return [a for a, _ in zip(fora, range(self._tamanho_vizinhanca), strict=False)]

    def _avaliar(self, corredores: list[int]) -> tuple[Solucao, float] | None:
        """Escolhe os pedidos ótimos dos corredores, guardando o resultado.

        Returns:
            A solução e a sua razão, ou ``None`` se os corredores não atingem ``LB``.
        """
        chave = frozenset(corredores)
        if chave not in self._avaliados:
            self._avaliados[chave] = self._empacotar(corredores)
        return self._avaliados[chave]

    def _empacotar(self, corredores: list[int]) -> tuple[Solucao, float] | None:
        """Resolve o PLI dos pedidos e confere a viabilidade da onda resultante."""
        tempo = min(TEMPO_POR_EMPACOTAMENTO, self._prazo - time.perf_counter())
        if tempo <= 0:
            return None
        solucao = empacotar_otimo(self._instancia, self._candidatos, corredores, tempo)
        if solucao is None:
            return None
        avaliacao = avaliar(self._instancia, solucao)
        return (solucao, avaliacao.objetivo) if avaliacao.viavel else None
