"""Representação e leitura das instâncias no formato oficial do desafio.

Formato do arquivo:
    linha 1:            o i a                  (nº de pedidos, itens e corredores)
    próximas o linhas:  k  item1 qtd1 ... itemk qtdk   (um pedido por linha)
    próximas a linhas:  k  item1 qtd1 ... itemk qtdk   (um corredor por linha)
    última linha:       LB UB                  (limites do tamanho da onda)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeAlias

MapaItens: TypeAlias = dict[int, int]
"""Quantidade de unidades por item: ``mapa[i]`` = unidades do item ``i``."""


@dataclass
class Instancia:
    """Dados de uma instância do Problema de Seleção de Pedidos em Ondas.

    Attributes:
        nome: Identificador da instância (nome do arquivo sem extensão).
        n_itens: Quantidade de itens distintos ``|I|``.
        pedidos: ``pedidos[o][i]`` = unidades ``u_oi`` do item ``i`` no pedido ``o``.
        corredores: ``corredores[a][i]`` = unidades ``u_ai`` do item ``i`` no corredor ``a``.
        lb: Limite inferior ``LB`` do tamanho da onda (restrição 2).
        ub: Limite superior ``UB`` do tamanho da onda (restrição 3).
        unidades_pedido: ``unidades_pedido[o]`` = total de unidades do pedido ``o``,
            pré-calculado na construção.
    """

    nome: str
    n_itens: int
    pedidos: list[MapaItens]
    corredores: list[MapaItens]
    lb: int
    ub: int
    unidades_pedido: list[int] = field(init=False)

    def __post_init__(self) -> None:
        """Pré-calcula o total de unidades de cada pedido."""
        self.unidades_pedido = [sum(pedido.values()) for pedido in self.pedidos]

    @property
    def n_pedidos(self) -> int:
        """Quantidade de pedidos ``|O|`` no backlog."""
        return len(self.pedidos)

    @property
    def n_corredores(self) -> int:
        """Quantidade de corredores ``|A|`` do armazém."""
        return len(self.corredores)


def ler_instancia(caminho: str | Path) -> Instancia:
    """Lê uma instância a partir de um arquivo no formato oficial.

    Args:
        caminho: Caminho do arquivo da instância.

    Returns:
        A instância lida.

    Raises:
        OSError: Se o arquivo não puder ser lido.
        ValueError: Se algum valor não for um inteiro.
        IndexError: Se o arquivo tiver menos linhas ou valores que o esperado.
    """
    caminho = Path(caminho)
    linhas = caminho.read_text().splitlines()

    n_pedidos, n_itens, n_corredores = _ler_inteiros(linhas[0])
    inicio_corredores = 1 + n_pedidos
    fim_corredores = inicio_corredores + n_corredores

    pedidos = _ler_mapas(linhas[1:inicio_corredores], n_pedidos)
    corredores = _ler_mapas(linhas[inicio_corredores:fim_corredores], n_corredores)
    lb, ub = _ler_inteiros(linhas[fim_corredores])
    return Instancia(caminho.stem, n_itens, pedidos, corredores, lb, ub)


def _ler_inteiros(linha: str) -> list[int]:
    """Converte uma linha de inteiros separados por espaço em uma lista."""
    return [int(valor) for valor in linha.split()]


def _ler_mapas(linhas: list[str], quantidade_esperada: int) -> list[MapaItens]:
    """Lê ``quantidade_esperada`` linhas de pedidos ou de corredores.

    Raises:
        IndexError: Se houver menos linhas que o esperado.
    """
    if len(linhas) < quantidade_esperada:
        raise IndexError(f"esperadas {quantidade_esperada} linhas, encontradas {len(linhas)}")
    return [_ler_mapa(linha) for linha in linhas]


def _ler_mapa(linha: str) -> MapaItens:
    """Lê uma linha ``k item1 qtd1 ... itemk qtdk`` como um mapa item → unidades."""
    valores = _ler_inteiros(linha)
    n_itens_distintos = valores[0]
    return {valores[2 * j + 1]: valores[2 * j + 2] for j in range(n_itens_distintos)}
