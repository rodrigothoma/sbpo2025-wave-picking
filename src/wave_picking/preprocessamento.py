"""Redução da instância antes da otimização.

Identifica pedidos que não podem fazer parte de nenhuma onda viável e corredores
que nunca ajudam a atendê-la, para que os solvers trabalhem apenas com eles. Os
índices continuam sendo os da instância original, de modo que nenhuma tradução é
necessária ao gravar a solução.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from .avaliacao import unidades_da_onda
from .instancia import Instancia, MapaItens


@dataclass(frozen=True)
class Preprocessamento:
    """Resultado do pré-processamento de uma instância.

    Attributes:
        pedidos_candidatos: Pedidos que podem fazer parte de alguma onda viável,
            em ordem crescente de índice.
        corredores_uteis: Corredores com algum item pedido pelos candidatos, em
            ordem crescente de índice. Os demais nunca estão em uma solução ótima:
            não ajudam na restrição (4) e aumentam o denominador do objetivo.
        estoque_total: ``estoque_total[i]`` = unidades do item ``i`` somadas em
            todos os corredores (itens sem estoque não aparecem).
        lb_inalcancavel: ``True`` se nem todos os candidatos juntos somam ``LB``
            unidades; nesse caso a instância não tem solução viável.
    """

    pedidos_candidatos: list[int]
    corredores_uteis: list[int]
    estoque_total: MapaItens
    lb_inalcancavel: bool


def preprocessar(instancia: Instancia) -> Preprocessamento:
    """Calcula o estoque total e filtra pedidos impossíveis e corredores inúteis.

    Args:
        instancia: Instância do problema.

    Returns:
        Os pedidos candidatos, os corredores úteis, o estoque total por item e
        se o ``LB`` é inalcançável.
    """
    estoque = estoque_total(instancia)
    candidatos = [
        o for o in range(instancia.n_pedidos) if pedido_cabe_em_alguma_onda(instancia, o, estoque)
    ]
    uteis = corredores_com_itens(instancia, itens_pedidos(instancia, candidatos))
    lb_inalcancavel = unidades_da_onda(instancia, candidatos) < instancia.lb
    return Preprocessamento(candidatos, uteis, estoque, lb_inalcancavel)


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


def itens_pedidos(instancia: Instancia, pedidos: Iterable[int]) -> set[int]:
    """Reúne os itens pedidos por pelo menos um dos pedidos.

    Args:
        instancia: Instância do problema.
        pedidos: Índices dos pedidos considerados.

    Returns:
        Conjunto dos itens pedidos.
    """
    return {item for o in pedidos for item in instancia.pedidos[o]}


def corredores_com_itens(instancia: Instancia, itens: set[int]) -> list[int]:
    """Lista os corredores que têm estoque de pelo menos um dos itens.

    Args:
        instancia: Instância do problema.
        itens: Itens de interesse.

    Returns:
        Índices dos corredores, em ordem crescente.
    """
    return [a for a, corredor in enumerate(instancia.corredores) if not itens.isdisjoint(corredor)]
