"""Avalia as soluções em `solucoes/` e compara com os valores de referência.

Para cada instância listada em `referencias/best_objectives.csv`:
  * verifica a viabilidade da solução (restrições de LB/UB e de estoque);
  * calcula o valor objetivo (unidades / corredores);
  * calcula o gap e a razão em relação ao melhor valor conhecido.

Uso:
    uv run scripts/avaliar.py                    # todos os datasets
    uv run scripts/avaliar.py --datasets b x     # só os datasets avaliados na fase final
    uv run scripts/avaliar.py --checker-oficial  # confere também com oficial/checker.py
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# Permite executar o script também fora do ambiente do uv (ex.: `python scripts/avaliar.py`).
sys.path.insert(0, str(RAIZ / "src"))

from wave_picking import (  # noqa: E402
    Avaliacao,
    avaliar,
    ler_instancia,
    ler_solucao,
    resumir_metricas,
)

DATASETS_PADRAO = ["a", "b", "x"]
ARQUIVO_REFERENCIAS = RAIZ / "referencias" / "best_objectives.csv"
CHECKER_OFICIAL = RAIZ / "oficial" / "checker.py"
SAIDA_PADRAO = RAIZ / "resultados" / "comparacao.csv"
TOLERANCIA_OBJETIVO = 1e-6
"""Diferença máxima aceita entre o nosso objetivo e o do checker oficial."""
COLUNAS_CSV = [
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


@dataclass(frozen=True)
class Referencia:
    """Melhor valor objetivo conhecido para uma instância.

    Attributes:
        dataset: Nome do dataset (``a``, ``b`` ou ``x``).
        instancia: Nome do arquivo da instância (ex.: ``instance_0001.txt``).
        melhor: Melhor valor objetivo conhecido.
    """

    dataset: str
    instancia: str
    melhor: float


@dataclass(frozen=True)
class ResultadoChecker:
    """Saída interpretada do checker oficial.

    Attributes:
        viavel: Se o checker considerou a solução viável.
        objetivo: Valor objetivo informado, ou ``None`` se não foi impresso.
    """

    viavel: bool
    objetivo: float | None


@dataclass
class LinhaComparacao:
    """Uma linha da tabela de comparação com as referências.

    Os campos correspondem às colunas do CSV (``COLUNAS_CSV``), exceto ``gap_percentual``,
    gravado como ``gap_%``.

    Attributes:
        dataset: Nome do dataset.
        instancia: Nome do arquivo da instância.
        melhor: Melhor valor objetivo conhecido.
        objetivo: Objetivo da nossa solução, ou ``None`` se não foi possível avaliá-la.
        viavel: Se a nossa solução é viável.
        razao: ``objetivo / melhor`` (0 se inviável ou ausente).
        perda_absoluta: ``melhor - objetivo``, ou ``melhor`` se inviável/ausente.
        gap_percentual: ``100 * (melhor - objetivo) / melhor``, se viável.
        obs: Observações (solução ausente, violação, divergência com o checker).
    """

    dataset: str
    instancia: str
    melhor: float
    objetivo: float | None = None
    viavel: bool = False
    razao: float = 0.0
    perda_absoluta: float = 0.0
    gap_percentual: float | None = None
    obs: str = ""

    def registrar_avaliacao(self, avaliacao: Avaliacao) -> None:
        """Preenche objetivo, viabilidade, razão e gap a partir da nossa avaliação."""
        self.objetivo = avaliacao.objetivo
        self.viavel = avaliacao.viavel
        self.obs = avaliacao.motivo
        if avaliacao.viavel:
            self.razao = avaliacao.objetivo / self.melhor
            self.perda_absoluta = self.melhor - avaliacao.objetivo
            self.gap_percentual = 100 * (self.melhor - avaliacao.objetivo) / self.melhor
        else:
            self.perda_absoluta = self.melhor

    def registrar_checker(self, resultado: ResultadoChecker) -> None:
        """Anota nas observações se o checker oficial discorda da nossa avaliação."""
        if self._diverge(resultado):
            self.obs += f" | DIVERGE do checker oficial ({resultado.viavel}, {resultado.objetivo})"

    def como_registro_csv(self) -> dict[str, object]:
        """Converte a linha em um dicionário com as colunas de ``COLUNAS_CSV``."""
        return {
            "dataset": self.dataset,
            "instancia": self.instancia,
            "melhor": self.melhor,
            "objetivo": self.objetivo,
            "viavel": self.viavel,
            "razao": self.razao,
            "perda_absoluta": self.perda_absoluta,
            "gap_%": self.gap_percentual,
            "obs": self.obs,
        }

    def _diverge(self, resultado: ResultadoChecker) -> bool:
        """Indica se viabilidade ou objetivo diferem dos do checker oficial."""
        if resultado.viavel != self.viavel:
            return True
        if not resultado.viavel:
            return False
        if resultado.objetivo is None or self.objetivo is None:
            return True
        return abs(resultado.objetivo - self.objetivo) > TOLERANCIA_OBJETIVO


def carregar_referencias(arquivo: Path, datasets: list[str]) -> list[Referencia]:
    """Lê os melhores valores conhecidos dos datasets pedidos.

    Args:
        arquivo: CSV com as colunas ``dataset``, ``instance`` e ``best_objective``.
        datasets: Datasets a manter.

    Returns:
        As referências, na ordem do arquivo.
    """
    with arquivo.open() as entrada:
        return [
            Referencia(linha["dataset"], linha["instance"], float(linha["best_objective"]))
            for linha in csv.DictReader(entrada)
            if linha["dataset"] in datasets
        ]


def executar_checker_oficial(instancia: Path, solucao: Path) -> ResultadoChecker:
    """Executa ``oficial/checker.py`` e interpreta a sua saída.

    Args:
        instancia: Arquivo da instância.
        solucao: Arquivo da solução.

    Returns:
        Viabilidade e objetivo informados pelo checker.

    Raises:
        subprocess.CalledProcessError: Se o checker terminar com erro.
    """
    saida = subprocess.run(
        [sys.executable, str(CHECKER_OFICIAL), str(instancia), str(solucao)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    viavel = "Is solution feasible: True" in saida
    encontrado = re.search(r"Objective function value:\s*([-\d.eE+]+)", saida)
    objetivo = float(encontrado.group(1)) if encontrado else None
    return ResultadoChecker(viavel, objetivo)


def comparar(
    referencia: Referencia, dir_solucoes: Path, usar_checker_oficial: bool
) -> LinhaComparacao:
    """Avalia a solução de uma instância e a compara com o melhor valor conhecido.

    Args:
        referencia: Instância e melhor valor conhecido.
        dir_solucoes: Diretório com as soluções, organizado como ``<dataset>/<instância>``.
        usar_checker_oficial: Se deve conferir o resultado com o checker oficial.

    Returns:
        A linha da tabela de comparação.
    """
    linha = LinhaComparacao(referencia.dataset, referencia.instancia, referencia.melhor)
    arquivo_instancia = RAIZ / "datasets" / referencia.dataset / referencia.instancia
    arquivo_solucao = dir_solucoes / referencia.dataset / referencia.instancia

    if not arquivo_solucao.exists():
        linha.obs = "sem solução"
        linha.perda_absoluta = referencia.melhor
        return linha
    try:
        avaliacao = avaliar(ler_instancia(arquivo_instancia), ler_solucao(arquivo_solucao))
    except (ValueError, IndexError) as erro:
        linha.obs = f"formato inválido: {erro}"
        linha.perda_absoluta = referencia.melhor
        return linha

    linha.registrar_avaliacao(avaliacao)
    if usar_checker_oficial:
        linha.registrar_checker(executar_checker_oficial(arquivo_instancia, arquivo_solucao))
    return linha


def pares_metricas(linhas: list[LinhaComparacao]) -> list[tuple[float, float]]:
    """Converte linhas em pares objetivo/melhor, com zero para inviáveis ou ausentes."""
    return [
        (linha.objetivo if linha.viavel and linha.objetivo is not None else 0.0, linha.melhor)
        for linha in linhas
    ]


def imprimir_relatorio(linhas: list[LinhaComparacao], datasets: list[str]) -> None:
    """Imprime a comparação por dataset e as duas métricas globais."""
    print(f"{'inst':<20}{'objetivo':>12}{'melhor':>12}{'gap %':>9}  obs")
    for dataset in datasets:
        bloco = [linha for linha in linhas if linha.dataset == dataset]
        if bloco:
            _imprimir_dataset(dataset, bloco)
    resumo = resumir_metricas(pares_metricas(linhas))
    print(f"== razão média global: {resumo.media_razoes:.4f}")
    print(f"== razão das somas global: {resumo.razao_somas:.4f}")


def _imprimir_dataset(dataset: str, bloco: list[LinhaComparacao]) -> None:
    """Imprime as linhas de um dataset seguidas das suas duas métricas."""
    for linha in bloco:
        print(_formatar_linha(linha))
    viaveis = sum(linha.viavel for linha in bloco)
    resumo = resumir_metricas(pares_metricas(bloco))
    print(
        f"-- dataset {dataset}: {viaveis}/{len(bloco)} viáveis, "
        f"razão média obj/melhor = {resumo.media_razoes:.4f}, "
        f"razão das somas = {resumo.razao_somas:.4f}\n"
    )


def _formatar_linha(linha: LinhaComparacao) -> str:
    """Formata uma linha da tabela para impressão no terminal."""
    if linha.viavel:
        objetivo = f"{linha.objetivo:.2f}"
    elif linha.objetivo is not None:
        objetivo = "INVIÁVEL"
    else:
        objetivo = "-"
    gap = f"{linha.gap_percentual:.2f}" if linha.gap_percentual is not None else "-"
    nome = f"{linha.dataset}/{Path(linha.instancia).stem}"
    return f"{nome:<20}{objetivo:>12}{linha.melhor:>12.2f}{gap:>9}  {linha.obs}"


def salvar_csv(linhas: list[LinhaComparacao], arquivo: Path) -> None:
    """Grava a tabela de comparação em CSV, criando o diretório se necessário."""
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    with arquivo.open("w", newline="") as saida:
        escritor = csv.DictWriter(saida, fieldnames=COLUNAS_CSV)
        escritor.writeheader()
        escritor.writerows(linha.como_registro_csv() for linha in linhas)


def _caminho_para_exibir(caminho: Path) -> Path:
    """Exibe o caminho relativo à raiz do repositório, quando estiver dentro dela."""
    return caminho.relative_to(RAIZ) if caminho.is_relative_to(RAIZ) else caminho


def _ler_argumentos() -> argparse.Namespace:
    """Define e lê os argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--datasets", nargs="+", default=DATASETS_PADRAO)
    parser.add_argument("--solucoes", type=Path, default=RAIZ / "solucoes")
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    parser.add_argument("--checker-oficial", action="store_true")
    return parser.parse_args()


def main() -> None:
    """Compara as soluções com as referências, imprime o relatório e grava o CSV."""
    args = _ler_argumentos()
    referencias = carregar_referencias(ARQUIVO_REFERENCIAS, args.datasets)
    linhas = [comparar(ref, args.solucoes, args.checker_oficial) for ref in referencias]

    imprimir_relatorio(linhas, args.datasets)
    salvar_csv(linhas, args.saida)
    print(f"tabela salva em {_caminho_para_exibir(args.saida)}")


if __name__ == "__main__":
    main()
