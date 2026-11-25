"""Gera soluções em lote e publica as aprovadas pelo checker oficial."""

from __future__ import annotations

import argparse
import multiprocessing
import subprocess
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path
from tempfile import TemporaryDirectory

from avaliar import DATASETS_PADRAO, TOLERANCIA_OBJETIVO, executar_checker_oficial
from wave_picking import (
    Instancia,
    Solucao,
    avaliar,
    escrever_solucao,
    ler_instancia,
    ler_solucao,
)
from wave_picking.solvers import (
    BuscaLocalExata,
    Dinkelbach,
    Grasp,
    GulosaPorCorredores,
    PliComKFixo,
    Solver,
)
from wave_picking.solvers.busca_exata import TEMPO_LIMITE_PADRAO as TEMPO_BUSCA_PADRAO
from wave_picking.solvers.dinkelbach import TEMPO_LIMITE_PADRAO as TEMPO_PLI_PADRAO
from wave_picking.solvers.dinkelbach import TEMPO_POR_ITERACAO_PADRAO
from wave_picking.solvers.grasp import PACIENCIA_PADRAO, TEMPO_LIMITE_PADRAO
from wave_picking.solvers.k_fixo import TEMPO_LIMITE_PADRAO as TEMPO_K_FIXO_PADRAO

RAIZ = Path(__file__).resolve().parent.parent
SOLVERS = ["grasp", "gulosa", "dinkelbach", "completo"]


def _validar_candidata(
    arquivo_instancia: Path, candidata: Path, instancia: Instancia, solucao: Solucao
) -> float:
    """Exige aprovação do checker oficial e devolve o objetivo calculado por ele."""
    try:
        resultado = executar_checker_oficial(arquivo_instancia, candidata)
    except subprocess.CalledProcessError as erro:
        detalhes = (erro.stderr or erro.stdout or "").strip().splitlines()
        motivo = detalhes[-1] if detalhes else str(erro)
        raise RuntimeError(f"erro no checker oficial: {motivo}") from erro

    if not resultado.viavel:
        motivo = avaliar(instancia, solucao).motivo or "viabilidade não confirmada"
        raise ValueError(f"checker oficial não aprovou a candidata: {motivo}")
    return resultado.objetivo if resultado.objetivo is not None else float("nan")


def _objetivo_atual(instancia: Instancia, destino: Path) -> float | None:
    """Objetivo da solução já publicada, ou ``None`` se ela não existe ou é inviável."""
    try:
        avaliacao = avaliar(instancia, ler_solucao(destino))
    except (OSError, ValueError, IndexError):
        return None
    return avaliacao.objetivo if avaliacao.viavel else None


def _gerar_solucao(
    solver: Solver, arquivo_instancia: Path, destino: Path, apenas_melhorias: bool
) -> tuple[float, float | None]:
    """Valida a candidata temporária antes de substituir o destino.

    Args:
        solver: Solver usado na instância.
        arquivo_instancia: Arquivo da instância.
        destino: Arquivo da solução publicada.
        apenas_melhorias: Se a solução publicada só é trocada por uma de objetivo maior.

    Returns:
        O objetivo da candidata e, se ela não substituiu o destino, o objetivo mantido.
    """
    raiz_datasets = (RAIZ / "datasets").resolve()
    if destino.resolve().is_relative_to(raiz_datasets) or destino.parent.resolve().is_relative_to(
        raiz_datasets
    ):
        raise ValueError("o destino da solução fica dentro de datasets/")

    instancia = ler_instancia(arquivo_instancia)
    solucao = solver.resolver(instancia)
    atual = _objetivo_atual(instancia, destino) if apenas_melhorias else None
    destino.parent.mkdir(parents=True, exist_ok=True)
    # O temporário fica no mesmo volume para que a substituição seja atômica.
    with TemporaryDirectory(prefix=".candidata-", dir=destino.parent) as temporario:
        candidata = Path(temporario) / destino.name
        escrever_solucao(solucao, candidata)
        objetivo = _validar_candidata(arquivo_instancia, candidata, instancia, solucao)
        if atual is not None and objetivo <= atual + TOLERANCIA_OBJETIVO:
            return objetivo, atual
        candidata.replace(destino)
    return objetivo, None


def _tentar_gerar(
    solver: Solver, arquivo_instancia: Path, destino: Path, apenas_melhorias: bool
) -> tuple[bool, str]:
    """Gera uma solução e descreve o resultado sem interromper o lote em caso de erro.

    Returns:
        Se a solução foi aprovada e a linha de relatório da instância.
    """
    nome = f"{arquivo_instancia.parent.name}/{arquivo_instancia.name}"
    inicio = time.perf_counter()
    try:
        objetivo, mantido = _gerar_solucao(solver, arquivo_instancia, destino, apenas_melhorias)
    except Exception as erro:
        return False, f"{nome}: {type(erro).__name__}: {erro}"
    relatorio = f"{nome}: objetivo {objetivo:.4f} em {time.perf_counter() - inicio:.1f} s"
    if mantido is not None:
        relatorio += f" (mantida a solução publicada, objetivo {mantido:.4f})"
    return True, relatorio


