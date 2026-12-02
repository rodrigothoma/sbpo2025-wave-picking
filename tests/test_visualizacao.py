"""Testes da preparação de dados para as figuras."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from wave_picking import Instancia, Solucao
from wave_picking.visualizacao import (
    EvolucaoInstancia,
    RegistroComparacao,
    comparar_metricas,
    evolucao_por_instancia,
    ler_comparacao,
    maiores_perdas,
    preparar_diagrama_a0020,
    resumir,
    resumir_ganhos,
    rotulo_curto,
)

COLUNAS = [
    "dataset",
    "instancia",
    "melhor",
    "objetivo",
    "viavel",
    "razao",
    "perda_absoluta",
    "gap_%",
    "obs",
]


def _registro(
    dataset: str,
    instancia: str,
    objetivo: float,
    melhor: float,
    viavel: bool = True,
) -> RegistroComparacao:
    """Monta um registro com as métricas coerentes com o objetivo informado."""
    razao = objetivo / melhor if viavel else 0.0
    perda = melhor - objetivo if viavel else melhor
    return RegistroComparacao(dataset, instancia, objetivo, melhor, viavel, razao, perda)


def test_ler_comparacao_converte_colunas(tmp_path: Path) -> None:
    """A leitura converte números, viabilidade e mantém a ordem do CSV."""
    arquivo = tmp_path / "comparacao.csv"
    with arquivo.open("w", newline="") as saida:
        escritor = csv.DictWriter(saida, fieldnames=COLUNAS)
        escritor.writeheader()
        escritor.writerow(
            {
                "dataset": "b",
                "instancia": "instance_0001.txt",
                "melhor": "2",
                "objetivo": "1.5",
                "viavel": "True",
                "razao": "0.75",
                "perda_absoluta": "0.5",
                "gap_%": "25.0",
                "obs": "",
            }
        )

    registros = ler_comparacao(arquivo)

    assert registros == [_registro("b", "instance_0001.txt", 1.5, 2.0)]


def test_resumir_conta_inviavel_com_objetivo_zero() -> None:
    """A razão das somas inclui o objetivo zero de uma solução inviável."""
    registros = [
        _registro("a", "instance_0001.txt", 1.0, 2.0),
        _registro("a", "instance_0002.txt", 0.0, 2.0, viavel=False),
    ]

    resumo = resumir(registros)

    assert resumo.media_razoes == pytest.approx(0.25)
    assert resumo.razao_somas == pytest.approx(0.25)


def test_comparar_metricas_inclui_o_total() -> None:
    """A comparação traz duas métricas para o dataset e duas para o total."""
    antes = [_registro("a", "instance_0001.txt", 1.0, 2.0)]
    depois = [_registro("a", "instance_0001.txt", 1.5, 2.0)]

    linhas = comparar_metricas(antes, depois)

    assert [(linha.grupo, linha.metrica) for linha in linhas] == [
        ("a", "Média das razões"),
        ("a", "Razão das somas"),
        ("global", "Média das razões"),
        ("global", "Razão das somas"),
    ]
    assert all(linha.ganho == pytest.approx(0.25) for linha in linhas)


def test_evolucao_rejeita_tabelas_diferentes() -> None:
    """A evolução exige que antes e depois cubram as mesmas instâncias."""
    antes = [_registro("a", "instance_0001.txt", 1.0, 2.0)]
    depois = [_registro("a", "instance_0002.txt", 1.5, 2.0)]

    with pytest.raises(ValueError, match="conjuntos diferentes"):
        evolucao_por_instancia(antes, depois)


def test_evolucao_calcula_ganho_por_instancia() -> None:
    """O ganho é a diferença entre a razão depois e a razão antes."""
    antes = [_registro("b", "instance_0001.txt", 1.0, 2.0)]
    depois = [_registro("b", "instance_0001.txt", 1.6, 2.0)]

    evolucoes = evolucao_por_instancia(antes, depois)

    assert evolucoes[0].chave == "b/instance_0001.txt"
    assert evolucoes[0].ganho == pytest.approx(0.3)


def test_maiores_perdas_ordena_e_limita() -> None:
    """As perdas vêm em ordem decrescente e respeitam o limite pedido."""
    registros = [
        _registro("a", "instance_0001.txt", 1.0, 2.0),
        _registro("a", "instance_0002.txt", 0.0, 3.0),
        _registro("a", "instance_0003.txt", 1.0, 3.0),
    ]

    perdas = maiores_perdas(registros, quantidade=2)

    assert [(perda.chave, perda.perda_absoluta) for perda in perdas] == [
        ("a/instance_0002.txt", 3.0),
        ("a/instance_0003.txt", 2.0),
    ]


def test_resumir_ganhos_conta_melhorias_iguais_e_pioradas() -> None:
    """O resumo separa melhorias, empates e pioradas por dataset."""
    evolucoes = [
        EvolucaoInstancia(
            "a", f"instance_000{i}.txt", f"a/instance_000{i}.txt", 0.5, 0.5 + ganho, ganho
        )
        for i, ganho in enumerate((0.1, 0.0, -0.1), start=1)
    ]

    resumos = resumir_ganhos(evolucoes)

    assert resumos[0].melhoradas == 1
    assert resumos[0].iguais == 1
    assert resumos[0].pioradas == 1
    assert resumos[0].ganho_medio == pytest.approx(0.0)


def test_preparar_diagrama_a0020() -> None:
    """O diagrama mostra gulosa, refino e ótimo com unidades e objetivos corretos."""
    instancia = Instancia(
        nome="instance_0020",
        n_itens=5,
        pedidos=[
            {0: 3, 2: 1},
            {1: 1, 3: 1},
            {2: 1, 4: 2},
            {0: 1, 2: 2, 3: 1, 4: 1},
            {1: 1},
        ],
        corredores=[
            {0: 2, 1: 1, 2: 1, 4: 1},
            {0: 2, 1: 1, 2: 2, 4: 1},
            {1: 2, 3: 1, 4: 2},
            {0: 2, 1: 1, 3: 1, 4: 1},
            {1: 1, 2: 2, 3: 1, 4: 2},
        ],
        lb=5,
        ub=12,
    )
    gulosa = Solucao([4, 1, 2, 0], [1, 4, 0])
    refino = Solucao([0, 2, 4], [0, 1])
    otimo = Solucao([1, 2], [4])

    diagrama = preparar_diagrama_a0020(instancia, gulosa, refino, otimo)

    assert diagrama.unidades_pedido == [4, 2, 3, 5, 1]
    assert diagrama.unidades_corredor == [5, 6, 5, 5, 6]
    assert [
        (conjunto.nome, conjunto.pedidos, conjunto.corredores, conjunto.unidades)
        for conjunto in diagrama.conjuntos
    ] == [
        ("gulosa", (0, 1, 2, 4), (0, 1, 4), 10),
        ("refino", (0, 2, 4), (0, 1), 8),
        ("ótimo", (1, 2), (4,), 5),
    ]
    assert [conjunto.objetivo for conjunto in diagrama.conjuntos] == pytest.approx(
        [10 / 3, 4.0, 5.0]
    )


def test_rotulo_curto() -> None:
    """Os rótulos das figuras abrevião o nome ``instance_XXXX.txt``."""
    assert rotulo_curto("x/instance_0010.txt") == "x/0010"
    assert rotulo_curto("a/instance_0020.txt") == "a/0020"
    assert rotulo_curto("sem-barra") == "sem-barra"
