"""Representação, leitura/escrita e verificação de soluções.

Formato de saída (idêntico ao exigido pelo checker oficial):
    nº de pedidos selecionados
    um índice de pedido por linha
    nº de corredores visitados
    um índice de corredor por linha
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .instancia import Instancia


@dataclass
class Solucao:
    pedidos: list[int]
    corredores: list[int]


@dataclass
class Avaliacao:
    viavel: bool
    objetivo: float
    unidades: int
    motivo: str = ""


def ler_solucao(caminho: str | Path) -> Solucao:
    valores = [int(x) for x in Path(caminho).read_text().split()]
    n_ped = valores[0]
    pedidos = valores[1 : 1 + n_ped]
    n_cor = valores[1 + n_ped]
    corredores = valores[2 + n_ped : 2 + n_ped + n_cor]
    return Solucao(pedidos, corredores)


def escrever_solucao(sol: Solucao, caminho: str | Path) -> None:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    linhas = [str(len(sol.pedidos)), *map(str, sol.pedidos)]
    linhas += [str(len(sol.corredores)), *map(str, sol.corredores)]
    caminho.write_text("\n".join(linhas) + "\n")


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
