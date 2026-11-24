"""Representação e leitura/escrita de soluções.

Formato de saída (idêntico ao exigido pelo checker oficial):
    nº de pedidos selecionados
    um índice de pedido por linha
    nº de corredores visitados
    um índice de corredor por linha
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Solucao:
    pedidos: list[int]
    corredores: list[int]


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
