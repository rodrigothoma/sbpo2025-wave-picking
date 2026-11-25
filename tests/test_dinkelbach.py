"""Testes do Dinkelbach com PLI."""

from __future__ import annotations

from dataclasses import replace

import pytest

from wave_picking import Instancia, Solucao, avaliar
from wave_picking.pli import ResultadoPLI
from wave_picking.solvers import Dinkelbach, GulosaPorCorredores, Solver, dinkelbach

TEMPO_LIMITE_TESTE = 10.0


class _SolverFixo:
    """Solver de teste que sempre devolve a mesma solução."""

    def __init__(self, solucao: Solucao) -> None:
        """Guarda a solução a devolver."""
        self.solucao = solucao

    def resolver(self, instancia: Instancia) -> Solucao:
        """Devolve a solução fixa, ignorando a instância."""
        return self.solucao


@pytest.mark.parametrize("limite_pares_cobertura", [0, 1_000])
def test_chega_ao_otimo_do_exemplo(
    instancia_exemplo: Instancia, limite_pares_cobertura: int
) -> None:
    """Partindo da gulosa (razão 10/3), o Dinkelbach chega ao ótimo 5, com e sem cobertura."""
    solver: Solver = Dinkelbach(
        GulosaPorCorredores(), TEMPO_LIMITE_TESTE, limite_pares_cobertura=limite_pares_cobertura
    )
    avaliacao = avaliar(instancia_exemplo, solver.resolver(instancia_exemplo))
    assert avaliacao.viavel
    assert avaliacao.objetivo == pytest.approx(5.0)


def test_nao_altera_solucao_ja_otima(instancia_exemplo: Instancia) -> None:
    """Se a solução inicial já é ótima, ela é devolvida sem mudanças."""
    otima = Solucao([0, 1, 2, 4], [1, 3])
    assert Dinkelbach(_SolverFixo(otima), TEMPO_LIMITE_TESTE).resolver(instancia_exemplo) == otima


def test_devolve_solucao_inicial_inviavel(instancia_exemplo: Instancia) -> None:
    """Sem solução inicial viável não há λ de partida: a inicial é devolvida."""
    instancia = replace(instancia_exemplo, lb=100)
    inicial = Solucao([4], [0])
    assert Dinkelbach(_SolverFixo(inicial), TEMPO_LIMITE_TESTE).resolver(instancia) == inicial


def test_sem_tempo_devolve_solucao_inicial(instancia_exemplo: Instancia) -> None:
    """Com tempo zero para o PLI, a resposta é a do solver inicial."""
    inicial = Solucao([0, 4], [0, 1])
    assert Dinkelbach(_SolverFixo(inicial), tempo_limite=0).resolver(instancia_exemplo) == inicial


def test_rejeita_tempo_negativo() -> None:
    """Tempos negativos são erro de configuração."""
    with pytest.raises(ValueError, match="não negativos"):
        Dinkelbach(GulosaPorCorredores(), tempo_limite=-1)


class _ModeloSemMelhoria:
    """Modelo falso que nunca encontra solução e registra o tempo de cada resolução."""

    tempos: list[float]

    def __init__(self, *_: object) -> None:
        """Começa sem resoluções registradas."""
        _ModeloSemMelhoria.tempos = []

    def definir_lambda(self, lambda_: float) -> None:
        """Ignora o λ."""

    def sugerir_solucao(self, solucao: Solucao) -> None:
        """Ignora a sugestão."""

    def resolver(self, tempo_limite: float) -> ResultadoPLI:
        """Registra o tempo pedido e devolve um resultado sem solução."""
        _ModeloSemMelhoria.tempos.append(tempo_limite)
        return ResultadoPLI(solucao=None, otimo=False, limitante=0.0)


def test_sem_melhoria_tenta_de_novo_com_todo_o_tempo_restante(
    instancia_exemplo: Instancia, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Após uma iteração sem melhoria, a seguinte usa o tempo restante e o método para."""
    monkeypatch.setattr(dinkelbach, "ModeloParametrico", _ModeloSemMelhoria)
    inicial = Solucao([0, 4], [0, 1])
    solver = Dinkelbach(_SolverFixo(inicial), tempo_limite=100, tempo_por_iteracao=1)

    assert solver.resolver(instancia_exemplo) == inicial
    primeiro, segundo = _ModeloSemMelhoria.tempos
    assert primeiro == 1
    assert segundo == pytest.approx(100, abs=1)
