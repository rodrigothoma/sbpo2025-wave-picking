"""Testes do GRASP (multi-start da gulosa aleatorizada com busca local)."""

from __future__ import annotations

import time
from dataclasses import replace

import pytest

from wave_picking import Instancia, avaliar
from wave_picking.solvers import Grasp, GulosaPorCorredores, Solver

TEMPO_CURTO = 0.2
FOLGA_TEMPO = 0.5
PACIENCIA_ENORME = 1000.0


def test_encontra_o_otimo_do_exemplo(instancia_exemplo: Instancia) -> None:
    """O GRASP chega ao ótimo do enunciado (5), que a gulosa sozinha não acha."""
    solver: Solver = Grasp(paciencia=TEMPO_CURTO)
    avaliacao = avaliar(instancia_exemplo, solver.resolver(instancia_exemplo))
    assert avaliacao.viavel
    assert avaliacao.objetivo == 5


def test_sem_tempo_nao_fica_pior_que_a_gulosa(instancia_exemplo: Instancia) -> None:
    """Com tempo zero só a primeira construção roda, e ela é a gulosa completada."""
    gulosa = avaliar(instancia_exemplo, GulosaPorCorredores().resolver(instancia_exemplo))
    grasp = avaliar(instancia_exemplo, Grasp(tempo_limite=0).resolver(instancia_exemplo))
    assert grasp.viavel
    assert grasp.objetivo >= gulosa.objetivo


def test_respeita_o_tempo_limite(instancia_exemplo: Instancia) -> None:
    """Mesmo com paciência enorme, a execução termina perto do tempo limite."""
    inicio = time.perf_counter()
    Grasp(tempo_limite=TEMPO_CURTO, paciencia=PACIENCIA_ENORME).resolver(instancia_exemplo)
    assert time.perf_counter() - inicio < TEMPO_CURTO + FOLGA_TEMPO


def test_para_ao_estagnar(instancia_exemplo: Instancia) -> None:
    """Com tempo limite enorme, a execução termina pela paciência."""
    inicio = time.perf_counter()
    Grasp(tempo_limite=PACIENCIA_ENORME, paciencia=TEMPO_CURTO).resolver(instancia_exemplo)
    assert time.perf_counter() - inicio < 2 * TEMPO_CURTO + FOLGA_TEMPO


def test_lb_inalcancavel_devolve_solucao_inviavel(instancia_exemplo: Instancia) -> None:
    """Sem onda viável, devolve a melhor construção em vez de falhar."""
    instancia = replace(instancia_exemplo, lb=100)
    solucao = Grasp(paciencia=TEMPO_CURTO).resolver(instancia)
    assert solucao.corredores
    assert not avaliar(instancia, solucao).viavel


@pytest.mark.parametrize(("tempo_limite", "paciencia"), [(-1.0, 1.0), (1.0, -1.0)])
def test_rejeita_parametros_invalidos(tempo_limite: float, paciencia: float) -> None:
    """Tempo limite ou paciência negativos geram erro na construção do solver."""
    with pytest.raises(ValueError, match="deve"):
        Grasp(tempo_limite=tempo_limite, paciencia=paciencia)
