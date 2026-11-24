"""Interface comum a todas as estratégias de solução."""

from __future__ import annotations

from typing import Protocol

from ..instancia import Instancia
from ..solucao import Solucao


class Solver(Protocol):
    """Estratégia que constrói uma onda e os corredores visitados para uma instância.

    Parâmetros próprios de cada estratégia (tempo limite, semente, solver de PLI)
    são recebidos pelo construtor, para que quem orquestra a execução dependa
    apenas desta interface.
    """

    def resolver(self, instancia: Instancia) -> Solucao:
        """Resolve a instância.

        Args:
            instancia: Instância do problema; não deve ser modificada.

        Returns:
            Uma solução viável, se a estratégia encontrar alguma; caso contrário,
            a melhor solução que conseguiu construir.
        """
        ...
