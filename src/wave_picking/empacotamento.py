"""Escolha ótima dos pedidos para um conjunto fixo de corredores.

Com os corredores fixos, o denominador do objetivo é constante e maximizar
unidades/corredores equivale a maximizar as unidades da onda, respeitando ``LB``,
``UB`` e o estoque dos corredores (restrições 2 a 4). É o PLI do Dinkelbach com
``λ = 0`` restrito a esses corredores e aos pedidos que eles conseguem atender. Por
ter poucos corredores, esse PLI costuma ser resolvido em frações de segundo, e
encontra ondas maiores que a escolha gulosa de
:func:`~wave_picking.refinamento.completar_pedidos`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from .instancia import Instancia
from .pli import ModeloParametrico
from .solucao import Solucao


def pedidos_atendiveis(
    instancia: Instancia, candidatos: Iterable[int], corredores: Iterable[int]
) -> list[int]:
    """Filtra os pedidos cujos itens existem todos em algum dos corredores.

    Args:
        instancia: Instância do problema.
        candidatos: Pedidos considerados.
        corredores: Corredores visitados.

    Returns:
        Os candidatos que os corredores podem atender, na ordem original.
    """
    itens = {item for a in corredores for item in instancia.corredores[a]}
    return [o for o in candidatos if itens.issuperset(instancia.pedidos[o])]


def empacotar_otimo(
    instancia: Instancia,
    candidatos: Iterable[int],
    corredores: Sequence[int],
    tempo_limite: float,
) -> Solucao | None:
    """Escolhe a onda com mais unidades que os corredores dados conseguem atender.

    Args:
        instancia: Instância do problema.
        candidatos: Pedidos que podem entrar na onda.
        corredores: Corredores visitados (todos permanecem na solução).
        tempo_limite: Segundos disponíveis para o HiGHS.

    Returns:
        A melhor onda encontrada com esses corredores, ou ``None`` se nenhuma
        atingir ``LB`` dentro do tempo.
    """
    pedidos = pedidos_atendiveis(instancia, candidatos, corredores)
    modelo = ModeloParametrico(instancia, pedidos, corredores, com_cobertura=False)
    modelo.definir_lambda(0.0)
    resultado = modelo.resolver(tempo_limite)
    if resultado.solucao is None:
        return None
    return Solucao(resultado.solucao.pedidos, list(corredores))
