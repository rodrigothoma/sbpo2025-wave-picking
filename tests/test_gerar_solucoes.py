"""Testes da geração em lote com o checker oficial."""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from wave_picking import Solucao, avaliar, escrever_solucao, ler_instancia, ler_solucao
from wave_picking.solvers import GulosaPorCorredores

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def executar_gerador(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[], int]:
    """Configura o comando para ler instâncias e gravar soluções na pasta do teste."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    # A importação usa o mesmo diretório de módulos da execução pela linha de comando.
    import gerar_solucoes  # noqa: PLC0415

    monkeypatch.setattr(gerar_solucoes, "RAIZ", tmp_path)
    saida = tmp_path / "saida"
    monkeypatch.setattr(
        sys,
        "argv",
        ["gerar_solucoes.py", "--datasets", "b", "--saida", str(saida), "--solver", "gulosa"],
    )
    (tmp_path / "datasets" / "b").mkdir(parents=True)
    return gerar_solucoes.main


def test_publica_solucao_aprovada(
    executar_gerador: Callable[[], int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Grava a solução da gulosa no formato oficial e retorna sucesso."""
    arquivo = tmp_path / "datasets" / "b" / "instance_0001.txt"
    arquivo.write_bytes(arquivo_exemplo.read_bytes())
    destino = tmp_path / "saida" / "b" / arquivo.name
    destino.parent.mkdir(parents=True)
    destino.write_text("0\n0\n")

    assert executar_gerador() == 0

    instancia = ler_instancia(arquivo)
    solucao = ler_solucao(destino)
    assert solucao == GulosaPorCorredores().resolver(instancia)
    assert avaliar(instancia, solucao).viavel
    assert list(destino.parent.iterdir()) == [destino]


def test_publica_solucao_do_dinkelbach(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Com ``--solver dinkelbach``, o exemplo do enunciado chega ao ótimo 5."""
    arquivo = tmp_path / "datasets" / "b" / "instance_0001.txt"
    arquivo.write_bytes(arquivo_exemplo.read_bytes())
    saida = tmp_path / "saida"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            *("gerar_solucoes.py", "--datasets", "b", "--saida", str(saida)),
            *("--solver", "dinkelbach", "--tempo", "0.1", "--tempo-pli", "10"),
        ],
    )

    assert executar_gerador() == 0

    solucao = ler_solucao(saida / "b" / arquivo.name)
    assert avaliar(ler_instancia(arquivo), solucao).objetivo == 5


def _gerar_com_apenas_melhorias(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    publicada: Solucao,
) -> Solucao:
    """Publica ``publicada``, roda a gulosa com ``--apenas-melhorias`` e lê o resultado."""
    arquivo = tmp_path / "datasets" / "b" / "instance_0001.txt"
    arquivo.write_bytes(arquivo_exemplo.read_bytes())
    destino = tmp_path / "saida" / "b" / arquivo.name
    escrever_solucao(publicada, destino)
    monkeypatch.setattr(sys, "argv", [*sys.argv, "--apenas-melhorias"])
    assert executar_gerador() == 0
    return ler_solucao(destino)


def test_apenas_melhorias_mantem_publicada_melhor(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A gulosa (razão 10/3) não substitui a solução ótima publicada (razão 5)."""
    otima = Solucao([0, 1, 2, 4], [1, 3])
    resultado = _gerar_com_apenas_melhorias(
        executar_gerador, arquivo_exemplo, tmp_path, monkeypatch, otima
    )
    assert resultado == otima


def test_apenas_melhorias_substitui_publicada_pior(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A gulosa (razão 10/3) substitui uma solução publicada pior (razão 2,5)."""
    resultado = _gerar_com_apenas_melhorias(
        executar_gerador, arquivo_exemplo, tmp_path, monkeypatch, Solucao([0, 4], [0, 1])
    )
    assert resultado == GulosaPorCorredores().resolver(ler_instancia(arquivo_exemplo))


def test_publica_solucao_do_solver_completo(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Com ``--solver completo``, o exemplo do enunciado chega ao ótimo 5."""
    arquivo = tmp_path / "datasets" / "b" / "instance_0001.txt"
    arquivo.write_bytes(arquivo_exemplo.read_bytes())
    saida = tmp_path / "saida"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            *("gerar_solucoes.py", "--datasets", "b", "--saida", str(saida), "--solver"),
            *("completo", "--tempo", "0.1", "--tempo-busca", "5", "--tempo-k-fixo", "5"),
            *("--tempo-pli", "5"),
        ],
    )

    assert executar_gerador() == 0

    solucao = ler_solucao(saida / "b" / arquivo.name)
    assert avaliar(ler_instancia(arquivo), solucao).objetivo == 5


def test_preserva_arquivo_apos_rejeicao_do_checker(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Mantém os bytes anteriores e processa a próxima instância após a rejeição."""
    dataset = tmp_path / "datasets" / "b"
    conteudo, _ = arquivo_exemplo.read_text().strip().rsplit("\n", 1)
    (dataset / "instance_0001.txt").write_text(f"{conteudo}\n100 120\n")
    (dataset / "instance_0002.txt").write_bytes(arquivo_exemplo.read_bytes())
    saida = tmp_path / "saida" / "b"
    saida.mkdir(parents=True)
    anterior = saida / "instance_0001.txt"
    conteudo_anterior = b"4\n0\n1\n2\n4\n2\n1\n3\n"
    anterior.write_bytes(conteudo_anterior)

    assert executar_gerador() == 1

    assert anterior.read_bytes() == conteudo_anterior
    assert sorted(caminho.name for caminho in saida.iterdir()) == [
        "instance_0001.txt",
        "instance_0002.txt",
    ]
    relatorio = capsys.readouterr()
    assert "b/instance_0001.txt" in relatorio.err
    assert "checker oficial não aprovou" in relatorio.err
    assert "1/2 soluções aprovadas" in relatorio.out


def test_rejeita_saida_dentro_de_datasets(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Recusa a saída em datasets e preserva os bytes da instância de entrada."""
    datasets = tmp_path / "datasets"
    arquivo = datasets / "b" / "instance_0001.txt"
    conteudo_original = arquivo_exemplo.read_bytes()
    arquivo.write_bytes(conteudo_original)
    monkeypatch.setattr(
        sys, "argv", ["gerar_solucoes.py", "--datasets", "b", "--saida", str(datasets)]
    )

    assert executar_gerador() == 1

    assert arquivo.read_bytes() == conteudo_original
    relatorio = capsys.readouterr()
    assert "b/instance_0001.txt" in relatorio.err
    assert "o destino da solução fica dentro de datasets/" in relatorio.err


def test_resolve_em_paralelo(
    executar_gerador: Callable[[], int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Com dois processos, as duas instâncias são resolvidas e relatadas na ordem."""
    dataset = tmp_path / "datasets" / "b"
    for nome in ["instance_0001.txt", "instance_0002.txt"]:
        (dataset / nome).write_bytes(arquivo_exemplo.read_bytes())
    saida = tmp_path / "saida"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            *("gerar_solucoes.py", "--datasets", "b", "--saida", str(saida)),
            *("--tempo", "0.1", "--processos", "2"),
        ],
    )

    assert executar_gerador() == 0

    for nome in ["instance_0001.txt", "instance_0002.txt"]:
        assert avaliar(ler_instancia(dataset / nome), ler_solucao(saida / "b" / nome)).objetivo == 5
    relatorio = capsys.readouterr().out
    assert relatorio.index("instance_0001.txt") < relatorio.index("instance_0002.txt")
    assert "2/2 soluções aprovadas" in relatorio
