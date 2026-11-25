"""Verificação de viabilidade e cálculo do objetivo de soluções.

Reproduz as regras do checker oficial (``oficial/checker.py``): índices
repetidos de pedidos ou corredores são considerados uma única vez, e a
solução é viável quando satisfaz as restrições (2), (3) e (4) do modelo.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from .instancia import Instancia, MapaItens
from .solucao import Solucao


@dataclass(frozen=True)
class ResumoMetricas:
    """Agregação das métricas de qualidade de um conjunto de instâncias.

    Attributes:
        media_razoes: Média de ``objetivo / melhor`` por instância.
        razao_somas: Razão entre a soma dos objetivos e a soma dos melhores valores.
    """

    media_razoes: float
    razao_somas: float


@dataclass(frozen=True)
class Avaliacao:
    """Resultado da verificação de uma solução.

    Attributes:
        viavel: Se a solução satisfaz todas as restrições.
        objetivo: Unidades coletadas por corredor visitado (calculado mesmo se inviável).
        unidades: Total de unidades da onda.
        motivo: Descrição da primeira restrição violada, ou vazio se viável.
    """

    viavel: bool
    objetivo: float
    unidades: int
    motivo: str = ""


def avaliar(instancia: Instancia, solucao: Solucao) -> Avaliacao:
    """Verifica a viabilidade da solução e calcula o seu valor objetivo.

    Args:
        instancia: Instância do problema.
        solucao: Solução a ser verificada.

    Returns:
        A avaliação, com o motivo da primeira violação encontrada, se houver.
    """
    pedidos = set(solucao.pedidos)
    corredores = set(solucao.corredores)
    unidades = unidades_da_onda(instancia, pedidos)
    objetivo = calcular_objetivo(unidades, len(corredores))

    violacao = _primeira_violacao(instancia, pedidos, corredores, unidades)
    return Avaliacao(violacao is None, objetivo, unidades, violacao or "")


def resumir_metricas(pares: Iterable[tuple[float, float]]) -> ResumoMetricas:
    """Resume qualidade por média das razões e por razão das somas.

    Cada par é ``(objetivo, melhor)``; instâncias inviáveis ou sem solução devem
    entrar com objetivo zero e contar para as duas métricas.

    Args:
        pares: Pares objetivo/melhor de todas as instâncias consideradas.

    Returns:
        As duas métricas, ou zero nas duas se não houver pares.

    Raises:
        ValueError: Se algum melhor valor for zero.
    """
    entradas = list(pares)
    if any(melhor == 0 for _, melhor in entradas):
        raise ValueError("melhor valor conhecido não pode ser zero")
    if not entradas:
        return ResumoMetricas(0.0, 0.0)

    soma_objetivos = sum(objetivo for objetivo, _ in entradas)
    soma_melhores = sum(melhor for _, melhor in entradas)
    media = sum(objetivo / melhor for objetivo, melhor in entradas) / len(entradas)
    return ResumoMetricas(media, soma_objetivos / soma_melhores)


def unidades_da_onda(instancia: Instancia, pedidos: Iterable[int]) -> int:
    """Soma as unidades de todos os itens dos pedidos da onda.

    Corresponde ao lado esquerdo das restrições (2) e (3) do modelo.

    Args:
        instancia: Instância do problema.
        pedidos: Índices dos pedidos selecionados (sem repetição).

    Returns:
        Total de unidades da onda.
    """
    return sum(instancia.unidades_pedido[o] for o in pedidos)


def calcular_objetivo(unidades: int, n_corredores: int) -> float:
    """Calcula a função objetivo (1): unidades coletadas por corredor visitado.

    Args:
        unidades: Total de unidades da onda.
        n_corredores: Quantidade de corredores visitados.

    Returns:
        ``unidades / n_corredores``, ou 0 se nenhum corredor for visitado.
    """
    return unidades / n_corredores if n_corredores else 0.0


def demanda_por_item(instancia: Instancia, pedidos: Iterable[int]) -> MapaItens:
    """Soma, item a item, as unidades pedidas pela onda (lado esquerdo da restrição 4).

    Args:
        instancia: Instância do problema.
        pedidos: Índices dos pedidos selecionados (sem repetição).

    Returns:
        Mapa item → unidades demandadas, apenas para itens presentes na onda.
    """
    demanda: MapaItens = defaultdict(int)
    for o in pedidos:
        for item, unidades in instancia.pedidos[o].items():
            demanda[item] += unidades
    return demanda


def oferta_do_item(instancia: Instancia, corredores: Iterable[int], item: int) -> int:
    """Soma as unidades do item disponíveis nos corredores (lado direito da restrição 4).

    Args:
        instancia: Instância do problema.
        corredores: Índices dos corredores visitados (sem repetição).
        item: Índice do item.

    Returns:
        Total de unidades do item nos corredores.
    """
    return sum(instancia.corredores[a].get(item, 0) for a in corredores)


def _primeira_violacao(
    instancia: Instancia, pedidos: set[int], corredores: set[int], unidades: int
) -> str | None:
    """Verifica as restrições na ordem do checker oficial: (2) e (3), depois (4).

    Returns:
        Descrição da primeira violação encontrada, ou ``None`` se a solução for viável.
    """
    violacao_tamanho = _violacao_tamanho_onda(instancia, unidades)
    if violacao_tamanho is not None:
        return violacao_tamanho
    return _violacao_estoque(instancia, pedidos, corredores)


def _violacao_tamanho_onda(instancia: Instancia, unidades: int) -> str | None:
    """Verifica as restrições (2) e (3): ``LB <= unidades <= UB``.

    Returns:
        Descrição da violação, ou ``None`` se o tamanho da onda for válido.
    """
    if instancia.lb <= unidades <= instancia.ub:
        return None
    return f"unidades={unidades} fora de [{instancia.lb}, {instancia.ub}]"


def _violacao_estoque(instancia: Instancia, pedidos: set[int], corredores: set[int]) -> str | None:
    """Verifica a restrição (4): os corredores têm estoque para cada item da onda.

    Returns:
        Descrição do primeiro item sem estoque suficiente, ou ``None`` se todos tiverem.
    """
    for item, demanda in demanda_por_item(instancia, pedidos).items():
        oferta = oferta_do_item(instancia, corredores, item)
        if demanda > oferta:
            return f"item {item}: demanda {demanda} > oferta {oferta}"
    return None
