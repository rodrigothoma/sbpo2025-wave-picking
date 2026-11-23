"""Leitura das instâncias no formato oficial do desafio.

Formato do arquivo:
    linha 1:            o i a                  (nº de pedidos, itens e corredores)
    próximas o linhas:  k  item1 qtd1 ... itemk qtdk   (um pedido por linha)
    próximas a linhas:  k  item1 qtd1 ... itemk qtdk   (um corredor por linha)
    última linha:       LB UB                  (limites do tamanho da onda)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Instancia:
    nome: str
    n_itens: int
    pedidos: list[dict[int, int]]    # pedidos[o][i] = u_oi
    corredores: list[dict[int, int]]  # corredores[a][i] = u_ai
    lb: int
    ub: int
    unidades_pedido: list[int] = field(init=False)

    def __post_init__(self) -> None:
        self.unidades_pedido = [sum(p.values()) for p in self.pedidos]

    @property
    def n_pedidos(self) -> int:
        return len(self.pedidos)

    @property
    def n_corredores(self) -> int:
        return len(self.corredores)


def _ler_mapa(tokens: list[str]) -> dict[int, int]:
    k = int(tokens[0])
    return {int(tokens[2 * j + 1]): int(tokens[2 * j + 2]) for j in range(k)}


def ler_instancia(caminho: str | Path) -> Instancia:
    caminho = Path(caminho)
    linhas = caminho.read_text().splitlines()
    o, i, a = map(int, linhas[0].split())
    pedidos = [_ler_mapa(linhas[1 + j].split()) for j in range(o)]
    corredores = [_ler_mapa(linhas[1 + o + j].split()) for j in range(a)]
    lb, ub = map(int, linhas[1 + o + a].split())
    return Instancia(caminho.stem, i, pedidos, corredores, lb, ub)
