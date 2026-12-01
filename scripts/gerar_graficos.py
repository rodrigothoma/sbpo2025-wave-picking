"""Gera figuras de análise do refino a partir das tabelas antes/depois.

As figuras comparam a gulosa ("antes") com o refino ("depois") e não são usadas nos
slides, cujos gráficos são desenhados no próprio ``apresentacao/index.html``. As duas
tabelas são CSVs do ``scripts/avaliar.py`` (ver a seção "Figuras e apresentação" do
README para os comandos que as produzem).

Uso:
    uv run --group viz scripts/gerar_graficos.py
    uv run --group viz scripts/gerar_graficos.py --formatos png svg
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from wave_picking import Solucao, ler_instancia  # noqa: E402
from wave_picking.solvers import GulosaPorCorredores  # noqa: E402
from wave_picking.solvers.refino import SolverRefinoPorRemocao  # noqa: E402
from wave_picking.visualizacao import (  # noqa: E402
    ComparacaoMetrica,
    DiagramaA0020,
    EvolucaoInstancia,
    GanhoDataset,
    PerdaInstancia,
    RegistroComparacao,
    comparar_metricas,
    evolucao_por_instancia,
    ler_comparacao,
    maiores_perdas,
    preparar_diagrama_a0020,
    resumir_ganhos,
    rotulo_curto,
)

if TYPE_CHECKING:
    from matplotlib.figure import Figure

SAIDA_PADRAO = RAIZ / "resultados" / "graficos"
ANTES_PADRAO = RAIZ / "resultados" / "antes.csv"
DEPOIS_PADRAO = RAIZ / "resultados" / "depois.csv"
FORMATOS_VALIDOS = ("png", "svg")
FORMATOS_PADRAO = ["png"]
METRICAS = ("Média das razões", "Razão das somas")
MAX_PERDAS_PADRAO = 10
OTIMO_A0020 = Solucao([1, 2], [4])
"""Referência didática do ótimo de ``a/instance_0020``, fora das soluções entregues."""


@dataclass(frozen=True)
class DadosGraficos:
    """Dados preparados para as figuras.

    Attributes:
        antes: Registros do baseline.
        depois: Registros após o refino.
        metricas: Comparação das duas métricas por dataset e no total.
        evolucoes: Mudança de razão por instância.
        ganhos: Resumo das mudanças por dataset.
        perdas: Instâncias com maior perda absoluta restante.
        diagrama: Dados do exemplo explicativo ``a/instance_0020``.
    """

    antes: list[RegistroComparacao]
    depois: list[RegistroComparacao]
    metricas: list[ComparacaoMetrica]
    evolucoes: list[EvolucaoInstancia]
    ganhos: list[GanhoDataset]
    perdas: list[PerdaInstancia]
    diagrama: DiagramaA0020


def preparar_dados(
    arquivo_antes: Path,
    arquivo_depois: Path,
    max_perdas: int = MAX_PERDAS_PADRAO,
    raiz: Path = RAIZ,
) -> DadosGraficos:
    """Lê as tabelas e prepara os conjuntos usados pelas figuras.

    Args:
        arquivo_antes: CSV do baseline.
        arquivo_depois: CSV após o refino.
        max_perdas: Quantidade máxima de instâncias no gráfico de perdas.
        raiz: Raiz do repositório, usada para localizar ``a/instance_0020``.

    Returns:
        Dados organizados para plotagem.
    """
    antes = ler_comparacao(arquivo_antes)
    depois = ler_comparacao(arquivo_depois)
    evolucoes = evolucao_por_instancia(antes, depois)
    return DadosGraficos(
        antes=antes,
        depois=depois,
        metricas=comparar_metricas(antes, depois),
        evolucoes=evolucoes,
        ganhos=resumir_ganhos(evolucoes),
        perdas=maiores_perdas(depois, max_perdas),
        diagrama=_preparar_diagrama_a0020(raiz),
    )


def gerar_figuras(dados: DadosGraficos, diretorio: Path, formatos: list[str]) -> list[Path]:
    """Grava as cinco figuras da apresentação.

    Args:
        dados: Dados preparados por ``preparar_dados``.
        diretorio: Pasta de destino das figuras.
        formatos: Extensões desejadas (``png`` e/ou ``svg``).

    Returns:
        Caminhos dos arquivos gravados.

    Raises:
        ValueError: Se algum formato não for suportado.
    """
    _validar_formatos(formatos)
    import matplotlib  # noqa: PLC0415

    matplotlib.use("Agg")
    _pyplot()

    print(f"matplotlib {matplotlib.__version__}")
    diretorio.mkdir(parents=True, exist_ok=True)
    caminhos: list[Path] = []
    caminhos.extend(_grafico_metricas(dados, diretorio, formatos))
    caminhos.extend(_grafico_evolucao(dados, diretorio, formatos))
    caminhos.extend(_grafico_ganhos(dados, diretorio, formatos))
    caminhos.extend(_grafico_perdas(dados, diretorio, formatos))
    caminhos.extend(_grafico_diagrama_a0020(dados, diretorio, formatos))
    return caminhos


def _grafico_metricas(dados: DadosGraficos, diretorio: Path, formatos: list[str]) -> list[Path]:
    """Plota as duas métricas por dataset e no total, antes e depois."""
    plt = _pyplot()
    grupos = sorted({linha.grupo for linha in dados.metricas if linha.grupo != "global"})
    grupos.append("global")
    figuras, eixos = plt.subplots(1, 2, figsize=(12, 4.5))
    for eixo, metrica in zip(eixos, METRICAS, strict=True):
        linhas = {linha.grupo: linha for linha in dados.metricas if linha.metrica == metrica}
        posicoes = list(range(len(grupos)))
        eixo.bar(
            [p - 0.2 for p in posicoes],
            [linhas[g].antes for g in grupos],
            width=0.4,
            label="antes (gulosa)",
        )
        eixo.bar(
            [p + 0.2 for p in posicoes],
            [linhas[g].depois for g in grupos],
            width=0.4,
            label="depois (refino)",
        )
        eixo.set_xticks(posicoes, grupos)
        eixo.set_title(metrica)
        eixo.set_ylim(0, 1)
        eixo.grid(axis="y", alpha=0.3)
        eixo.legend(fontsize=8)
    figuras.tight_layout()
    return _salvar(figuras, "metricas_dataset", diretorio, formatos)


def _grafico_evolucao(dados: DadosGraficos, diretorio: Path, formatos: list[str]) -> list[Path]:
    """Plota a razão depois contra a razão antes, com a diagonal sem ganho."""
    plt = _pyplot()
    figuras, eixos = plt.subplots(figsize=(7, 6))
    for dataset in sorted({evolucao.dataset for evolucao in dados.evolucoes}):
        bloco = [evolucao for evolucao in dados.evolucoes if evolucao.dataset == dataset]
        eixos.scatter(
            [evolucao.razao_antes for evolucao in bloco],
            [evolucao.razao_depois for evolucao in bloco],
            s=28,
            alpha=0.8,
            label=dataset,
        )
    limite = max([1.0, *[e.razao_depois for e in dados.evolucoes]]) * 1.02
    eixos.plot([0, limite], [0, limite], "--", color="gray", linewidth=1, label="sem ganho")
    eixos.set_xlim(0, limite)
    eixos.set_ylim(0, limite)
    eixos.set_xlabel("razão antes (gulosa)")
    eixos.set_ylabel("razão depois (refino)")
    eixos.set_title("Razão por instância: pontos acima da diagonal melhoraram")
    eixos.grid(alpha=0.3)
    eixos.legend()
    figuras.tight_layout()
    return _salvar(figuras, "evolucao_instancias", diretorio, formatos)


def _grafico_ganhos(dados: DadosGraficos, diretorio: Path, formatos: list[str]) -> list[Path]:
    """Plota o ganho médio de razão e as contagens de melhoria por dataset."""
    plt = _pyplot()
    figuras, eixos = plt.subplots(figsize=(7, 4.5))
    nomes = [ganho.dataset for ganho in dados.ganhos]
    posicoes = list(range(len(nomes)))
    barras = eixos.bar(posicoes, [ganho.ganho_medio for ganho in dados.ganhos], width=0.6)
    for barra, ganho in zip(barras, dados.ganhos, strict=True):
        eixos.text(
            barra.get_x() + barra.get_width() / 2,
            barra.get_height(),
            f"{ganho.melhoradas}↑ {ganho.pioradas}↓",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    eixos.set_xticks(posicoes, nomes)
    eixos.axhline(0, color="black", linewidth=0.8)
    eixos.set_ylabel("ganho médio de razão")
    eixos.set_title("Melhoria por dataset (↑ melhoradas, ↓ pioradas)")
    eixos.grid(axis="y", alpha=0.3)
    figuras.tight_layout()
    return _salvar(figuras, "ganhos_dataset", diretorio, formatos)


def _grafico_perdas(dados: DadosGraficos, diretorio: Path, formatos: list[str]) -> list[Path]:
    """Plota as maiores perdas absolutas restantes, antes e depois."""
    plt = _pyplot()
    antes = {_chave(registro): registro.perda_absoluta for registro in dados.antes}
    depois = {_chave(registro): registro.perda_absoluta for registro in dados.depois}
    perdas = dados.perdas
    posicoes = list(range(len(perdas)))
    figuras, eixos = plt.subplots(figsize=(8, 6))
    eixos.barh(
        [p + 0.2 for p in posicoes],
        [antes[p.chave] for p in perdas],
        height=0.4,
        label="antes (gulosa)",
    )
    eixos.barh(
        [p - 0.2 for p in posicoes],
        [depois[p.chave] for p in perdas],
        height=0.4,
        label="depois (refino)",
    )
    eixos.set_yticks(posicoes, [rotulo_curto(perda.chave) for perda in perdas], fontsize=8)
    eixos.invert_yaxis()
    eixos.set_xlabel("perda absoluta (melhor - objetivo)")
    eixos.set_title("Maiores perdas absolutas restantes")
    eixos.grid(axis="x", alpha=0.3)
    eixos.legend(fontsize=8)
    figuras.tight_layout()
    return _salvar(figuras, "perdas_absolutas", diretorio, formatos)


def _grafico_diagrama_a0020(
    dados: DadosGraficos, diretorio: Path, formatos: list[str]
) -> list[Path]:
    """Plota pedidos e corredores selecionados na gulosa, no refino e no ótimo."""
    plt = _pyplot()
    diagrama = dados.diagrama
    figuras, eixos = plt.subplots(3, 2, figsize=(10, 8))
    for linha, conjunto in enumerate(diagrama.conjuntos):
        colunas = (
            ("pedidos", diagrama.unidades_pedido, conjunto.pedidos, f"{conjunto.unidades} un."),
            (
                "corredores",
                diagrama.unidades_corredor,
                conjunto.corredores,
                f"obj {conjunto.objetivo:.2f}",
            ),
        )
        for coluna, (nome, unidades, selecionados, resumo) in enumerate(colunas):
            eixo = eixos[linha, coluna]
            posicoes = list(range(len(unidades)))
            cores = ["#2f7fbf" if posicao in selecionados else "#d9d9d9" for posicao in posicoes]
            eixo.bar(posicoes, unidades, color=cores)
            eixo.set_xticks(posicoes, [str(posicao) for posicao in posicoes])
            eixo.set_title(f"{conjunto.nome}: {nome} ({resumo})", fontsize=10)
            eixo.set_ylim(0, max(unidades) * 1.15)
            eixo.grid(axis="y", alpha=0.3)
    titulo = f"{rotulo_curto('a/instance_0020.txt')}: LB {diagrama.lb}, UB {diagrama.ub}"
    figuras.suptitle(titulo)
    figuras.tight_layout()
    return _salvar(figuras, "diagrama_a0020", diretorio, formatos)


def _preparar_diagrama_a0020(raiz: Path) -> DiagramaA0020:
    """Monta o diagrama a partir da instância oficial e dos solvers do grupo."""
    instancia = ler_instancia(raiz / "datasets" / "a" / "instance_0020.txt")
    gulosa = GulosaPorCorredores().resolver(instancia)
    refino = SolverRefinoPorRemocao().resolver(instancia)
    return preparar_diagrama_a0020(instancia, gulosa, refino, OTIMO_A0020)


def _salvar(
    figura: Figure,
    nome: str,
    diretorio: Path,
    formatos: list[str],
) -> list[Path]:
    """Grava uma figura em todos os formatos pedidos e libera a memória."""
    plt = _pyplot()
    caminhos: list[Path] = []
    for formato in formatos:
        caminho = diretorio / f"{nome}.{formato}"
        figura.savefig(caminho, dpi=150, bbox_inches="tight")
        caminhos.append(caminho)
    plt.close(figura)
    return caminhos


def _chave(registro: RegistroComparacao) -> str:
    """Monta o identificador ``dataset/instancia`` de um registro."""
    return f"{registro.dataset}/{registro.instancia}"


def _pyplot() -> Any:  # noqa: ANN401
    """Importa ``pyplot`` sob demanda, depois de definido o backend Agg."""
    import matplotlib.pyplot as plt  # noqa: PLC0415

    return plt


def _validar_formatos(formatos: list[str]) -> None:
    """Garante que pelo menos um formato suportado foi pedido."""
    if not formatos:
        raise ValueError("informe ao menos um formato")
    invalidos = [formato for formato in formatos if formato not in FORMATOS_VALIDOS]
    if invalidos:
        raise ValueError(f"formatos não suportados: {', '.join(invalidos)}")


def _caminho_para_exibir(caminho: Path) -> Path:
    """Exibe o caminho relativo à raiz do repositório, quando estiver dentro dela."""
    return caminho.relative_to(RAIZ) if caminho.is_relative_to(RAIZ) else caminho


def _ler_argumentos() -> argparse.Namespace:
    """Define e lê os argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--antes", type=Path, default=ANTES_PADRAO)
    parser.add_argument("--depois", type=Path, default=DEPOIS_PADRAO)
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    parser.add_argument("--formatos", nargs="+", choices=FORMATOS_VALIDOS, default=FORMATOS_PADRAO)
    parser.add_argument("--max-perdas", type=int, default=MAX_PERDAS_PADRAO)
    return parser.parse_args()


def main() -> None:
    """Prepara os dados, gera as figuras e informa os caminhos gravados."""
    args = _ler_argumentos()
    for arquivo in (args.antes, args.depois):
        if not arquivo.exists():
            raise FileNotFoundError(f"tabela não encontrada: {arquivo}")
    dados = preparar_dados(args.antes, args.depois, args.max_perdas)
    caminhos = gerar_figuras(dados, args.saida, args.formatos)
    print(f"{len(caminhos)} figuras salvas em {_caminho_para_exibir(args.saida)}")


if __name__ == "__main__":
    main()