def _gerar_dataset(
    solver: Solver, dataset: str, saida: Path, processos: int, apenas_melhorias: bool
) -> bool:
    """Processa todas as instâncias do dataset e informa se todas passaram."""
    diretorio = RAIZ / "datasets" / dataset
    instancias = sorted(
        caminho for caminho in diretorio.glob("instance_*.txt") if caminho.is_file()
    )
    if not instancias:
        print(f"{dataset}: nenhuma instância encontrada em {diretorio}", file=sys.stderr)
        return False

    destinos = [saida / dataset / arquivo.name for arquivo in instancias]
    aprovadas = 0
    for aprovada, relatorio in _executar(solver, instancias, destinos, processos, apenas_melhorias):
        print(relatorio, file=sys.stdout if aprovada else sys.stderr, flush=True)
        aprovadas += aprovada
    print(f"{dataset}: {aprovadas}/{len(instancias)} soluções aprovadas pelo checker oficial")
    return aprovadas == len(instancias)


def _executar(
    solver: Solver,
    instancias: list[Path],
    destinos: list[Path],
    processos: int,
    apenas_melhorias: bool,
) -> Iterator[tuple[bool, str]]:
    """Resolve as instâncias, em paralelo quando há mais de um processo.

    Cada instância roda em um único processo, com o tempo limite do solver; o
    paralelismo apenas resolve várias instâncias ao mesmo tempo. Os resultados são
    produzidos na ordem das instâncias, assim que ficam prontos.
    """
    if processos == 1:
        for arquivo, destino in zip(instancias, destinos, strict=True):
            yield _tentar_gerar(solver, arquivo, destino, apenas_melhorias)
        return
    # "spawn" cria processos limpos: com "fork", as threads do HiGHS no processo pai
    # podem deixar os filhos travados.
    contexto = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=processos, mp_context=contexto) as executor:
        yield from executor.map(
            _tentar_gerar, repeat(solver), instancias, destinos, repeat(apenas_melhorias)
        )


def _criar_solver(argumentos: argparse.Namespace) -> Solver:
    """Instancia o solver escolhido na linha de comando."""
    if argumentos.solver == "gulosa":
        return GulosaPorCorredores()
    grasp = Grasp(
        tempo_limite=argumentos.tempo, paciencia=argumentos.paciencia, semente=argumentos.semente
    )
    if argumentos.solver == "dinkelbach":
        return Dinkelbach(grasp, argumentos.tempo_pli, argumentos.tempo_iteracao)
    if argumentos.solver == "completo":
        busca = BuscaLocalExata(grasp, argumentos.tempo_busca)
        k_fixo = PliComKFixo(busca, argumentos.tempo_k_fixo)
        return Dinkelbach(k_fixo, argumentos.tempo_pli, argumentos.tempo_iteracao)
    return grasp


def main() -> int:
    """Gera as soluções dos datasets selecionados.

    Returns:
        Código zero se todas as instâncias passaram, ou um se houve falha no lote.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=DATASETS_PADRAO, default=DATASETS_PADRAO)
    parser.add_argument("--saida", type=Path, default=RAIZ / "solucoes")
    parser.add_argument("--solver", choices=SOLVERS, default="grasp")
    parser.add_argument(
        "--tempo",
        type=float,
        default=TEMPO_LIMITE_PADRAO,
        help="teto de segundos por instância para o GRASP (o desafio permitia 600)",
    )
    parser.add_argument(
        "--paciencia",
        type=float,
        default=PACIENCIA_PADRAO,
        help="o GRASP encerra cada fase após esses segundos sem melhoria",
    )
    parser.add_argument("--semente", type=int, default=0, help="semente do GRASP")
    parser.add_argument(
        "--tempo-busca",
        type=float,
        default=TEMPO_BUSCA_PADRAO,
        help="segundos da busca local exata no solver completo, depois do GRASP",
    )
    parser.add_argument(
        "--tempo-k-fixo",
        type=float,
        default=TEMPO_K_FIXO_PADRAO,
        help="segundos do PLI com número fixo de corredores no solver completo",
    )
    parser.add_argument(
        "--tempo-pli",
        type=float,
        default=TEMPO_PLI_PADRAO,
        help="segundos do Dinkelbach por instância, depois do GRASP que dá a solução inicial",
    )
    parser.add_argument(
        "--tempo-iteracao",
        type=float,
        default=TEMPO_POR_ITERACAO_PADRAO,
        help="segundos máximos de cada PLI do Dinkelbach",
    )
    parser.add_argument(
        "--processos", type=int, default=1, help="instâncias resolvidas ao mesmo tempo"
    )
    parser.add_argument(
        "--apenas-melhorias",
        action="store_true",
        help="só substitui uma solução já publicada por outra de objetivo maior",
    )
    argumentos = parser.parse_args()
    if argumentos.processos < 1:
        parser.error("--processos deve ser pelo menos 1")
    solver = _criar_solver(argumentos)
    resultados = [
        _gerar_dataset(
            solver, dataset, argumentos.saida, argumentos.processos, argumentos.apenas_melhorias
        )
        for dataset in argumentos.datasets
    ]
    return int(not all(resultados))


if __name__ == "__main__":
    sys.exit(main())
