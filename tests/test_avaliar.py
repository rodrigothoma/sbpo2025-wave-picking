"""Testes do script de comparação com os melhores valores conhecidos."""

from __future__ import annotations

import csv
from pathlib import Path
from types import ModuleType

import pytest

from wave_picking import Avaliacao, Solucao, escrever_solucao

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def modulo_avaliar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Carrega o script com a raiz apontando para a pasta do teste."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import avaliar  # noqa: PLC0415

    monkeypatch.setattr(avaliar, "RAIZ", tmp_path)
    return avaliar


def test_sem_solucao_conta_perda_total(modulo_avaliar: ModuleType, tmp_path: Path) -> None:
    """Uma instância ausente tem perda igual ao melhor e objetivo zero nas métricas."""
    referencia = modulo_avaliar.Referencia("b", "instance_0001.txt", 10.0)
    linha = modulo_avaliar.comparar(referencia, tmp_path / "solucoes", False)

    assert not linha.viavel
    assert linha.perda_absoluta == 10.0
    assert modulo_avaliar.pares_metricas([linha]) == [(0.0, 10.0)]


def test_inviavel_conta_objetivo_zero_nas_metricas(
    modulo_avaliar: ModuleType, arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Uma solução inviável mantém o objetivo no CSV, mas conta zero nas métricas."""
    diretorio_instancias = tmp_path / "datasets" / "b"
    diretorio_instancias.mkdir(parents=True)
    (diretorio_instancias / "instance_0001.txt").write_bytes(arquivo_exemplo.read_bytes())
    arquivo_solucao = tmp_path / "solucoes" / "b" / "instance_0001.txt"
    escrever_solucao(Solucao([4], [0]), arquivo_solucao)

    referencia = modulo_avaliar.Referencia("b", "instance_0001.txt", 10.0)
    linha = modulo_avaliar.comparar(referencia, tmp_path / "solucoes", False)

    assert not linha.viavel
    assert linha.objetivo == 1.0
    assert linha.perda_absoluta == 10.0
    assert modulo_avaliar.pares_metricas([linha]) == [(0.0, 10.0)]


def test_csv_registra_perda_absoluta(modulo_avaliar: ModuleType, tmp_path: Path) -> None:
    """A coluna de perda absoluta aparece no CSV com o valor calculado."""
    linha = modulo_avaliar.LinhaComparacao("b", "instance_0001.txt", 10.0)
    linha.registrar_avaliacao(Avaliacao(True, 4.0, 4))
    arquivo = tmp_path / "comparacao.csv"

    modulo_avaliar.salvar_csv([linha], arquivo)

    with arquivo.open() as entrada:
        registro = next(csv.DictReader(entrada))
    assert registro["perda_absoluta"] == "6.0"


def test_relatorio_imprime_as_duas_metricas(
    modulo_avaliar: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    """O relatório mostra separadamente a média das razões e a razão das somas."""
    primeira = modulo_avaliar.LinhaComparacao("b", "instance_0001.txt", 2.0)
    primeira.registrar_avaliacao(Avaliacao(True, 1.0, 1))
    segunda = modulo_avaliar.LinhaComparacao("b", "instance_0002.txt", 10.0)
    segunda.registrar_avaliacao(Avaliacao(True, 3.0, 3))

    modulo_avaliar.imprimir_relatorio([primeira, segunda], ["b"])

    saida = capsys.readouterr().out
    assert "razão média global: 0.4000" in saida
    assert "razão das somas global: 0.3333" in saida
