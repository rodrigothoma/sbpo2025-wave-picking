"""Testes das melhorias aplicáveis a qualquer solução."""

from __future__ import annotations

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.refinamento import remover_corredores_redundantes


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
