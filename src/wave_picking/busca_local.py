"""Busca local que melhora uma solução trocando os corredores visitados.

A vizinhança de um conjunto de corredores ``A'`` é formada por três movimentos:

* **retirar** um corredor de ``A'``;
* **acrescentar** um corredor de fora;
* **trocar** um corredor de ``A'`` por um de fora.

Para cada vizinho, os pedidos são escolhidos do zero com
:func:`~wave_picking.refinamento.completar_pedidos`, e o vizinho é aceito assim que
o objetivo (unidades / corredores) melhora (*first improvement*). A busca para
quando nenhum vizinho melhora (ótimo local) ou quando o prazo acaba.
"""

from __future__ import annotations

import random
import time
from collections.abc import Sequence
from dataclasses import dataclass

from .avaliacao import calcular_objetivo, unidades_da_onda
from .instancia import Instancia
from .refinamento import completar_pedidos, remover_corredores_redundantes
from .solucao import Solucao

SEM_VALOR = float("-inf")
"""Valor de um conjunto de corredores que não comporta uma onda com ``LB`` unidades."""


@dataclass(frozen=True)
class Movimento:
    """Alteração no conjunto de corredores visitados.

    Attributes:
        retirado: Corredor que sai, ou ``None`` se nenhum sai.
        acrescentado: Corredor que entra, ou ``None`` se nenhum entra.
    """

    retirado: int | None
    acrescentado: int | None

    def aplicar(self, corredores: Sequence[int]) -> list[int]:
        """Devolve os corredores resultantes do movimento, sem alterar os originais."""
        resultado = [a for a in corredores if a != self.retirado]
        if self.acrescentado is not None:
            resultado.append(self.acrescentado)
        return resultado


class BuscaLocalPorCorredores:
    """Subida de encosta (*hill climbing*) sobre o conjunto de corredores visitados.

    Os corredores de fora considerados em cada passo são os ``tamanho_vizinhanca``
    de maior oferta útil mais ``tamanho_vizinhanca`` sorteados entre os demais, para
    que a vizinhança não fique grande demais nas instâncias com centenas de corredores.
    """

    def __init__(
        self,
        instancia: Instancia,
        candidatos_em_ordem: Sequence[int],
        corredores_por_oferta: Sequence[int],
        tamanho_vizinhanca: int,
        gerador: random.Random,
    ) -> None:
        """Configura a busca.

        Args:
            instancia: Instância do problema.
            candidatos_em_ordem: Pedidos candidatos, na ordem em que são tentados ao
                escolher os pedidos de um conjunto de corredores.
            corredores_por_oferta: Corredores úteis, do de maior oferta útil para o de menor.
            tamanho_vizinhanca: Quantos corredores de fora entram em cada sorteio.
            gerador: Gerador de números aleatórios (fixa a semente da busca).
        """
        self._instancia = instancia
        self._candidatos = candidatos_em_ordem
        self._corredores_por_oferta = corredores_por_oferta
        self._tamanho_vizinhanca = tamanho_vizinhanca
        self._gerador = gerador

    def melhorar(self, solucao: Solucao, prazo: float) -> Solucao:
        """Aplica movimentos de melhoria até um ótimo local ou até o prazo.

        Args:
            solucao: Solução viável de partida.
            prazo: Instante limite, na escala de :func:`time.perf_counter`.

        Returns:
            A melhor solução encontrada (nunca pior que a de partida), sem corredores
            redundantes.
        """
        atual, valor_atual = solucao, self._valor(solucao)
        while time.perf_counter() < prazo:
            melhoria = self._primeira_melhoria(atual.corredores, valor_atual, prazo)
            if melhoria is None:
                break
            atual, valor_atual = melhoria
        return remover_corredores_redundantes(self._instancia, atual)

    def _primeira_melhoria(
        self, corredores: list[int], valor_atual: float, prazo: float
    ) -> tuple[Solucao, float] | None:
        """Percorre a vizinhança em ordem aleatória e para no primeiro vizinho melhor."""
        for movimento in self._vizinhanca(corredores):
            if time.perf_counter() >= prazo:
                return None
            vizinho = self.escolher_pedidos(movimento.aplicar(corredores))
            valor = self._valor(vizinho)
            if valor > valor_atual:
                return vizinho, valor
        return None

    def _vizinhanca(self, corredores: list[int]) -> list[Movimento]:
        """Lista os movimentos de retirada, acréscimo e troca, embaralhados."""
        de_fora = self._corredores_de_fora(corredores)
        movimentos = [Movimento(a, None) for a in corredores]
        movimentos += [Movimento(None, b) for b in de_fora]
        movimentos += [Movimento(a, b) for a in corredores for b in de_fora]
        self._gerador.shuffle(movimentos)
        return movimentos

    def _corredores_de_fora(self, corredores: list[int]) -> list[int]:
        """Seleciona os corredores de fora: os de maior oferta e alguns sorteados."""
        visitados = set(corredores)
        fora = [a for a in self._corredores_por_oferta if a not in visitados]
        melhores, restantes = fora[: self._tamanho_vizinhanca], fora[self._tamanho_vizinhanca :]
        sorteados = self._gerador.sample(restantes, min(self._tamanho_vizinhanca, len(restantes)))
        return melhores + sorteados

    def escolher_pedidos(self, corredores: list[int]) -> Solucao:
        """Escolhe gulosamente os pedidos de uma onda para os corredores dados.

        Args:
            corredores: Corredores visitados.

        Returns:
            Solução com esses corredores e os pedidos que couberam.
        """
        return completar_pedidos(self._instancia, Solucao([], corredores), self._candidatos)

    def _valor(self, solucao: Solucao) -> float:
        """Objetivo da solução, ou :data:`SEM_VALOR` se não atingir ``LB`` unidades."""
        unidades = unidades_da_onda(self._instancia, set(solucao.pedidos))
        corredores = len(set(solucao.corredores))
        if unidades < self._instancia.lb or corredores == 0:
            return SEM_VALOR
        return calcular_objetivo(unidades, corredores)
