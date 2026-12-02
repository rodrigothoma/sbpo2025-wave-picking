"""Testes da busca local por corredores."""

from __future__ import annotations

import random
import time

import pytest

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.busca_local import BuscaLocalPorCorredores, Movimento
from wave_picking.solvers import GulosaPorCorredores

PRAZO_FOLGADO = 10.0


def _busca(instancia: Instancia) -> BuscaLocalPorCorredores:
    """Busca com todos os pedidos e corredores do exemplo e semente fixa."""
    return BuscaLocalPorCorredores(instancia, range(5), [1, 4, 0, 2, 3], 2, random.Random(0))


def test_movimento_troca_um_corredor() -> None:
    """A troca retira um corredor e acrescenta outro, sem alterar a lista original."""
    corredores = [0, 2, 4]
    assert Movimento(2, 3).aplicar(corredores) == [0, 4, 3]
    assert Movimento(None, 1).aplicar(corredores) == [0, 2, 4, 1]
    assert Movimento(0, None).aplicar(corredores) == [2, 4]
    assert corredores == [0, 2, 4]


def test_melhora_a_gulosa_ate_um_otimo_local(instancia_exemplo: Instancia) -> None:
    """Partindo da gulosa (10/3), a busca para em 11/3, um ótimo local.

    O ótimo global (5, corredores 1 e 3) exigiria dois movimentos de uma vez; é por
    isso que o GRASP repete a construção a partir de ordens diferentes.
    """
    inicial = GulosaPorCorredores().resolver(instancia_exemplo)
    melhorada = _busca(instancia_exemplo).melhorar(inicial, time.perf_counter() + PRAZO_FOLGADO)
    avaliacao = avaliar(instancia_exemplo, melhorada)
    assert avaliacao.viavel
    assert avaliacao.objetivo == pytest.approx(11 / 3)


def test_prazo_esgotado_devolve_a_solucao_de_partida(instancia_exemplo: Instancia) -> None:
    """Sem tempo, nenhum movimento é tentado."""
    inicial = Solucao([0, 4], [0, 1])
    assert _busca(instancia_exemplo).melhorar(inicial, time.perf_counter()) == inicial
