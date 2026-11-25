"""Testes do modelo de PLI do subproblema paramétrico."""

from __future__ import annotations

from dataclasses import replace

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


def _modelo_com_k_fixo(instancia: Instancia, k: int, exigir_lb: bool) -> ModeloParametrico:
    """Modelo do exemplo que maximiza unidades com exatamente ``k`` corredores."""
    modelo = ModeloParametrico(instancia, range(5), range(5), com_cobertura=False)
    modelo.definir_lambda(0.0)
    modelo.fixar_numero_de_corredores(k)
    modelo.exigir_lb(exigir_lb)
    return modelo


def test_k_fixo_encontra_os_corredores_da_solucao_otima(instancia_exemplo: Instancia) -> None:
    """Com 2 corredores, o máximo de unidades (10) está nos corredores 1 e 3."""
    resultado = _modelo_com_k_fixo(instancia_exemplo, 2, exigir_lb=True).resolver(10.0)
    assert resultado.otimo
    assert resultado.solucao is not None
    assert sorted(resultado.solucao.corredores) == [1, 3]
    assert unidades_da_onda(instancia_exemplo, resultado.solucao.pedidos) == 10


def test_sem_exigir_lb_o_modelo_sempre_tem_solucao(instancia_exemplo: Instancia) -> None:
    """Com 1 corredor o máximo é 5 unidades (corredor 4): LB = 6 é inalcançável.

    Sem exigir LB, o modelo continua tendo solução.
    """
    instancia = replace(instancia_exemplo, lb=6)
    assert _modelo_com_k_fixo(instancia, 1, exigir_lb=True).resolver(10.0).solucao is None
    resultado = _modelo_com_k_fixo(instancia, 1, exigir_lb=False).resolver(10.0)
    assert resultado.solucao is not None
    assert len(resultado.solucao.corredores) == 1


def test_relaxacao_linear_respeita_o_numero_de_corredores(instancia_exemplo: Instancia) -> None:
    """Na relaxação, os valores (possivelmente fracionários) dos y somam k."""
    modelo = _modelo_com_k_fixo(instancia_exemplo, 2, exigir_lb=False)
    modelo.relaxar_integralidade(True)
    modelo.resolver(10.0)
    assert sum(modelo.valores_dos_corredores().values()) == pytest.approx(2.0)
