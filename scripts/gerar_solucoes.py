"""Gera soluções em lote e publica as aprovadas pelo checker oficial."""

from __future__ import annotations

import argparse
import csv
import multiprocessing
import subprocess
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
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
from wave_picking.solvers.refino import SolverRefinoPorRemocao

RAIZ = Path(__file__).resolve().parent.parent
SOLVERS = ("grasp", "gulosa", "refino", "dinkelbach", "completo")
SOLVERS_DETERMINISTICOS = frozenset({"gulosa", "refino"})
"""Solvers que não usam sorteio nem param por tempo: a mesma entrada dá a mesma saída."""
AVISO_DETERMINISTICO = "resultado determinístico; tempo e avaliações são apenas informativos"
AVISO_DEPENDE_DO_TEMPO = (
    "o resultado depende do tempo de máquina (parada por tempo sem melhoria); "
    "rodar de novo pode dar outra solução"
)
LOG_COLUNAS = [
    "dataset",
    "instancia",
    "objetivo",
    "objetivo_gulosa",
    "objetivo_refino",
    "avaliacoes",
    "tempo_s",
    "atingiu_limite",
    "decisao",
    "motivo",
]


@dataclass(frozen=True)
class RegistroGeracao:
    """Dados de uma instância processada.

    Attributes:
        dataset: Nome do dataset.
        instancia: Nome do arquivo da instância.
        objetivo: Objetivo da solução publicada, quando há uma.
        objetivo_gulosa: Objetivo da solução da gulosa, ausente nos outros modos.
        objetivo_refino: Objetivo da solução do refino, ausente nos outros modos.
        avaliacoes: Candidatas avaliadas pelo refino.
        tempo_s: Tempo gasto no processamento, apenas informativo.
        atingiu_limite: Se o refino atingiu ``MAX_AVALIACOES``.
        decisao: ``gravou``, ``manteve``, ``fallback`` ou ``erro``.
        motivo: Descrição do erro, se houver.
    """

    dataset: str
    instancia: str
    objetivo: float | None = None
    objetivo_gulosa: float | None = None
    objetivo_refino: float | None = None
    avaliacoes: int = 0
    tempo_s: float = 0.0
    atingiu_limite: bool = False
    decisao: str = "erro"
    motivo: str = ""

    def como_registro_csv(self) -> dict[str, object]:
        """Converte o registro para as colunas do CSV de log."""
        return {
            "dataset": self.dataset,
            "instancia": self.instancia,
            "objetivo": _formatar_numero(self.objetivo),
            "objetivo_gulosa": _formatar_numero(self.objetivo_gulosa),
            "objetivo_refino": _formatar_numero(self.objetivo_refino),
            "avaliacoes": self.avaliacoes,
            "tempo_s": f"{self.tempo_s:.4f}",
            "atingiu_limite": self.atingiu_limite,
            "decisao": self.decisao,
            "motivo": self.motivo,
        }


@dataclass(frozen=True)
class _ContextoGeracao:
    """Configuração compartilhada pela geração de todos os datasets.

    Attributes:
        saida: Diretório onde as soluções são publicadas.
        modo: Nome do solver escolhido.
        processos: Quantidade de instâncias resolvidas ao mesmo tempo.
        apenas_melhorias: Se só substitui soluções publicadas por outras melhores.
        registros: Log acumulado de todas as instâncias processadas.
    """

    saida: Path
    modo: str
    processos: int
    apenas_melhorias: bool
    registros: list[RegistroGeracao]


def _formatar_numero(valor: float | None) -> str:
    """Formata um número opcional para o log."""
    return "-" if valor is None else f"{valor:.6f}"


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


def _validar_destino(destino: Path) -> None:
    """Impede que soluções sejam gravadas dentro de ``datasets/``."""
    raiz_datasets = (RAIZ / "datasets").resolve()
    if destino.resolve().is_relative_to(raiz_datasets) or destino.parent.resolve().is_relative_to(
        raiz_datasets
    ):
        raise ValueError("o destino da solução fica dentro de datasets/")


def _validar_e_calcular(
    instancia: Instancia, arquivo_instancia: Path, solucao: Solucao, destino: Path
) -> float | None:
    """Aprova a candidata no checker ou devolve ``None`` quando rejeitada."""
    _validar_destino(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".candidata-", dir=destino.parent) as temporario:
        candidata = Path(temporario) / destino.name
        escrever_solucao(solucao, candidata)
        try:
            _validar_candidata(arquivo_instancia, candidata, instancia, solucao)
        except (RuntimeError, ValueError):
            return None
    return avaliar(instancia, solucao).objetivo


