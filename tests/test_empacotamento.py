"""Testes da escolha ótima dos pedidos para corredores fixos."""

from __future__ import annotations

from dataclasses import replace

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.empacotamento import empacotar_otimo, pedidos_atendiveis

TEMPO_LIMITE_TESTE = 10.0


def test_pedidos_atendiveis_exigem_todos_os_itens(instancia_exemplo: Instancia) -> None:
    """O corredor 1 não tem o item 3, pedido pelos pedidos 1 e 3; o corredor 3 tem."""
    assert pedidos_atendiveis(instancia_exemplo, range(5), [1]) == [0, 2, 4]
    assert pedidos_atendiveis(instancia_exemplo, range(5), [1, 3]) == [0, 1, 2, 3, 4]


def test_encontra_a_onda_otima_dos_corredores_1_e_3(instancia_exemplo: Instancia) -> None:
    """Com os corredores da solução ótima, o PLI recupera os pedidos 0, 1, 2 e 4."""
    solucao = empacotar_otimo(instancia_exemplo, range(5), [1, 3], TEMPO_LIMITE_TESTE)
    assert solucao == Solucao([0, 1, 2, 4], [1, 3])
    assert avaliar(instancia_exemplo, solucao).objetivo == 5


def test_sem_onda_que_atinja_lb_devolve_none(instancia_exemplo: Instancia) -> None:
    """Só o corredor 1 tem estoque apenas para o pedido 4 (1 unidade), abaixo de LB = 5."""
    assert empacotar_otimo(instancia_exemplo, range(5), [1], TEMPO_LIMITE_TESTE) is None


def test_respeita_ub(instancia_exemplo: Instancia) -> None:
    """Com UB = 6, a onda dos corredores 1 e 3 fica limitada a 6 unidades."""
    instancia = replace(instancia_exemplo, ub=6)
    solucao = empacotar_otimo(instancia, range(5), [1, 3], TEMPO_LIMITE_TESTE)
    assert solucao is not None
    assert avaliar(instancia, solucao).unidades == 6
