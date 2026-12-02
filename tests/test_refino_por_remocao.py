"""Testes do refino por fechamento de corredor e remoção de pedido."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from wave_picking import Instancia, avaliar, ler_instancia
from wave_picking.solvers import GulosaPorCorredores
from wave_picking.solvers.refino import SolverRefinoPorRemocao

RAIZ = Path(__file__).resolve().parents[1]


def test_exemplo_do_enunciado_permanece_viavel(instancia_exemplo: Instancia) -> None:
    """O refino devolve uma onda viável e não ultrapassa o ótimo conhecido."""
    solucao = SolverRefinoPorRemocao().resolver(instancia_exemplo)

    avaliacao = avaliar(instancia_exemplo, solucao)
    assert avaliacao.viavel
    assert avaliacao.objetivo <= 5.0


def test_a0020_fica_entre_a_gulosa_e_o_optimo() -> None:
    """Em a/0020 o ganho é real, mas o ótimo 5,0 fica para o roadmap."""
    instancia = ler_instancia(RAIZ / "datasets" / "a" / "instance_0020.txt")
    gulosa = GulosaPorCorredores().resolver(instancia)

    solucao = SolverRefinoPorRemocao().resolver(instancia)

    avaliacao = avaliar(instancia, solucao)
    assert avaliacao.viavel
    assert 10 / 3 < avaliacao.objetivo <= 5.0
    assert set(solucao.corredores) < set(gulosa.corredores)
    assert set(solucao.pedidos) < set(gulosa.pedidos)


def test_nunca_pior_que_a_gulosa(instancia_exemplo: Instancia) -> None:
    """Nenhuma aceitação pode reduzir o objetivo da solução inicial."""
    gulosa = GulosaPorCorredores().resolver(instancia_exemplo)

    solucao = SolverRefinoPorRemocao().resolver(instancia_exemplo)

    objetivo_gulosa = avaliar(instancia_exemplo, gulosa).objetivo
    assert avaliar(instancia_exemplo, solucao).objetivo >= objetivo_gulosa


def test_lb_e_respeitado(instancia_exemplo: Instancia) -> None:
    """Remoção que derrubaria as unidades abaixo de LB é rejeitada."""
    instancia = replace(instancia_exemplo, lb=10)

    solucao = SolverRefinoPorRemocao().resolver(instancia)

    avaliacao = avaliar(instancia, solucao)
    assert avaliacao.viavel
    assert avaliacao.unidades >= instancia.lb


def test_teto_zero_devolve_a_gulosa(instancia_exemplo: Instancia) -> None:
    """Sem avaliações permitidas, a gulosa é devolvida como fallback."""
    solver = SolverRefinoPorRemocao(max_avaliacoes=0)

    solucao = solver.resolver(instancia_exemplo)

    assert solucao == GulosaPorCorredores().resolver(instancia_exemplo)
    assert solver.ultima_execucao.avaliacoes == 0
    assert solver.ultima_execucao.atingiu_limite


def test_registra_avaliacoes(instancia_exemplo: Instancia) -> None:
    """As estatísticas informam quantas candidatas foram avaliadas."""
    solver = SolverRefinoPorRemocao()

    solver.resolver(instancia_exemplo)

    assert solver.ultima_execucao.avaliacoes > 0
    assert not solver.ultima_execucao.atingiu_limite


def test_rejeita_teto_negativo() -> None:
    """Um teto negativo não é uma configuração válida."""
    with pytest.raises(ValueError, match="max_avaliacoes"):
        SolverRefinoPorRemocao(max_avaliacoes=-1)


def test_repete_o_ciclo_depois_de_uma_melhoria(monkeypatch: pytest.MonkeyPatch) -> None:
    """Se um ciclo melhora a onda, o refino tenta outro ciclo antes de parar."""
    ciclos: list[int] = []
    fechar_original = SolverRefinoPorRemocao._fechar_corredores

    def contar_ciclos(self: SolverRefinoPorRemocao, *argumentos: object) -> bool:
        ciclos.append(1)
        # Os argumentos (instância e estado privado do refino) são repassados sem mudança.
        return fechar_original(self, *argumentos)  # type: ignore[arg-type]

    monkeypatch.setattr(SolverRefinoPorRemocao, "_fechar_corredores", contar_ciclos)
    instancia = ler_instancia(RAIZ / "datasets" / "a" / "instance_0020.txt")

    solver = SolverRefinoPorRemocao()
    solver.resolver(instancia)

    assert solver.ultima_execucao.melhorias > 0
    assert len(ciclos) >= 2