def _publicar(solucao: Solucao, destino: Path) -> None:
    """Grava a solução aprovada de forma atômica."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    # O temporário fica no mesmo volume para que a substituição seja atômica.
    with TemporaryDirectory(prefix=".candidata-", dir=destino.parent) as temporario:
        candidata = Path(temporario) / destino.name
        escrever_solucao(solucao, candidata)
        candidata.replace(destino)


def _objetivo_anterior(instancia: Instancia, destino: Path) -> float | None:
    """Lê o objetivo anterior, ou ``None`` se o arquivo estiver ausente ou inválido."""
    if not destino.exists():
        return None
    try:
        solucao = ler_solucao(destino)
        avaliacao = avaliar(instancia, solucao)
    except (OSError, ValueError, IndexError):
        return None
    return avaliacao.objetivo if avaliacao.viavel else None


def _publicar_se_aprovada(
    instancia: Instancia,
    arquivo_instancia: Path,
    solucao: Solucao,
    destino: Path,
    anterior: float | None,
) -> tuple[float, bool]:
    """Valida a candidata e publica quando ela melhora a solução anterior."""
    objetivo = _validar_e_calcular(instancia, arquivo_instancia, solucao, destino)
    if objetivo is None:
        raise ValueError("checker oficial não aprovou a candidata")
    if anterior is not None and objetivo <= anterior + TOLERANCIA_OBJETIVO:
        return objetivo, False
    _publicar(solucao, destino)
    return objetivo, True


def _processar_generico(
    solver: Solver,
    arquivo_instancia: Path,
    destino: Path,
    contexto: _ContextoGeracao,
    inicio: float,
) -> RegistroGeracao:
    """Processa uma instância com qualquer solver exceto o refino."""
    instancia = ler_instancia(arquivo_instancia)
    solucao = solver.resolver(instancia)
    anterior = _objetivo_anterior(instancia, destino) if contexto.apenas_melhorias else None
    objetivo, publicada = _publicar_se_aprovada(
        instancia, arquivo_instancia, solucao, destino, anterior
    )
    return RegistroGeracao(
        dataset=arquivo_instancia.parent.name,
        instancia=arquivo_instancia.name,
        objetivo=objetivo,
        objetivo_gulosa=objetivo if contexto.modo == "gulosa" else None,
        tempo_s=time.perf_counter() - inicio,
        decisao="gravou" if publicada else "manteve",
    )


def _processar_refino(
    arquivo_instancia: Path, destino: Path, contexto: _ContextoGeracao, inicio: float
) -> RegistroGeracao:
    """Processa uma instância com o refino e o porteiro de entrega."""
    instancia = ler_instancia(arquivo_instancia)
    gulosa = GulosaPorCorredores().resolver(instancia)
    objetivo_gulosa = avaliar(instancia, gulosa).objetivo
    solver = SolverRefinoPorRemocao()
    refino = solver.resolver(instancia)
    objetivo_refino = avaliar(instancia, refino).objetivo
    estatisticas = solver.ultima_execucao
    anterior = _objetivo_anterior(instancia, destino)

    aprovadas: list[tuple[str, Solucao, float]] = []
    for origem, solucao in (("refino", refino), ("gulosa", gulosa)):
        objetivo = _validar_e_calcular(instancia, arquivo_instancia, solucao, destino)
        if objetivo is not None:
            aprovadas.append((origem, solucao, objetivo))
    if not aprovadas:
        raise RuntimeError("checker oficial não aprovou nenhuma candidata")

    origem, solucao, objetivo = max(aprovadas, key=lambda item: item[2])
    if anterior is not None and objetivo <= anterior + TOLERANCIA_OBJETIVO:
        decisao = "manteve"
    else:
        _publicar(solucao, destino)
        decisao = "gravou" if origem == "refino" else "fallback"

    return RegistroGeracao(
        dataset=arquivo_instancia.parent.name,
        instancia=arquivo_instancia.name,
        objetivo=objetivo,
        objetivo_gulosa=objetivo_gulosa,
        objetivo_refino=objetivo_refino,
        avaliacoes=estatisticas.avaliacoes,
        tempo_s=time.perf_counter() - inicio,
        atingiu_limite=estatisticas.atingiu_limite,
        decisao=decisao,
    )


def _processar_instancia(
    solver: Solver, arquivo_instancia: Path, destino: Path, contexto: _ContextoGeracao
) -> RegistroGeracao:
    """Gera, valida e publica a solução de uma instância."""
    inicio = time.perf_counter()
    if contexto.modo == "refino":
        return _processar_refino(arquivo_instancia, destino, contexto, inicio)
    return _processar_generico(solver, arquivo_instancia, destino, contexto, inicio)


def _formatar_registro(registro: RegistroGeracao) -> str:
    """Formata o resultado de uma instância para o relatório textual."""
    nome = f"{registro.dataset}/{registro.instancia}"
    if registro.decisao == "erro":
        return f"{nome}: {registro.motivo}"
    return (
        f"{nome}: objetivo {_formatar_numero(registro.objetivo)} "
        f"em {registro.tempo_s:.1f} s "
        f"gulosa={_formatar_numero(registro.objetivo_gulosa)} "
        f"refino={_formatar_numero(registro.objetivo_refino)} "
        f"avaliacoes={registro.avaliacoes} decisao={registro.decisao}"
    )


def _tentar_gerar(
    solver: Solver, arquivo_instancia: Path, destino: Path, contexto: _ContextoGeracao
) -> tuple[bool, RegistroGeracao]:
    """Gera uma solução e descreve o resultado sem interromper o lote em caso de erro."""
    dataset = arquivo_instancia.parent.name
    try:
        registro = _processar_instancia(solver, arquivo_instancia, destino, contexto)
    except Exception as erro:
        motivo = f"{type(erro).__name__}: {erro}"
        return False, RegistroGeracao(dataset, arquivo_instancia.name, motivo=motivo)
    return True, registro


def _gerar_dataset(solver: Solver, dataset: str, contexto: _ContextoGeracao) -> bool:
    """Processa todas as instâncias do dataset e informa se todas passaram."""
    diretorio = RAIZ / "datasets" / dataset
    instancias = sorted(
        caminho for caminho in diretorio.glob("instance_*.txt") if caminho.is_file()
    )
    if not instancias:
        print(f"{dataset}: nenhuma instância encontrada em {diretorio}", file=sys.stderr)
        return False

    destinos = [contexto.saida / dataset / arquivo.name for arquivo in instancias]
    aprovadas = 0
    resultados = _executar(solver, instancias, destinos, contexto)
    for aprovada, registro in resultados:
        print(
            _formatar_registro(registro),
            file=sys.stdout if aprovada else sys.stderr,
            flush=True,
        )
        contexto.registros.append(registro)
        aprovadas += aprovada
    print(f"{dataset}: {aprovadas}/{len(instancias)} soluções aprovadas pelo checker oficial")
    return aprovadas == len(instancias)


def _executar(
    solver: Solver,
    instancias: list[Path],
    destinos: list[Path],
    contexto: _ContextoGeracao,
) -> Iterator[tuple[bool, RegistroGeracao]]:
    """Resolve as instâncias, em paralelo quando há mais de um processo.

    Cada instância roda em um único processo; o paralelismo apenas resolve várias
    instâncias ao mesmo tempo. Os resultados são produzidos na ordem das instâncias.
    """
    if contexto.processos == 1:
        for arquivo, destino in zip(instancias, destinos, strict=True):
            yield _tentar_gerar(solver, arquivo, destino, contexto)
        return
    # "spawn" cria processos limpos: com "fork", as threads do HiGHS no pai podem travar os filhos.
    gerenciador = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=contexto.processos, mp_context=gerenciador) as executor:
        yield from executor.map(
            _tentar_gerar, repeat(solver), instancias, destinos, repeat(contexto)
        )


def salvar_log(registros: list[RegistroGeracao], arquivo: Path) -> None:
    """Grava o log estruturado em CSV, criando o diretório se necessário."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", newline="") as saida:
        escritor = csv.DictWriter(saida, fieldnames=LOG_COLUNAS)
        escritor.writeheader()
        escritor.writerows(registro.como_registro_csv() for registro in registros)


