"""Testes das melhorias aplicáveis a qualquer solução."""

from __future__ import annotations

from dataclasses import replace

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.refinamento import completar_pedidos, remover_corredores_redundantes


def test_remove_corredores_desnecessarios(instancia_exemplo: Instancia) -> None:
    """Com os pedidos 0 e 4, bastam os corredores 0 e 1 (solução do enunciado)."""
    solucao = Solucao([0, 4], [0, 1, 2, 3, 4])
    refinada = remover_corredores_redundantes(instancia_exemplo, solucao)
    assert refinada == Solucao([0, 4], [0, 1])
    assert avaliar(instancia_exemplo, refinada).viavel


def test_mantem_corredores_necessarios(instancia_exemplo: Instancia) -> None:
    """Na solução ótima do enunciado nenhum corredor pode sair."""
    solucao = Solucao([0, 1, 2, 4], [1, 3])
    assert remover_corredores_redundantes(instancia_exemplo, solucao) == solucao


def test_ignora_corredores_repetidos(instancia_exemplo: Instancia) -> None:
    """Corredores repetidos contam uma vez só e não aparecem duplicados na saída."""
    solucao = Solucao([0, 1, 2, 4], [1, 3, 1])
    assert remover_corredores_redundantes(instancia_exemplo, solucao).corredores == [1, 3]


def test_completar_escolhe_pedidos_do_zero(instancia_exemplo: Instancia) -> None:
    """Com os corredores 1 e 3 e a onda vazia, os pedidos que cabem formam o ótimo."""
    solucao = completar_pedidos(instancia_exemplo, Solucao([], [1, 3]), range(5))
    assert solucao == Solucao([0, 1, 2, 4], [1, 3])
    assert avaliar(instancia_exemplo, solucao).objetivo == 5


def test_completar_mantem_os_pedidos_da_onda(instancia_exemplo: Instancia) -> None:
    """Os pedidos já escolhidos ficam na frente e consomem estoque antes dos novos."""
    solucao = completar_pedidos(instancia_exemplo, Solucao([4], [1, 3]), range(5))
    assert solucao == Solucao([4, 0, 1, 2], [1, 3])


def test_completar_respeita_ub(instancia_exemplo: Instancia) -> None:
    """Com UB = 6, depois dos pedidos 0 (4 unidades) e 1 (2 unidades) nada mais cabe."""
    instancia = replace(instancia_exemplo, ub=6)
    solucao = completar_pedidos(instancia, Solucao([], [1, 3]), range(5))
    assert solucao.pedidos == [0, 1]
