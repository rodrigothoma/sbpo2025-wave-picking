"""Testes do PLI com número fixo de corredores guiado pela relaxação linear."""

from __future__ import annotations

from dataclasses import replace

import pytest

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.solvers import GulosaPorCorredores, PliComKFixo, Solver

TEMPO_LIMITE_TESTE = 10.0


class _SolverFixo:
    """Solver de teste que sempre devolve a mesma solução."""

    def __init__(self, solucao: Solucao) -> None:
        """Guarda a solução a devolver."""
        self.solucao = solucao

    def resolver(self, instancia: Instancia) -> Solucao:
        """Devolve a solução fixa, ignorando a instância."""
        return self.solucao


def test_chega_ao_otimo_partindo_da_gulosa(instancia_exemplo: Instancia) -> None:
    """A gulosa usa 3 corredores (razão 10/3); com k = 2 o PLI chega ao ótimo 5."""
    solver: Solver = PliComKFixo(GulosaPorCorredores(), TEMPO_LIMITE_TESTE)
    avaliacao = avaliar(instancia_exemplo, solver.resolver(instancia_exemplo))
    assert avaliacao.viavel
    assert avaliacao.objetivo == pytest.approx(5.0)


def test_mantem_solucao_otima(instancia_exemplo: Instancia) -> None:
    """Nenhum k vizinho supera a razão 5 da solução ótima."""
    otima = Solucao([0, 1, 2, 4], [1, 3])
    assert PliComKFixo(_SolverFixo(otima), TEMPO_LIMITE_TESTE).resolver(instancia_exemplo) == otima


def test_devolve_solucao_inicial_inviavel(instancia_exemplo: Instancia) -> None:
    """Sem solução inicial viável não há k de partida."""
    instancia = replace(instancia_exemplo, lb=100)
    inicial = Solucao([4], [0])
    assert PliComKFixo(_SolverFixo(inicial), TEMPO_LIMITE_TESTE).resolver(instancia) == inicial


def test_sem_tempo_devolve_solucao_inicial(instancia_exemplo: Instancia) -> None:
    """Com tempo zero, a resposta é a do solver inicial."""
    inicial = Solucao([0, 4], [0, 1])
    assert PliComKFixo(_SolverFixo(inicial), tempo_limite=0).resolver(instancia_exemplo) == inicial


def test_rejeita_tempo_negativo() -> None:
    """Tempo negativo é erro de configuração."""
    with pytest.raises(ValueError, match="não negativo"):
        PliComKFixo(GulosaPorCorredores(), tempo_limite=-1)
