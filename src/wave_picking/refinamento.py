"""Melhorias aplicáveis a qualquer solução, independentemente de como foi gerada."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from .avaliacao import demanda_por_item
from .instancia import Instancia, MapaItens
from .solucao import Solucao


def remover_corredores_redundantes(instancia: Instancia, solucao: Solucao) -> Solucao:
    """Remove corredores cujo estoque não é necessário para atender a onda.

    Os pedidos não mudam, então as restrições (2) e (3) continuam valendo, e um
    corredor só sai se os demais ainda cobrirem a demanda de todos os seus itens
    (restrição 4). Cada remoção aumenta o objetivo. Tenta-se primeiro remover os
    corredores que menos contribuem para a demanda da onda.

    Args:
        instancia: Instância do problema.
        solucao: Solução a refinar.

    Returns:
        Nova solução com os mesmos pedidos e os corredores restantes, na ordem
        original.
    """
    demanda = demanda_por_item(instancia, set(solucao.pedidos))
    corredores = list(dict.fromkeys(solucao.corredores))
    oferta = _oferta_por_item(instancia, corredores)

    removidos: set[int] = set()
    for a in sorted(corredores, key=lambda a: (_contribuicao(instancia.corredores[a], demanda), a)):
        if _pode_remover(instancia.corredores[a], oferta, demanda):
            _descontar(instancia.corredores[a], oferta)
            removidos.add(a)

    return Solucao(list(solucao.pedidos), [a for a in corredores if a not in removidos])


def completar_pedidos(
    instancia: Instancia, solucao: Solucao, candidatos_em_ordem: Iterable[int]
) -> Solucao:
    """Acrescenta à onda os pedidos que ainda cabem nos corredores já visitados.

    Os corredores não mudam, então cada pedido acrescentado aumenta o numerador do
    objetivo sem aumentar o denominador. Um pedido entra se o estoque ainda não
    consumido dos corredores cobre todos os seus itens (restrição 4) e se o total
    continua dentro de ``UB`` (restrição 3). Com a onda vazia, escolhe os pedidos
    do zero para um conjunto de corredores.

    Args:
        instancia: Instância do problema.
        solucao: Solução a completar; os seus pedidos são mantidos.
        candidatos_em_ordem: Pedidos que podem entrar, na ordem em que são tentados.

    Returns:
        Nova solução com os mesmos corredores e os pedidos acrescentados ao final.
    """
    pedidos = list(dict.fromkeys(solucao.pedidos))
    corredores = list(dict.fromkeys(solucao.corredores))
    estoque_livre = _oferta_por_item(instancia, corredores)
    for item, unidades in demanda_por_item(instancia, pedidos).items():
        estoque_livre[item] -= unidades

    unidades_onda = sum(instancia.unidades_pedido[o] for o in pedidos)
    na_onda = set(pedidos)
    for o in candidatos_em_ordem:
        if o in na_onda or unidades_onda + instancia.unidades_pedido[o] > instancia.ub:
            continue
        if _cabe_no_estoque(instancia.pedidos[o], estoque_livre):
            _descontar(instancia.pedidos[o], estoque_livre)
            pedidos.append(o)
            na_onda.add(o)
            unidades_onda += instancia.unidades_pedido[o]

    return Solucao(pedidos, corredores)


def _cabe_no_estoque(pedido: MapaItens, estoque_livre: MapaItens) -> bool:
    """Indica se o estoque livre cobre todos os itens do pedido."""
    return all(unidades <= estoque_livre.get(item, 0) for item, unidades in pedido.items())


def _oferta_por_item(instancia: Instancia, corredores: list[int]) -> MapaItens:
    """Soma o estoque de cada item nos corredores dados."""
    oferta: MapaItens = defaultdict(int)
    for a in corredores:
        for item, unidades in instancia.corredores[a].items():
            oferta[item] += unidades
    return oferta


def _contribuicao(corredor: MapaItens, demanda: MapaItens) -> int:
    """Unidades do corredor que podem atender a demanda da onda."""
    return sum(min(unidades, demanda.get(item, 0)) for item, unidades in corredor.items())


def _pode_remover(corredor: MapaItens, oferta: MapaItens, demanda: MapaItens) -> bool:
    """Indica se a oferta sem o corredor ainda cobre a demanda de todos os seus itens."""
    return all(
        oferta[item] - unidades >= demanda.get(item, 0) for item, unidades in corredor.items()
    )


def _descontar(retirado: MapaItens, saldo: MapaItens) -> None:
    """Subtrai do saldo, item a item, as unidades retiradas (corredor ou pedido)."""
    for item, unidades in retirado.items():
        saldo[item] -= unidades
