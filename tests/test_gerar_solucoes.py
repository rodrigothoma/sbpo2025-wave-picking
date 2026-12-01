"""Testes da geração em lote com o checker oficial e o porteiro de entrega."""

from __future__ import annotations

import csv
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from wave_picking import (
    Instancia,
    Solucao,
    avaliar,
    escrever_solucao,
    ler_instancia,
    ler_solucao,
)
from wave_picking.solvers import GulosaPorCorredores
from wave_picking.solvers.refino import EstatisticasRefino, SolverRefinoPorRemocao

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def modulo_gerador(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Configura o módulo do gerador para usar a raiz e as pastas do teste."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import gerar_solucoes  # noqa: PLC0415

    monkeypatch.setattr(gerar_solucoes, "RAIZ", tmp_path)
    (tmp_path / "datasets" / "b").mkdir(parents=True, exist_ok=True)
    return gerar_solucoes


@pytest.fixture
def executar_gerador(
    modulo_gerador: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[..., int]:
    """Configura o comando para ler instâncias e gravar soluções na pasta do teste."""
    saida = tmp_path / "saida"

    def executar(*argumentos: str) -> int:
        monkeypatch.setattr(
            sys,
            "argv",
            ["gerar_solucoes.py", "--datasets", "b", "--saida", str(saida), *argumentos],
        )
        return int(modulo_gerador.main())

    return executar


def _copiar_instancia(
    arquivo_exemplo: Path, tmp_path: Path, nome: str = "instance_0001.txt"
) -> Path:
    """Copia o exemplo do enunciado para o dataset do teste."""
    destino = tmp_path / "datasets" / "b" / nome
    destino.write_bytes(arquivo_exemplo.read_bytes())
    return destino


@pytest.mark.parametrize(
    ("argumentos", "deterministico"),
    [
        pytest.param(("--solver", "gulosa"), True, id="gulosa"),
        pytest.param(("--solver", "refino"), True, id="refino"),
        pytest.param(("--solver", "grasp", "--tempo", "0.1"), False, id="grasp"),
    ],
)
def test_avisa_se_o_resultado_depende_do_tempo(
    executar_gerador: Callable[..., int],
    modulo_gerador: ModuleType,
    capsys: pytest.CaptureFixture[str],
    argumentos: tuple[str, ...],
    deterministico: bool,
) -> None:
    """Só a gulosa e o refino são anunciados como determinísticos."""
    executar_gerador(*argumentos)

    saida = capsys.readouterr().out
    assert (modulo_gerador.AVISO_DETERMINISTICO in saida) is deterministico
    assert (modulo_gerador.AVISO_DEPENDE_DO_TEMPO in saida) is not deterministico


def test_publica_refino_quando_melhora(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Sem arquivo anterior, grava a melhor candidata aprovada pelo checker."""
    instancia_arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / instancia_arquivo.name

    assert executar_gerador() == 0

    instancia = ler_instancia(instancia_arquivo)
    assert ler_solucao(destino) == SolverRefinoPorRemocao().resolver(instancia)
    assert avaliar(instancia, ler_solucao(destino)).viavel


def test_publica_solucao_aprovada(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Grava a solução da gulosa no formato oficial e retorna sucesso."""
    arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / arquivo.name
    destino.parent.mkdir(parents=True)
    destino.write_text("0\n0\n")

    assert executar_gerador("--solver", "gulosa") == 0

    instancia = ler_instancia(arquivo)
    solucao = ler_solucao(destino)
    assert solucao == GulosaPorCorredores().resolver(instancia)
    assert avaliar(instancia, solucao).viavel
    assert list(destino.parent.iterdir()) == [destino]


def test_publica_solucao_do_dinkelbach(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Com ``--solver dinkelbach``, o exemplo do enunciado chega ao ótimo 5."""
    arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)

    assert executar_gerador("--solver", "dinkelbach", "--tempo", "0.1", "--tempo-pli", "10") == 0

    solucao = ler_solucao(tmp_path / "saida" / "b" / arquivo.name)
    assert avaliar(ler_instancia(arquivo), solucao).objetivo == 5


def _gerar_com_apenas_melhorias(
    executar_gerador: Callable[..., int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    publicada: Solucao,
) -> Solucao:
    """Publica ``publicada``, roda a gulosa com ``--apenas-melhorias`` e lê o resultado."""
    arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / arquivo.name
    escrever_solucao(publicada, destino)

    assert executar_gerador("--solver", "gulosa", "--apenas-melhorias") == 0

    return ler_solucao(destino)


def test_apenas_melhorias_mantem_publicada_melhor(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """A gulosa (razão 10/3) não substitui a solução ótima publicada (razão 5)."""
    otima = Solucao([0, 1, 2, 4], [1, 3])
    resultado = _gerar_com_apenas_melhorias(executar_gerador, arquivo_exemplo, tmp_path, otima)
    assert resultado == otima


def test_apenas_melhorias_substitui_publicada_pior(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """A gulosa (razão 10/3) substitui uma solução publicada pior (razão 2,5)."""
    resultado = _gerar_com_apenas_melhorias(
        executar_gerador, arquivo_exemplo, tmp_path, Solucao([0, 4], [0, 1])
    )
    assert resultado == GulosaPorCorredores().resolver(ler_instancia(arquivo_exemplo))


def test_publica_solucao_do_solver_completo(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Com ``--solver completo``, o exemplo do enunciado chega ao ótimo 5."""
    arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)

    assert (
        executar_gerador(
            "--solver",
            "completo",
            "--tempo",
            "0.1",
            "--tempo-busca",
            "5",
            "--tempo-k-fixo",
            "5",
            "--tempo-pli",
            "5",
        )
        == 0
    )

    solucao = ler_solucao(tmp_path / "saida" / "b" / arquivo.name)
    assert avaliar(ler_instancia(arquivo), solucao).objetivo == 5


def test_preserva_arquivo_apos_rejeicao_do_checker(
    executar_gerador: Callable[..., int],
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
    executar_gerador: Callable[..., int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Recusa a saída em datasets e preserva os bytes da instância de entrada."""
    datasets = tmp_path / "datasets"
    arquivo = datasets / "b" / "instance_0001.txt"
    conteudo_original = arquivo_exemplo.read_bytes()
    arquivo.write_bytes(conteudo_original)

    assert executar_gerador("--saida", str(datasets)) == 1

    assert arquivo.read_bytes() == conteudo_original
    relatorio = capsys.readouterr()
    assert "b/instance_0001.txt" in relatorio.err
    assert "o destino da solução fica dentro de datasets/" in relatorio.err


def test_resolve_em_paralelo(
    executar_gerador: Callable[..., int],
    arquivo_exemplo: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Com dois processos, as duas instâncias são resolvidas e relatadas na ordem."""
    dataset = tmp_path / "datasets" / "b"
    for nome in ["instance_0001.txt", "instance_0002.txt"]:
        (dataset / nome).write_bytes(arquivo_exemplo.read_bytes())

    assert executar_gerador("--solver", "grasp", "--tempo", "0.1", "--processos", "2") == 0

    saida = tmp_path / "saida" / "b"
    for nome in ["instance_0001.txt", "instance_0002.txt"]:
        assert avaliar(ler_instancia(dataset / nome), ler_solucao(saida / nome)).objetivo == 5
    relatorio = capsys.readouterr().out
    assert relatorio.index("instance_0001.txt") < relatorio.index("instance_0002.txt")
    assert "2/2 soluções aprovadas" in relatorio


def test_mantem_arquivo_quando_candidata_e_pior(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Uma candidata viável, porém pior, não substitui a entrega anterior."""
    _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / "instance_0001.txt"
    destino.parent.mkdir(parents=True)
    otima = Solucao([0, 1, 2, 4], [1, 3])
    escrever_solucao(otima, destino)
    conteudo_anterior = destino.read_bytes()
    arquivo_log = tmp_path / "log.csv"

    assert executar_gerador("--log-csv", str(arquivo_log)) == 0

    assert destino.read_bytes() == conteudo_anterior
    with arquivo_log.open() as entrada:
        registro = next(csv.DictReader(entrada))
    assert registro["decisao"] == "manteve"


def test_substitui_arquivo_anterior_invalido(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """Arquivo anterior inválido conta como pior que qualquer candidata viável."""
    instancia_arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / instancia_arquivo.name
    destino.parent.mkdir(parents=True)
    destino.write_text("0\n0\n")

    assert executar_gerador() == 0

    instancia = ler_instancia(instancia_arquivo)
    assert avaliar(instancia, ler_solucao(destino)).viavel


def test_fallback_para_gulosa_quando_refino_rejeitado(
    executar_gerador: Callable[..., int],
    modulo_gerador: ModuleType,
    arquivo_exemplo: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Se o checker rejeitar o refino, a gulosa é publicada como fallback."""

    class SolverRejeitado:
        """Solver que devolve uma solução vazia, rejeitada pelo checker."""

        ultima_execucao = EstatisticasRefino(1, 0, False)

        def resolver(self, instancia: Instancia) -> Solucao:
            """Devolve uma solução sem pedidos nem corredores."""
            return Solucao([], [])

    instancia_arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / instancia_arquivo.name
    monkeypatch.setattr(modulo_gerador, "SolverRefinoPorRemocao", SolverRejeitado)
    arquivo_log = tmp_path / "log.csv"

    assert executar_gerador("--log-csv", str(arquivo_log)) == 0

    instancia = ler_instancia(instancia_arquivo)
    assert ler_solucao(destino) == GulosaPorCorredores().resolver(instancia)
    with arquivo_log.open() as entrada:
        registro = next(csv.DictReader(entrada))
    assert registro["decisao"] == "fallback"


def test_modo_gulosa_recusa_saida_em_solucoes(
    executar_gerador: Callable[..., int],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """O modo diagnóstico não pode sobrescrever a entrega oficial."""
    saida = tmp_path / "solucoes"

    assert executar_gerador("--solver", "gulosa", "--saida", str(saida)) == 1

    assert "não pode ser solucoes/" in capsys.readouterr().err


def test_modo_gulosa_sobrescreve_arquivo_anterior(
    executar_gerador: Callable[..., int], arquivo_exemplo: Path, tmp_path: Path
) -> None:
    """No modo diagnóstico o arquivo anterior é sempre sobrescrito."""
    instancia_arquivo = _copiar_instancia(arquivo_exemplo, tmp_path)
    destino = tmp_path / "saida" / "b" / instancia_arquivo.name
    destino.parent.mkdir(parents=True)
    escrever_solucao(Solucao([0, 1, 2, 4], [1, 3]), destino)

    assert executar_gerador("--solver", "gulosa") == 0

    instancia = ler_instancia(instancia_arquivo)
    assert ler_solucao(destino) == GulosaPorCorredores().resolver(instancia)


def test_log_csv_registra_tempo_e_avaliacoes(
    executar_gerador: Callable[..., int],
    modulo_gerador: ModuleType,
    arquivo_exemplo: Path,
    tmp_path: Path,
) -> None:
    """O CSV de log contém decisão, avaliações e tempo de cada instância."""
    _copiar_instancia(arquivo_exemplo, tmp_path)
    arquivo_log = tmp_path / "log.csv"

    assert executar_gerador("--log-csv", str(arquivo_log)) == 0

    with arquivo_log.open() as entrada:
        leitor = csv.DictReader(entrada)
        registro = next(leitor)
        assert leitor.fieldnames == modulo_gerador.LOG_COLUNAS
    assert registro["decisao"] == "gravou"
    assert int(registro["avaliacoes"]) > 0
    assert float(registro["tempo_s"]) >= 0
    assert registro["atingiu_limite"] == "False"
