"""GRASP: construtiva gulosa aleatorizada repetida, seguida de busca local.

O GRASP (*Greedy Randomized Adaptive Search Procedure*) tem duas fases:

1. **Construção (multi-start).** A construtiva gulosa por corredores é repetida
   enquanto continuar encontrando soluções melhores. Na primeira repetição ela é exatamente a
   :class:`~wave_picking.solvers.gulosa.GulosaPorCorredores`; nas demais, a oferta
   útil de cada corredor é reduzida em uma fração aleatória de até ``alfa`` antes
   da ordenação, o que embaralha corredores de oferta parecida, e a prioridade dos
   pedidos alterna entre índice, maiores primeiro e menores primeiro. Cada
   construção é completada com os pedidos que ainda cabem nos seus corredores.
2. **Busca local.** A melhor construção é melhorada pela
   :class:`~wave_picking.busca_local.BuscaLocalPorCorredores`. Quando a busca para
   em um ótimo local, ela recomeça a partir de uma nova construção aleatorizada.

**Critério de parada.** Cada fase termina quando passa ``paciencia`` segundos sem
encontrar uma solução melhor (estagnação). O ``tempo_limite`` é apenas um teto de
segurança, abaixo dos 10 minutos do desafio: nas instâncias fáceis o método termina
em poucos segundos.

Como a primeira construção é a gulosa original e só soluções melhores substituem a
atual, o GRASP nunca devolve uma solução pior que a da gulosa.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ..avaliacao import Avaliacao, avaliar
from ..busca_local import BuscaLocalPorCorredores
from ..instancia import Instancia
from ..preprocessamento import preprocessar
from ..refinamento import completar_pedidos
from ..solucao import Solucao
from .gulosa import (
    PrioridadePedido,
    construir_onda,
    maiores_primeiro,
    menores_primeiro,
    oferta_util_por_corredor,
    ordenar_por_oferta_util,
    por_indice,
)

TEMPO_LIMITE_PADRAO = 570.0
"""Teto de segundos por instância: o desafio permitia 600, e a folga cobre a leitura."""

PACIENCIA_PADRAO = 10.0
"""Segundos sem melhoria após os quais cada fase é encerrada."""

ALFAS = (0.1, 0.2, 0.3, 0.5)
"""Intensidades de aleatorização sorteadas a cada construção."""

TAMANHO_VIZINHANCA_PADRAO = 20
"""Corredores de fora considerados pela busca local (ver ``BuscaLocalPorCorredores``)."""

PRIORIDADES: tuple[Callable[[Instancia], PrioridadePedido], ...] = (
    por_indice,
    maiores_primeiro,
    menores_primeiro,
)
"""Critérios de entrada dos pedidos, alternados entre as construções."""


class Grasp:
    """Multi-start da construtiva gulosa aleatorizada, seguido de busca local.

    Attributes:
        tempo_limite: Teto de segundos para resolver cada instância.
        paciencia: Segundos sem melhoria após os quais cada fase é encerrada.
        semente: Semente do gerador de números aleatórios.
        tamanho_vizinhanca: Corredores de fora considerados pela busca local.
    """

    def __init__(
        self,
        tempo_limite: float = TEMPO_LIMITE_PADRAO,
        paciencia: float = PACIENCIA_PADRAO,
        semente: int = 0,
        tamanho_vizinhanca: int = TAMANHO_VIZINHANCA_PADRAO,
    ) -> None:
        """Configura o GRASP.

        Args:
            tempo_limite: Teto de segundos para resolver cada instância.
            paciencia: Segundos sem melhoria após os quais cada fase é encerrada.
            semente: Semente do gerador de números aleatórios.
            tamanho_vizinhanca: Corredores de fora considerados pela busca local.

        Raises:
            ValueError: Se o tempo limite ou a paciência forem negativos.
        """
        if tempo_limite < 0:
            raise ValueError(f"tempo_limite deve ser não negativo, recebido {tempo_limite}")
        if paciencia < 0:
            raise ValueError(f"paciencia deve ser não negativa, recebido {paciencia}")
        self.tempo_limite = tempo_limite
        self.paciencia = paciencia
        self.semente = semente
        self.tamanho_vizinhanca = tamanho_vizinhanca

    def resolver(self, instancia: Instancia) -> Solucao:
        """Executa as duas fases do GRASP até a estagnação ou o tempo limite.

        Args:
            instancia: Instância do problema.

        Returns:
            A melhor solução encontrada. Se nenhuma for viável (``LB``
            inalcançável), a resposta da primeira construção.
        """
        prazo = time.perf_counter() + self.tempo_limite
        gerador = random.Random(self.semente)
        contexto = _Contexto.criar(instancia)
        melhor = _Incumbente(instancia)

        melhor.considerar(contexto.construir(contexto.ordem_gulosa, repeticao=0))
        repeticao = 1
        while self._continuar(melhor, prazo):
            ordem = contexto.ordem_aleatorizada(gerador.choice(ALFAS), gerador)
            melhor.considerar(contexto.construir(ordem, repeticao))
            repeticao += 1

        if not melhor.avaliacao.viavel:
            return melhor.solucao
        busca = BuscaLocalPorCorredores(
            instancia,
            contexto.candidatos_menores_primeiro,
            contexto.ordem_gulosa,
            self.tamanho_vizinhanca,
            gerador,
        )
        melhor.renovar_paciencia()
        partida = melhor.solucao
        while self._continuar(melhor, prazo):
            melhor.considerar(busca.melhorar(partida, prazo))
            ordem = contexto.ordem_aleatorizada(gerador.choice(ALFAS), gerador)
            partida = contexto.construir(ordem, repeticao)
            repeticao += 1
        return melhor.solucao

    def _continuar(self, melhor: _Incumbente, prazo: float) -> bool:
        """Indica se a fase atual continua: há tempo e a última melhoria é recente."""
        agora = time.perf_counter()
        return agora < prazo and agora - melhor.instante_ultima_melhoria < self.paciencia


@dataclass(frozen=True)
class _Contexto:
    """Dados da instância calculados uma vez e reutilizados em todas as construções.

    Attributes:
        instancia: Instância do problema.
        candidatos: Pedidos candidatos (ver ``Preprocessamento``).
        candidatos_menores_primeiro: Os mesmos pedidos, do menor para o maior.
        oferta: Oferta útil de cada corredor útil.
        ordem_gulosa: Corredores úteis por oferta decrescente (ordem da gulosa original).
    """

    instancia: Instancia
    candidatos: list[int]
    candidatos_menores_primeiro: list[int]
    oferta: dict[int, int]
    ordem_gulosa: list[int]

    @staticmethod
    def criar(instancia: Instancia) -> _Contexto:
        """Pré-processa a instância e calcula as ordens usadas pelo GRASP."""
        preprocessamento = preprocessar(instancia)
        candidatos = preprocessamento.pedidos_candidatos
        oferta = oferta_util_por_corredor(instancia, preprocessamento)
        return _Contexto(
            instancia,
            candidatos,
            sorted(candidatos, key=menores_primeiro(instancia)),
            oferta,
            ordenar_por_oferta_util(instancia, preprocessamento),
        )

    def ordem_aleatorizada(self, alfa: float, gerador: random.Random) -> list[int]:
        """Ordena os corredores pela oferta útil reduzida em até ``alfa`` (aleatoriamente)."""
        chave = {a: oferta * (1 - alfa * gerador.random()) for a, oferta in self.oferta.items()}
        return sorted(chave, key=lambda a: (-chave[a], a))

    def construir(self, ordem_corredores: Sequence[int], repeticao: int) -> Solucao:
        """Executa uma construção e completa a onda com os pedidos que ainda cabem.

        A prioridade dos pedidos alterna conforme o número da repetição; a
        repetição 0 usa a prioridade por índice, como a gulosa original.
        """
        prioridade = PRIORIDADES[repeticao % len(PRIORIDADES)](self.instancia)
        solucao = construir_onda(self.instancia, self.candidatos, ordem_corredores, prioridade)
        return completar_pedidos(self.instancia, solucao, self.candidatos_menores_primeiro)


class _Incumbente:
    """Melhor solução encontrada até o momento (a viável de maior objetivo)."""

    def __init__(self, instancia: Instancia) -> None:
        """Começa sem solução; a primeira considerada é sempre aceita."""
        self._instancia = instancia
        self._melhor: tuple[Solucao, Avaliacao] | None = None
        self.instante_ultima_melhoria = time.perf_counter()

    @property
    def solucao(self) -> Solucao:
        """Melhor solução considerada."""
        return self._atual()[0]

    @property
    def avaliacao(self) -> Avaliacao:
        """Avaliação da melhor solução considerada."""
        return self._atual()[1]

    def considerar(self, candidata: Solucao) -> None:
        """Substitui a incumbente se a candidata for melhor.

        Uma solução viável sempre supera uma inviável; entre soluções do mesmo
        tipo, vence a de maior objetivo.
        """
        avaliacao = avaliar(self._instancia, candidata)
        if self._melhor is None or _chave(avaliacao) > _chave(self._melhor[1]):
            self._melhor = (candidata, avaliacao)
            self.renovar_paciencia()

    def renovar_paciencia(self) -> None:
        """Reinicia a contagem de estagnação (no início de cada fase e a cada melhoria)."""
        self.instante_ultima_melhoria = time.perf_counter()

    def _atual(self) -> tuple[Solucao, Avaliacao]:
        """Devolve a incumbente, exigindo que alguma solução já tenha sido considerada."""
        if self._melhor is None:
            raise RuntimeError("nenhuma solução foi considerada ainda")
        return self._melhor


def _chave(avaliacao: Avaliacao) -> tuple[bool, float]:
    """Critério de comparação: viabilidade primeiro, depois o objetivo."""
    return avaliacao.viavel, avaliacao.objetivo
