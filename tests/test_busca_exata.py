"""Testes da busca local com escolha ótima dos pedidos."""

from __future__ import annotations

from dataclasses import replace

import pytest

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.solvers import BuscaLocalExata, GulosaPorCorredores, Solver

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
    """Partindo da gulosa (razão 10/3), a busca chega ao ótimo 5 do enunciado."""
    solver: Solver = BuscaLocalExata(GulosaPorCorredores(), TEMPO_LIMITE_TESTE)
    avaliacao = avaliar(instancia_exemplo, solver.resolver(instancia_exemplo))
    assert avaliacao.viavel
    assert avaliacao.objetivo == pytest.approx(5.0)


def test_retira_corredores_e_reescolhe_os_pedidos(instancia_exemplo: Instancia) -> None:
    """De pedidos 0 e 4 em três corredores (razão 5/3), chega ao ótimo 5."""
    inicial = Solucao([0, 4], [0, 1, 2])
    solucao = BuscaLocalExata(_SolverFixo(inicial), TEMPO_LIMITE_TESTE).resolver(instancia_exemplo)
    assert avaliar(instancia_exemplo, solucao).objetivo == pytest.approx(5.0)


def test_devolve_solucao_inicial_inviavel(instancia_exemplo: Instancia) -> None:
    """Sem solução inicial viável, a busca não tem de onde partir."""
    instancia = replace(instancia_exemplo, lb=100)
    inicial = Solucao([4], [0])
    assert BuscaLocalExata(_SolverFixo(inicial), TEMPO_LIMITE_TESTE).resolver(instancia) == inicial


def test_sem_tempo_devolve_solucao_inicial(instancia_exemplo: Instancia) -> None:
    """Com tempo zero, a resposta é a do solver inicial."""
    otima = Solucao([0, 1, 2, 4], [1, 3])
    assert BuscaLocalExata(_SolverFixo(otima), tempo_limite=0).resolver(instancia_exemplo) == otima


def test_rejeita_tempo_negativo() -> None:
    """Tempo negativo é erro de configuração."""
    with pytest.raises(ValueError, match="não negativo"):
        BuscaLocalExata(GulosaPorCorredores(), tempo_limite=-1)
