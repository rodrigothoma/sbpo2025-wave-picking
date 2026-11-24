"""Redução da instância antes da otimização.

Identifica pedidos que não podem fazer parte de nenhuma onda viável, para que os
solvers trabalhem apenas com os candidatos. Os índices continuam sendo os da
instância original, de modo que nenhuma tradução é necessária ao gravar a solução.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .instancia import Instancia, MapaItens


@dataclass(frozen=True)
class Preprocessamento:
    """Resultado do pré-processamento de uma instância.

    Attributes:
        pedidos_candidatos: Pedidos que podem fazer parte de alguma onda viável,
            em ordem crescente de índice.
        estoque_total: ``estoque_total[i]`` = unidades do item ``i`` somadas em
            todos os corredores (itens sem estoque não aparecem).
    """

    pedidos_candidatos: list[int]
    estoque_total: MapaItens


def preprocessar(instancia: Instancia) -> Preprocessamento:
    """Calcula o estoque total e filtra os pedidos que nunca cabem em uma onda.

    Args:
        instancia: Instância do problema.

    Returns:
        Os pedidos candidatos e o estoque total por item.
    """
    estoque = estoque_total(instancia)
    candidatos = [
        o for o in range(instancia.n_pedidos) if pedido_cabe_em_alguma_onda(instancia, o, estoque)
    ]
    return Preprocessamento(candidatos, estoque)


def estoque_total(instancia: Instancia) -> MapaItens:
    """Soma o estoque de cada item em todos os corredores.

    Args:
        instancia: Instância do problema.

    Returns:
        Mapa item → unidades disponíveis no armazém inteiro.
    """
    estoque: MapaItens = defaultdict(int)
    for corredor in instancia.corredores:
        for item, unidades in corredor.items():
            estoque[item] += unidades
    return dict(estoque)


def pedido_cabe_em_alguma_onda(instancia: Instancia, pedido: int, estoque: MapaItens) -> bool:
    """Indica se o pedido pode pertencer a alguma onda viável.

    O pedido é descartado se sozinho já viola a restrição (3), com mais unidades
    que ``UB``, ou a restrição (4), pedindo mais unidades de um item do que existe
    mesmo visitando todos os corredores.

    Args:
        instancia: Instância do problema.
        pedido: Índice do pedido.
        estoque: Estoque total por item (ver :func:`estoque_total`).

    Returns:
        ``True`` se o pedido não viola sozinho nenhuma dessas restrições.
    """
    if instancia.unidades_pedido[pedido] > instancia.ub:
        return False
    return all(
        unidades <= estoque.get(item, 0) for item, unidades in instancia.pedidos[pedido].items()
    )
