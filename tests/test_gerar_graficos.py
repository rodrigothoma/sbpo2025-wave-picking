"""Testes do script de geração de figuras, sem exigir matplotlib."""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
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


@pytest.fixture
def modulo_graficos(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Carrega o script de geração de figuras."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import gerar_graficos  # noqa: PLC0415

    return gerar_graficos


def _escrever_tabela(caminho: Path, objetivos: dict[str, float]) -> None:
    """Grava uma tabela mínima com duas instâncias."""
    melhores = {"a/instance_0001.txt": 2.0, "b/instance_0001.txt": 4.0}
    with caminho.open("w", newline="") as saida:
        escritor = csv.DictWriter(saida, fieldnames=COLUNAS)
        escritor.writeheader()
        for chave, objetivo in objetivos.items():
            dataset, instancia = chave.split("/")
            melhor = melhores[chave]
            escritor.writerow(
                {
                    "dataset": dataset,
                    "instancia": instancia,
                    "melhor": melhor,
                    "objetivo": objetivo,
                    "viavel": True,
                    "razao": objetivo / melhor,
                    "perda_absoluta": melhor - objetivo,
                    "gap_%": 100 * (melhor - objetivo) / melhor,
                    "obs": "",
                }
            )


def test_preparar_dados_unas_as_tabelas(modulo_graficos: ModuleType, tmp_path: Path) -> None:
    """Os dados preparados trazem métricas, evoluções e perdas das duas tabelas."""
    antes = tmp_path / "antes.csv"
    depois = tmp_path / "depois.csv"
    _escrever_tabela(antes, {"a/instance_0001.txt": 1.5, "b/instance_0001.txt": 2.0})
    _escrever_tabela(depois, {"a/instance_0001.txt": 1.8, "b/instance_0001.txt": 2.4})

    dados = modulo_graficos.preparar_dados(antes, depois)

    assert len(dados.antes) == 2
    assert len(dados.evolucoes) == 2
    assert [(linha.grupo, linha.metrica) for linha in dados.metricas] == [
        ("a", "Média das razões"),
        ("a", "Razão das somas"),
        ("b", "Média das razões"),
        ("b", "Razão das somas"),
        ("global", "Média das razões"),
        ("global", "Razão das somas"),
    ]
    assert dados.perdas[0].chave == "b/instance_0001.txt"
    assert dados.diagrama.nome == "instance_0020"
    assert [conjunto.nome for conjunto in dados.diagrama.conjuntos] == [
        "gulosa",
        "refino",
        "ótimo",
    ]


def test_valida_formatos(modulo_graficos: ModuleType) -> None:
    """Apenas PNG e SVG são aceitos, e pelo menos um deve ser pedido."""
    assert modulo_graficos._validar_formatos(["png", "svg"]) is None

    with pytest.raises(ValueError, match="não suportados"):
        modulo_graficos._validar_formatos(["jpg"])
    with pytest.raises(ValueError, match="ao menos um"):
        modulo_graficos._validar_formatos([])


def test_main_recusa_tabela_ausente(
    modulo_graficos: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """O script falha explicitamente quando uma tabela de entrada não existe."""
    depois = tmp_path / "depois.csv"
    _escrever_tabela(depois, {"a/instance_0001.txt": 1.0, "b/instance_0001.txt": 2.0})
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "gerar_graficos.py",
            "--antes",
            str(tmp_path / "ausente.csv"),
            "--depois",
            str(depois),
        ],
    )

    with pytest.raises(FileNotFoundError, match="tabela não encontrada"):
        modulo_graficos.main()
