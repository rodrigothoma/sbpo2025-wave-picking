"""Testes do pré-processamento de instâncias."""

from __future__ import annotations

from dataclasses import replace

import pytest

from wave_picking import Instancia
from wave_picking.preprocessamento import estoque_total, preprocessar


@pytest.fixture
def instancia_com_descartes() -> Instancia:
    """Instância pequena (LB = 1, UB = 8) com pedidos impossíveis e corredores inúteis.

    - Pedido 1 pede 5 unidades do item 1, mas só existem 4 no armazém.
    - Pedido 2 tem 10 unidades, acima do UB.
    - Corredor 2 só tem o item 3, que nenhum pedido pede.
    - Corredor 3 só tem o item 1, pedido apenas pelo pedido 1 (descartado).
    """
    pedidos = [{0: 2}, {1: 5}, {0: 1, 2: 9}, {2: 1}]
    corredores = [{0: 1, 1: 3}, {0: 2, 2: 1}, {3: 4}, {1: 1}]
    return Instancia("descartes", 4, pedidos, corredores, lb=1, ub=8)


def test_estoque_total_soma_todos_os_corredores(instancia_com_descartes: Instancia) -> None:
    """O estoque de cada item é a soma das unidades em todos os corredores."""
    assert estoque_total(instancia_com_descartes) == {0: 3, 1: 4, 2: 1, 3: 4}


def test_descarta_pedidos_acima_do_ub_ou_sem_estoque(instancia_com_descartes: Instancia) -> None:
    """Pedidos que violam sozinhos a restrição (3) ou (4) não são candidatos."""
    assert preprocessar(instancia_com_descartes).pedidos_candidatos == [0, 3]


def test_exemplo_do_enunciado_mantem_todos_os_pedidos(instancia_exemplo: Instancia) -> None:
    """No exemplo do enunciado todo pedido cabe em alguma onda."""
    assert preprocessar(instancia_exemplo).pedidos_candidatos == [0, 1, 2, 3, 4]


def test_descarta_corredores_sem_itens_dos_candidatos(instancia_com_descartes: Instancia) -> None:
    """Corredores sem nenhum item pedido pelos candidatos não são úteis."""
    assert preprocessar(instancia_com_descartes).corredores_uteis == [0, 1]


def test_exemplo_do_enunciado_mantem_todos_os_corredores(instancia_exemplo: Instancia) -> None:
    """No exemplo do enunciado todo corredor tem algum item pedido."""
    assert preprocessar(instancia_exemplo).corredores_uteis == [0, 1, 2, 3, 4]


def test_lb_alcancavel_com_os_candidatos(instancia_com_descartes: Instancia) -> None:
    """Os candidatos somam 3 unidades, o suficiente para LB = 1."""
    assert not preprocessar(instancia_com_descartes).lb_inalcancavel


def test_detecta_lb_inalcancavel(instancia_com_descartes: Instancia) -> None:
    """Com LB = 4, nem todos os candidatos juntos (3 unidades) atingem o limite."""
    instancia = replace(instancia_com_descartes, lb=4)
    assert preprocessar(instancia).lb_inalcancavel