def _esta_dentro(caminho: Path, raiz: Path) -> bool:
    """Indica se o caminho é a raiz ou está dentro dela."""
    alvo = raiz.resolve()
    resolvido = caminho.resolve()
    return resolvido == alvo or resolvido.is_relative_to(alvo)


def _criar_solver(argumentos: argparse.Namespace) -> Solver:
    """Instancia o solver escolhido na linha de comando."""
    if argumentos.solver == "gulosa":
        return GulosaPorCorredores()
    if argumentos.solver == "refino":
        return SolverRefinoPorRemocao()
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


def _criar_parser() -> argparse.ArgumentParser:
    """Define os argumentos de linha de comando do gerador."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=DATASETS_PADRAO, default=DATASETS_PADRAO)
    parser.add_argument("--saida", type=Path, default=RAIZ / "solucoes")
    parser.add_argument("--solver", choices=SOLVERS, default="refino")
    parser.add_argument("--log-csv", type=Path)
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
        help="segundos do Dinkelbach por instância, depois do GRASP inicial",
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
    return parser


def main() -> int:
    """Gera as soluções dos datasets selecionados.

    Returns:
        Código zero se todas as instâncias passaram, ou um se houve falha no lote.
    """
    parser = _criar_parser()
    argumentos = parser.parse_args()
    if argumentos.processos < 1:
        parser.error("--processos deve ser pelo menos 1")
    if argumentos.solver == "gulosa" and _esta_dentro(argumentos.saida, RAIZ / "solucoes"):
        print(
            "no modo gulosa, --saida não pode ser solucoes/ nem estar dentro dela",
            file=sys.stderr,
        )
        return 1

    deterministico = argumentos.solver in SOLVERS_DETERMINISTICOS
    print(AVISO_DETERMINISTICO if deterministico else AVISO_DEPENDE_DO_TEMPO)
    solver = _criar_solver(argumentos)
    contexto = _ContextoGeracao(
        saida=argumentos.saida,
        modo=argumentos.solver,
        processos=argumentos.processos,
        apenas_melhorias=argumentos.apenas_melhorias,
        registros=[],
    )
    resultados = [_gerar_dataset(solver, dataset, contexto) for dataset in argumentos.datasets]
    if argumentos.log_csv is not None:
        salvar_log(contexto.registros, argumentos.log_csv)
    return int(not all(resultados))


if __name__ == "__main__":
    sys.exit(main())
