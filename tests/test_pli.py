"""Testes do modelo de PLI do subproblema paramétrico."""

from __future__ import annotations

import pytest

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.avaliacao import unidades_da_onda
from wave_picking.pli import ModeloParametrico, ResultadoPLI

TEMPO_LIMITE_TESTE = 10.0


def _resolver_exemplo(instancia: Instancia, lambda_: float, com_cobertura: bool) -> ResultadoPLI:
    """Resolve ``F(λ)`` no exemplo do enunciado com todos os pedidos e corredores."""
    modelo = ModeloParametrico(instancia, range(5), range(5), com_cobertura)
    modelo.definir_lambda(lambda_)
    return modelo.resolver(TEMPO_LIMITE_TESTE)


def _valor(instancia: Instancia, solucao: Solucao, lambda_: float) -> float:
    """Calcula ``Σ u_o x_o - λ Σ y_a`` de uma solução."""
    return unidades_da_onda(instancia, solucao.pedidos) - lambda_ * len(solucao.corredores)


@pytest.mark.parametrize("com_cobertura", [False, True])
@pytest.mark.parametrize(("lambda_", "valor_otimo"), [(0.0, 12.0), (4.0, 2.0), (5.0, 0.0)])
def test_resolve_o_subproblema_do_exemplo(
    instancia_exemplo: Instancia, com_cobertura: bool, lambda_: float, valor_otimo: float
) -> None:
    """F(0) = UB = 12; F(4) = 10 - 4 x 2 = 2; F(5) = 0 porque 5 é a razão ótima."""
    resultado = _resolver_exemplo(instancia_exemplo, lambda_, com_cobertura)
    assert resultado.otimo
    assert resultado.solucao is not None
    assert avaliar(instancia_exemplo, resultado.solucao).viavel
    assert _valor(instancia_exemplo, resultado.solucao, lambda_) == pytest.approx(valor_otimo)


def test_solucao_de_f_zero_no_lambda_otimo_tem_razao_otima(instancia_exemplo: Instancia) -> None:
    """No λ ótimo a solução do subproblema atinge a razão ótima do exemplo."""
    resultado = _resolver_exemplo(instancia_exemplo, 5.0, com_cobertura=False)
    assert resultado.solucao is not None
    assert avaliar(instancia_exemplo, resultado.solucao).objetivo == pytest.approx(5.0)


def test_aceita_solucao_sugerida(instancia_exemplo: Instancia) -> None:
    """A solução ótima sugerida é mantida quando já é ótima para o λ."""
    modelo = ModeloParametrico(instancia_exemplo, range(5), range(5), com_cobertura=False)
    modelo.definir_lambda(5.0)
    modelo.sugerir_solucao(Solucao([0, 1, 2, 4], [1, 3]))
    resultado = modelo.resolver(TEMPO_LIMITE_TESTE)
    assert resultado.solucao is not None
    assert _valor(instancia_exemplo, resultado.solucao, 5.0) == pytest.approx(0.0)


def test_modelo_restrito_ignora_corredores_de_fora(instancia_exemplo: Instancia) -> None:
    """Só os corredores do modelo podem ser escolhidos."""
    modelo = ModeloParametrico(instancia_exemplo, range(5), [1, 3], com_cobertura=False)
    modelo.definir_lambda(0.0)
    resultado = modelo.resolver(TEMPO_LIMITE_TESTE)
    assert resultado.solucao is not None
    assert set(resultado.solucao.corredores) <= {1, 3}
    assert unidades_da_onda(instancia_exemplo, resultado.solucao.pedidos) == 10
