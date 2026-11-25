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

from avaliar import DATASETS_PADRAO, executar_checker_oficial
from wave_picking import Instancia, Solucao, avaliar, escrever_solucao, ler_instancia
from wave_picking.solvers import Dinkelbach, Grasp, GulosaPorCorredores, Solver
from wave_picking.solvers.dinkelbach import TEMPO_LIMITE_PADRAO as TEMPO_PLI_PADRAO
from wave_picking.solvers.dinkelbach import TEMPO_POR_ITERACAO_PADRAO
from wave_picking.solvers.grasp import PACIENCIA_PADRAO, TEMPO_LIMITE_PADRAO

RAIZ = Path(__file__).resolve().parent.parent
SOLVERS = ["grasp", "gulosa", "dinkelbach"]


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


def _gerar_solucao(solver: Solver, arquivo_instancia: Path, destino: Path) -> float:
    """Valida a candidata temporária antes de substituir o destino e devolve o objetivo."""
    raiz_datasets = (RAIZ / "datasets").resolve()
    if destino.resolve().is_relative_to(raiz_datasets) or destino.parent.resolve().is_relative_to(
        raiz_datasets
    ):
        raise ValueError("o destino da solução fica dentro de datasets/")

    instancia = ler_instancia(arquivo_instancia)
    solucao = solver.resolver(instancia)
    destino.parent.mkdir(parents=True, exist_ok=True)
    # O temporário fica no mesmo volume para que a substituição seja atômica.
    with TemporaryDirectory(prefix=".candidata-", dir=destino.parent) as temporario:
        candidata = Path(temporario) / destino.name
        escrever_solucao(solucao, candidata)
        objetivo = _validar_candidata(arquivo_instancia, candidata, instancia, solucao)
        candidata.replace(destino)
    return objetivo


def _tentar_gerar(solver: Solver, arquivo_instancia: Path, destino: Path) -> tuple[bool, str]:
    """Gera uma solução e descreve o resultado sem interromper o lote em caso de erro.

    Returns:
        Se a solução foi aprovada e a linha de relatório da instância.
    """
    nome = f"{arquivo_instancia.parent.name}/{arquivo_instancia.name}"
    inicio = time.perf_counter()
    try:
        objetivo = _gerar_solucao(solver, arquivo_instancia, destino)
    except Exception as erro:
        return False, f"{nome}: {type(erro).__name__}: {erro}"
    return True, f"{nome}: objetivo {objetivo:.4f} em {time.perf_counter() - inicio:.1f} s"


def _gerar_dataset(solver: Solver, dataset: str, saida: Path, processos: int) -> bool:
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
    for aprovada, relatorio in _executar(solver, instancias, destinos, processos):
        print(relatorio, file=sys.stdout if aprovada else sys.stderr, flush=True)
        aprovadas += aprovada
    print(f"{dataset}: {aprovadas}/{len(instancias)} soluções aprovadas pelo checker oficial")
    return aprovadas == len(instancias)


def _executar(
    solver: Solver, instancias: list[Path], destinos: list[Path], processos: int
) -> Iterator[tuple[bool, str]]:
    """Resolve as instâncias, em paralelo quando há mais de um processo.

    Cada instância roda em um único processo, com o tempo limite do solver; o
    paralelismo apenas resolve várias instâncias ao mesmo tempo. Os resultados são
    produzidos na ordem das instâncias, assim que ficam prontos.
    """
    if processos == 1:
        for arquivo, destino in zip(instancias, destinos, strict=True):
            yield _tentar_gerar(solver, arquivo, destino)
        return
    # "spawn" cria processos limpos: com "fork", as threads do HiGHS no processo pai
    # podem deixar os filhos travados.
    contexto = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=processos, mp_context=contexto) as executor:
        yield from executor.map(_tentar_gerar, repeat(solver), instancias, destinos)


def _criar_solver(argumentos: argparse.Namespace) -> Solver:
    """Instancia o solver escolhido na linha de comando."""
    if argumentos.solver == "gulosa":
        return GulosaPorCorredores()
    grasp = Grasp(
        tempo_limite=argumentos.tempo, paciencia=argumentos.paciencia, semente=argumentos.semente
    )
    if argumentos.solver == "dinkelbach":
        return Dinkelbach(grasp, argumentos.tempo_pli, argumentos.tempo_iteracao)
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
    argumentos = parser.parse_args()
    if argumentos.processos < 1:
        parser.error("--processos deve ser pelo menos 1")
    solver = _criar_solver(argumentos)
    resultados = [
        _gerar_dataset(solver, dataset, argumentos.saida, argumentos.processos)
        for dataset in argumentos.datasets
    ]
    return int(not all(resultados))


if __name__ == "__main__":
    sys.exit(main())
