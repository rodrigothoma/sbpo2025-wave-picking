"""Verificação de viabilidade e cálculo do objetivo de soluções."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .instancia import Instancia
from .solucao import Solucao


@dataclass
class Avaliacao:
    viavel: bool
    objetivo: float
    unidades: int
    motivo: str = ""


def avaliar(inst: Instancia, sol: Solucao) -> Avaliacao:
    """Reproduz as regras do checker oficial (restrições 2, 3 e 4)."""
    pedidos = set(sol.pedidos)
    corredores = set(sol.corredores)
    unidades = sum(inst.unidades_pedido[o] for o in pedidos)
    objetivo = unidades / len(corredores) if corredores else 0.0

    if not inst.lb <= unidades <= inst.ub:
        return Avaliacao(False, objetivo, unidades, f"unidades={unidades} fora de [{inst.lb}, {inst.ub}]")

    demanda: dict[int, int] = defaultdict(int)
    for o in pedidos:
        for item, q in inst.pedidos[o].items():
            demanda[item] += q
    for item, q in demanda.items():
        oferta = sum(inst.corredores[a].get(item, 0) for a in corredores)
        if q > oferta:
            return Avaliacao(False, objetivo, unidades, f"item {item}: demanda {q} > oferta {oferta}")

    return Avaliacao(True, objetivo, unidades)
