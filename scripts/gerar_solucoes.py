"""Gera soluções em lote e publica as aprovadas pelo checker oficial."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from avaliar import DATASETS_PADRAO, executar_checker_oficial
from wave_picking import Instancia, Solucao, avaliar, escrever_solucao, ler_instancia
from wave_picking.solvers import GulosaPorCorredores, Solver

RAIZ = Path(__file__).resolve().parent.parent


def _validar_candidata(
    arquivo_instancia: Path, candidata: Path, instancia: Instancia, solucao: Solucao
) -> None:
    """Exige aprovação do checker oficial e detalha a rejeição quando possível."""
    try:
        resultado = executar_checker_oficial(arquivo_instancia, candidata)
    except subprocess.CalledProcessError as erro:
        detalhes = (erro.stderr or erro.stdout or "").strip().splitlines()
        motivo = detalhes[-1] if detalhes else str(erro)
        raise RuntimeError(f"erro no checker oficial: {motivo}") from erro

    if not resultado.viavel:
        motivo = avaliar(instancia, solucao).motivo or "viabilidade não confirmada"
        raise ValueError(f"checker oficial não aprovou a candidata: {motivo}")


def _gerar_solucao(solver: Solver, arquivo_instancia: Path, destino: Path) -> None:
    """Valida a candidata temporária antes de substituir o destino."""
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
        _validar_candidata(arquivo_instancia, candidata, instancia, solucao)
        candidata.replace(destino)


def _gerar_dataset(solver: Solver, dataset: str, saida: Path) -> bool:
    """Processa todas as instâncias do dataset e informa se todas passaram."""
    diretorio = RAIZ / "datasets" / dataset
    instancias = sorted(
        caminho for caminho in diretorio.glob("instance_*.txt") if caminho.is_file()
    )
    if not instancias:
        print(f"{dataset}: nenhuma instância encontrada em {diretorio}", file=sys.stderr)
        return False

    aprovadas = 0
    for arquivo in instancias:
        try:
            _gerar_solucao(solver, arquivo, saida / dataset / arquivo.name)
        except Exception as erro:
            print(f"{dataset}/{arquivo.name}: {type(erro).__name__}: {erro}", file=sys.stderr)
        else:
            aprovadas += 1
    print(f"{dataset}: {aprovadas}/{len(instancias)} soluções aprovadas pelo checker oficial")
    return aprovadas == len(instancias)


def main() -> int:
    """Gera as soluções dos datasets selecionados.

    Returns:
        Código zero se todas as instâncias passaram, ou um se houve falha no lote.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=DATASETS_PADRAO, default=DATASETS_PADRAO)
    parser.add_argument("--saida", type=Path, default=RAIZ / "solucoes")
    argumentos = parser.parse_args()
    solver: Solver = GulosaPorCorredores()
    resultados = [
        _gerar_dataset(solver, dataset, argumentos.saida) for dataset in argumentos.datasets
    ]
    return int(not all(resultados))


if __name__ == "__main__":
    sys.exit(main())
