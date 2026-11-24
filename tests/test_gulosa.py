"""Testes da construtiva gulosa por abertura de corredores."""

from __future__ import annotations

from dataclasses import replace

import pytest

from wave_picking import Instancia, avaliar
from wave_picking.preprocessamento import preprocessar
from wave_picking.solvers import GulosaPorCorredores, Solver
from wave_picking.solvers.gulosa import ordenar_por_oferta_util


def test_ordena_corredores_pela_oferta_util(instancia_exemplo: Instancia) -> None:
    """Corredores 1 e 4 oferecem 6 unidades úteis; os demais, 5 (empate pelo índice)."""
    ordem = ordenar_por_oferta_util(instancia_exemplo, preprocessar(instancia_exemplo))
    assert ordem == [1, 4, 0, 2, 3]


def test_encontra_solucao_viavel_no_exemplo(instancia_exemplo: Instancia) -> None:
    """A construtiva devolve uma onda viável para o exemplo do enunciado."""
    solver: Solver = GulosaPorCorredores()
    avaliacao = avaliar(instancia_exemplo, solver.resolver(instancia_exemplo))
    assert avaliacao.viavel
    assert avaliacao.objetivo == pytest.approx(10 / 3)


def test_lb_inalcancavel_devolve_tudo_o_que_construiu(instancia_exemplo: Instancia) -> None:
    """Sem prefixo viável, a resposta usa todos os corredores abertos."""
    instancia = replace(instancia_exemplo, lb=100)
    solucao = GulosaPorCorredores().resolver(instancia)
    assert sorted(solucao.corredores) == [0, 1, 2, 3, 4]
    assert not avaliar(instancia, solucao).viavel
