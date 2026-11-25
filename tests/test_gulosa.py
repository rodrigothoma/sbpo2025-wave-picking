"""Testes da construtiva gulosa por abertura de corredores."""

from __future__ import annotations

from dataclasses import replace

import pytest

from wave_picking import Instancia, avaliar
from wave_picking.preprocessamento import preprocessar
from wave_picking.solvers import GulosaPorCorredores, Solver
from wave_picking.solvers.gulosa import (
    construir_onda,
    maiores_primeiro,
    menores_primeiro,
    ordenar_por_oferta_util,
    por_indice,
)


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


def test_lb_inalcancavel_devolve_a_onda_construida(instancia_exemplo: Instancia) -> None:
    """Sem prefixo viável, a resposta é a onda construída, sem corredores redundantes."""
    instancia = replace(instancia_exemplo, lb=100)
    solucao = GulosaPorCorredores().resolver(instancia)
    avaliacao = avaliar(instancia, solucao)
    assert not avaliacao.viavel
    assert avaliacao.motivo.startswith("unidades=")


def test_prioridades_ordenam_os_pedidos(instancia_exemplo: Instancia) -> None:
    """Unidades por pedido no exemplo: 4, 2, 3, 5 e 1."""
    pedidos = range(5)
    assert sorted(pedidos, key=por_indice(instancia_exemplo)) == [0, 1, 2, 3, 4]
    assert sorted(pedidos, key=maiores_primeiro(instancia_exemplo)) == [3, 0, 2, 1, 4]
    assert sorted(pedidos, key=menores_primeiro(instancia_exemplo)) == [4, 1, 2, 0, 3]


def test_construir_onda_segue_a_ordem_de_corredores(instancia_exemplo: Instancia) -> None:
    """Abrindo primeiro os corredores 1 e 3, a construção encontra o ótimo (5)."""
    solucao = construir_onda(
        instancia_exemplo, range(5), [1, 3, 0, 2, 4], por_indice(instancia_exemplo)
    )
    assert avaliar(instancia_exemplo, solucao).objetivo == 5
