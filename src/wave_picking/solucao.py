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
    """Uma onda de pedidos e os corredores visitados para coletá-la.

    Attributes:
        pedidos: Índices dos pedidos selecionados ``O'``.
        corredores: Índices dos corredores visitados ``A'``.
    """

    pedidos: list[int]
    corredores: list[int]


def ler_solucao(caminho: str | Path) -> Solucao:
    """Lê uma solução a partir de um arquivo no formato oficial.

    Args:
        caminho: Caminho do arquivo da solução.

    Returns:
        A solução lida.

    Raises:
        OSError: Se o arquivo não puder ser lido.
        ValueError: Se algum valor não for um inteiro.
        IndexError: Se o arquivo terminar antes de informar os corredores.
    """
    valores = [int(valor) for valor in Path(caminho).read_text().split()]
    pedidos, restante = _ler_lista_com_tamanho(valores)
    corredores, _ = _ler_lista_com_tamanho(restante)
    return Solucao(pedidos, corredores)


def escrever_solucao(solucao: Solucao, caminho: str | Path) -> None:
    """Grava a solução no formato oficial, criando os diretórios necessários.

    Args:
        solucao: Solução a ser gravada.
        caminho: Caminho do arquivo de destino (sobrescrito se existir).
    """
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    linhas_pedidos = _formatar_lista_com_tamanho(solucao.pedidos)
    linhas_corredores = _formatar_lista_com_tamanho(solucao.corredores)
    caminho.write_text("\n".join(linhas_pedidos + linhas_corredores) + "\n")


def _ler_lista_com_tamanho(valores: list[int]) -> tuple[list[int], list[int]]:
    """Separa uma lista prefixada pelo tamanho do restante dos valores.

    Returns:
        Os elementos da lista e os valores que vêm depois dela.

    Raises:
        IndexError: Se ``valores`` estiver vazia.
    """
    tamanho = valores[0]
    fim = 1 + tamanho
    return valores[1:fim], valores[fim:]


def _formatar_lista_com_tamanho(valores: list[int]) -> list[str]:
    """Formata uma lista como linhas de texto, precedida pelo seu tamanho."""
    return [str(len(valores)), *map(str, valores)]
