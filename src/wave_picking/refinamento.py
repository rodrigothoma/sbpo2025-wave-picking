"""Melhorias aplicáveis a qualquer solução, independentemente de como foi gerada."""

from __future__ import annotations

from collections import defaultdict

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


def _descontar(corredor: MapaItens, oferta: MapaItens) -> None:
    """Retira da oferta o estoque do corredor removido."""
    for item, unidades in corredor.items():
        oferta[item] -= unidades
