"""Refino local que fecha corredores e remove pedidos improdutivos.

A ideia matemática é simples: com ``U`` unidades em ``k`` corredores, remover um
pedido de ``u`` unidades que libera ``j`` corredores melhora o objetivo quando
``(U - u) / (k - j) > U / k``. O movimento de fechar corredor aplica essa mesma
lide a um corredor, retirando os pedidos que deixam de ser atendíveis.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ..avaliacao import calcular_objetivo, demanda_por_item, unidades_da_onda
from ..instancia import Instancia, MapaItens
from ..solucao import Solucao
from .gulosa import GulosaPorCorredores

MAX_AVALIACOES = 20_000
"""Teto de candidatas avaliadas por instância, única proteção contra travamento."""

LIMIAR_MELHORIA = 1e-9
"""Ganho mínimo para aceitar uma mudança e evitar trocas equivalentes."""


@dataclass(frozen=True)
class EstatisticasRefino:
    """Contagem da última execução do solver.

    Attributes:
        avaliacoes: Quantidade de candidatas avaliadas.
        melhorias: Quantidade de mudanças aceitas.
        atingiu_limite: Se o teto de avaliações foi atingido.
    """

    avaliacoes: int
    melhorias: int
    atingiu_limite: bool


class SolverRefinoPorRemocao:
    """Refina a solução da gulosa sem piorá-la e sem dependências novas.

    A gulosa fornece o ponto de partida e o fallback. Cada ciclo tenta fechar
    corredores e depois remover pedidos, repetindo enquanto houver melhoria.
    """

    def __init__(self, max_avaliacoes: int = MAX_AVALIACOES) -> None:
        """Configura o teto de avaliações.

        Args:
            max_avaliacoes: Quantidade máxima de candidatas avaliadas; zero
                devolve a solução da gulosa sem tentativas de refino.

        Raises:
            ValueError: Se o teto for negativo.
        """
        if max_avaliacoes < 0:
            raise ValueError("max_avaliacoes não pode ser negativo")
        self._max_avaliacoes = max_avaliacoes
        self._avaliacoes = 0
        self._melhorias = 0
        self._atingiu_limite = False
        self.ultima_execucao = EstatisticasRefino(0, 0, False)

    def resolver(self, instancia: Instancia) -> Solucao:
        """Refina a gulosa até não haver melhoria ou esgotar as avaliações.

        Args:
            instancia: Instância do problema; não é modificada.

        Returns:
            A melhor solução encontrada, nunca pior que a da gulosa.
        """
        inicial = GulosaPorCorredores().resolver(instancia)
        estado = _EstadoRefino(instancia, inicial)
        self._avaliacoes = 0
        self._melhorias = 0
        self._atingiu_limite = False

        while not self._atingiu_limite:
            melhorou = self._fechar_corredores(instancia, estado)
            if self._atingiu_limite:
                break
            if self._remover_pedidos(instancia, estado):
                melhorou = True
            if not melhorou:
                break

        self.ultima_execucao = EstatisticasRefino(
            self._avaliacoes, self._melhorias, self._atingiu_limite
        )
        if self._melhorias == 0:
            return inicial
        return Solucao(sorted(estado.pedidos), sorted(estado.corredores))

    def _fechar_corredores(self, instancia: Instancia, estado: _EstadoRefino) -> bool:
        """Fecha corredores enquanto cada fechamento aumentar o objetivo.

        Returns:
            Se pelo menos um corredor foi fechado.
        """
        melhorou = False
        while not self._atingiu_limite:
            for corredor in sorted(estado.corredores):
                mudanca = self._candidato_fechar_corredor(instancia, estado, corredor)
                if mudanca is None:
                    continue
                if self._avaliar_mudanca(instancia, estado, *mudanca) is not None:
                    self._aplicar(instancia, estado, *mudanca)
                    melhorou = True
                    break
            else:
                break
        return melhorou

    def _remover_pedidos(self, instancia: Instancia, estado: _EstadoRefino) -> bool:
        """Remove pedidos enquanto cada remoção aumentar o objetivo.

        Returns:
            Se pelo menos um pedido foi removido.
        """
        melhorou = False
        while not self._atingiu_limite:
            for pedido in sorted(estado.pedidos):
                if self._avaliar_mudanca(instancia, estado, [], [pedido]) is not None:
                    self._aplicar(instancia, estado, [], [pedido])
                    melhorou = True
                    break
            else:
                break
        return melhorou

    def _candidato_fechar_corredor(
        self, instancia: Instancia, estado: _EstadoRefino, corredor: int
    ) -> tuple[list[int], list[int]] | None:
        """Calcula os pedidos a remover ao fechar um corredor."""
        if len(estado.corredores) <= 1:
            return None

        oferta_sem = dict(estado.oferta)
        for item, unidades in instancia.corredores[corredor].items():
            oferta_sem[item] = oferta_sem.get(item, 0) - unidades

        itens_criticos = [
            item
            for item in instancia.corredores[corredor]
            if estado.demanda.get(item, 0) > oferta_sem.get(item, 0)
        ]
        if not itens_criticos:
            return [corredor], []

        criticos = set(itens_criticos)
        afetados: set[int] = set()
        for item in itens_criticos:
            afetados.update(estado.pedidos_por_item.get(item, ()))
        candidatos = sorted(
            afetados,
            key=lambda pedido: (
                self._custo_por_item_critico(instancia, pedido, criticos),
                instancia.unidades_pedido[pedido],
                pedido,
            ),
        )

        demanda_tentativa = dict(estado.demanda)
        removidos: list[int] = []
        for pedido in candidatos:
            if self._demanda_coberta(demanda_tentativa, oferta_sem, itens_criticos):
                break
            removidos.append(pedido)
            for item, unidades in instancia.pedidos[pedido].items():
                demanda_tentativa[item] -= unidades

        if not self._demanda_coberta(demanda_tentativa, oferta_sem, itens_criticos):
            return None
        return [corredor], removidos

    def _custo_por_item_critico(
        self, instancia: Instancia, pedido: int, criticos: set[int]
    ) -> float:
        """Unidades do pedido por item crítico, critério para removê-lo primeiro."""
        quantidade = sum(1 for item in instancia.pedidos[pedido] if item in criticos)
        return instancia.unidades_pedido[pedido] / quantidade

    def _demanda_coberta(self, demanda: MapaItens, oferta: MapaItens, itens: list[int]) -> bool:
        """Indica se a oferta restante cobre a demanda dos itens dados."""
        return all(demanda.get(item, 0) <= oferta.get(item, 0) for item in itens)

    def _avaliar_mudanca(
        self,
        instancia: Instancia,
        estado: _EstadoRefino,
        corredores_removidos: list[int],
        pedidos_removidos: list[int],
    ) -> Solucao | None:
        """Avalia uma mudança com deltas incrementais, sem recalcular a onda."""
        if self._avaliacoes >= self._max_avaliacoes:
            self._atingiu_limite = True
            return None
        self._avaliacoes += 1
        if self._avaliacoes >= self._max_avaliacoes:
            self._atingiu_limite = True

        corredores = estado.corredores.difference(corredores_removidos)
        if not corredores:
            return None
        unidades = estado.unidades - sum(
            instancia.unidades_pedido[pedido] for pedido in pedidos_removidos
        )
        if not instancia.lb <= unidades <= instancia.ub:
            return None

        demanda = dict(estado.demanda)
        for pedido in pedidos_removidos:
            for item, quantidade in instancia.pedidos[pedido].items():
                demanda[item] -= quantidade
        oferta = dict(estado.oferta)
        for corredor in corredores_removidos:
            for item, quantidade in instancia.corredores[corredor].items():
                oferta[item] -= quantidade
        if any(quantidade > oferta.get(item, 0) for item, quantidade in demanda.items()):
            return None

        objetivo = calcular_objetivo(unidades, len(corredores))
        if objetivo <= estado.objetivo + LIMIAR_MELHORIA:
            return None
        pedidos = estado.pedidos.difference(pedidos_removidos)
        return Solucao(sorted(pedidos), sorted(corredores))

    def _aplicar(
        self,
        instancia: Instancia,
        estado: _EstadoRefino,
        corredores_removidos: list[int],
        pedidos_removidos: list[int],
    ) -> None:
        """Aplica uma mudança aceita ao estado incremental."""
        self._melhorias += 1
        for pedido in pedidos_removidos:
            estado.pedidos.discard(pedido)
            estado.unidades -= instancia.unidades_pedido[pedido]
            for item, quantidade in instancia.pedidos[pedido].items():
                estado.demanda[item] -= quantidade
                if estado.demanda[item] <= 0:
                    del estado.demanda[item]
                conjunto = estado.pedidos_por_item.get(item)
                if conjunto is not None:
                    conjunto.discard(pedido)
                    if not conjunto:
                        del estado.pedidos_por_item[item]
        for corredor in corredores_removidos:
            estado.corredores.discard(corredor)
            for item, quantidade in instancia.corredores[corredor].items():
                estado.oferta[item] -= quantidade
                if estado.oferta[item] <= 0:
                    del estado.oferta[item]


class _EstadoRefino:
    """Estado incremental da onda durante o refino.

    Attributes:
        pedidos: Pedidos ainda presentes na onda.
        corredores: Corredores ainda visitados.
        unidades: Total de unidades da onda.
        demanda: Unidades demandadas por item.
        oferta: Unidades oferecidas por item pelos corredores abertos.
        pedidos_por_item: Índice inverso de pedidos por item.
    """

    def __init__(self, instancia: Instancia, solucao: Solucao) -> None:
        """Prepara o estado a partir de uma solução já existente.

        Args:
            instancia: Instância do problema.
            solucao: Solução inicial, normalmente a da gulosa.
        """
        self.pedidos = set(solucao.pedidos)
        self.corredores = set(solucao.corredores)
        self.unidades = unidades_da_onda(instancia, self.pedidos)
        self.demanda = demanda_por_item(instancia, self.pedidos)
        self.oferta = _oferta_por_item(instancia, self.corredores)
        self.pedidos_por_item: dict[int, set[int]] = defaultdict(set)
        for pedido in self.pedidos:
            for item in instancia.pedidos[pedido]:
                self.pedidos_por_item[item].add(pedido)

    @property
    def objetivo(self) -> float:
        """Objetivo atual da onda."""
        return calcular_objetivo(self.unidades, len(self.corredores))


def _oferta_por_item(instancia: Instancia, corredores: set[int]) -> MapaItens:
    """Soma o estoque de cada item nos corredores dados."""
    oferta: MapaItens = defaultdict(int)
    for corredor in corredores:
        for item, unidades in instancia.corredores[corredor].items():
            oferta[item] += unidades
    return oferta
