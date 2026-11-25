"""Testes da verificação de viabilidade e do cálculo do objetivo."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from wave_picking import Instancia, Solucao, avaliar, escrever_solucao, resumir_metricas

CHECKER_OFICIAL = Path(__file__).resolve().parent.parent / "oficial" / "checker.py"

SOLUCOES_VIAVEIS_DO_ENUNCIADO = [
    pytest.param(Solucao([0, 4], [0, 1]), 5, 2.5, id="pedidos-0-4"),
    pytest.param(Solucao([0, 2, 3], [1, 3, 4]), 12, 4.0, id="pedidos-0-2-3"),
    pytest.param(Solucao([0, 1, 2, 4], [1, 3]), 10, 5.0, id="otima"),
]

SOLUCOES_INVIAVEIS = [
    pytest.param(Solucao([4], [0]), "unidades=1 fora de [5, 12]", id="abaixo-do-lb"),
    pytest.param(
        Solucao([0, 1, 2, 3, 4], [0, 1, 2, 3, 4]), "unidades=15 fora de [5, 12]", id="acima-do-ub"
    ),
    pytest.param(Solucao([0, 4], [0]), "item 0: demanda 3 > oferta 2", id="sem-estoque"),
]


@pytest.mark.parametrize(("solucao", "unidades", "objetivo"), SOLUCOES_VIAVEIS_DO_ENUNCIADO)
def test_solucoes_viaveis_do_enunciado(
    instancia_exemplo: Instancia, solucao: Solucao, unidades: int, objetivo: float
) -> None:
    """As três ondas apresentadas no enunciado são viáveis, com os valores citados."""
    avaliacao = avaliar(instancia_exemplo, solucao)
    assert avaliacao.viavel
    assert avaliacao.unidades == unidades
    assert avaliacao.objetivo == pytest.approx(objetivo)
    assert avaliacao.motivo == ""


@pytest.mark.parametrize(("solucao", "motivo"), SOLUCOES_INVIAVEIS)
def test_solucoes_inviaveis_informam_o_motivo(
    instancia_exemplo: Instancia, solucao: Solucao, motivo: str
) -> None:
    """Cada restrição violada é identificada na mensagem de motivo."""
    avaliacao = avaliar(instancia_exemplo, solucao)
    assert not avaliacao.viavel
    assert avaliacao.motivo == motivo


def test_indices_repetidos_contam_uma_vez(instancia_exemplo: Instancia) -> None:
    """Assim como no checker oficial, pedidos e corredores repetidos são ignorados."""
    avaliacao = avaliar(instancia_exemplo, Solucao([0, 0, 4], [0, 1, 1]))
    assert avaliacao.viavel
    assert avaliacao.objetivo == pytest.approx(2.5)


def test_sem_corredores_tem_objetivo_zero(instancia_exemplo: Instancia) -> None:
    """Sem corredores visitados o objetivo é 0 (e a onda não tem estoque)."""
    avaliacao = avaliar(instancia_exemplo, Solucao([0, 4], []))
    assert not avaliacao.viavel
    assert avaliacao.objetivo == 0.0


@pytest.mark.parametrize(
    "solucao",
    [Solucao([0, 1, 2, 4], [1, 3]), Solucao([0, 4], [0]), Solucao([4], [0])],
    ids=["otima", "sem-estoque", "abaixo-do-lb"],
)
def test_concorda_com_o_checker_oficial(
    instancia_exemplo: Instancia, arquivo_exemplo: Path, tmp_path: Path, solucao: Solucao
) -> None:
    """A viabilidade e o objetivo coincidem com os de ``oficial/checker.py``."""
    arquivo_solucao = tmp_path / "solucao.txt"
    escrever_solucao(solucao, arquivo_solucao)
    saida = subprocess.run(
        [sys.executable, str(CHECKER_OFICIAL), str(arquivo_exemplo), str(arquivo_solucao)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    avaliacao = avaliar(instancia_exemplo, solucao)
    assert f"Is solution feasible: {avaliacao.viavel}" in saida
    if avaliacao.viavel:
        assert f"Objective function value: {avaliacao.objetivo}" in saida


def test_resume_media_e_razao_das_somas() -> None:
    """As duas métricas diferem quando os objetivos não são proporcionais aos melhores."""
    resumo = resumir_metricas([(1.0, 2.0), (3.0, 10.0)])
    assert resumo.media_razoes == pytest.approx(0.4)
    assert resumo.razao_somas == pytest.approx(4 / 12)


def test_resumo_sem_instancias_e_zero() -> None:
    """Sem instâncias, as duas métricas são zero."""
    resumo = resumir_metricas([])
    assert resumo.media_razoes == 0.0
    assert resumo.razao_somas == 0.0


def test_resumo_conta_objetivo_zero() -> None:
    """Instância inviável ou ausente entra com objetivo zero nas duas métricas."""
    resumo = resumir_metricas([(0.0, 10.0), (10.0, 10.0)])
    assert resumo.media_razoes == pytest.approx(0.5)
    assert resumo.razao_somas == pytest.approx(0.5)


def test_resumo_rejeita_melhor_zero() -> None:
    """Melhor valor zero tornaria a razão indefinida."""
    with pytest.raises(ValueError, match="melhor valor conhecido"):
        resumir_metricas([(1.0, 0.0)])
