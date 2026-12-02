"""Preparação dos dados das tabelas de comparação para as figuras."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .avaliacao import ResumoMetricas, avaliar, resumir_metricas
from .instancia import Instancia
from .solucao import Solucao

TOLERANCIA_GANHO = 1e-12
"""Diferença de razão considerada igualdade ao resumir melhorias."""


@dataclass(frozen=True)
class RegistroComparacao:
    """Uma instância em uma tabela de comparação.

    Attributes:
        dataset: Nome do dataset.
        instancia: Nome do arquivo da instância.
        objetivo: Objetivo obtido, ou zero se a solução não foi avaliada.
        melhor: Melhor valor objetivo conhecido.
        viavel: Se a solução é viável.
        razao: Razão entre objetivo e melhor valor conhecido.
        perda_absoluta: Diferença entre o melhor valor conhecido e o objetivo.
    """

    dataset: str
    instancia: str
    objetivo: float
    melhor: float
    viavel: bool
    razao: float
    perda_absoluta: float


@dataclass(frozen=True)
class ResumoDataset:
    """Métricas agregadas de um dataset.

    Attributes:
        dataset: Nome do dataset.
        avaliacoes: Quantidade de instâncias consideradas.
        media_razoes: Média das razões objetivo/melhor.
        razao_somas: Razão entre a soma dos objetivos e a soma dos melhores valores.
    """

    dataset: str
    avaliacoes: int
    media_razoes: float
    razao_somas: float


@dataclass(frozen=True)
class ComparacaoMetrica:
    """Valor de uma métrica antes e depois do refino.

    Attributes:
        grupo: Dataset ou ``global``.
        metrica: Nome da métrica.
        antes: Valor no baseline.
        depois: Valor após o refino.
        ganho: Diferença entre ``depois`` e ``antes``.
    """

    grupo: str
    metrica: str
    antes: float
    depois: float
    ganho: float


@dataclass(frozen=True)
class EvolucaoInstancia:
    """Mudança de uma instância entre o baseline e o refino.

    Attributes:
        dataset: Nome do dataset.
        instancia: Nome do arquivo da instância.
        chave: Identificador ``dataset/instancia``.
        razao_antes: Razão no baseline.
        razao_depois: Razão após o refino.
        ganho: Diferença entre ``razao_depois`` e ``razao_antes``.
    """

    dataset: str
    instancia: str
    chave: str
    razao_antes: float
    razao_depois: float
    ganho: float


@dataclass(frozen=True)
class PerdaInstancia:
    """Instância ranqueada pela perda absoluta restante.

    Attributes:
        chave: Identificador ``dataset/instancia``.
        perda_absoluta: Diferença entre o melhor valor conhecido e o objetivo.
    """

    chave: str
    perda_absoluta: float


@dataclass(frozen=True)
class GanhoDataset:
    """Resumo das mudanças por instância em um dataset.

    Attributes:
        dataset: Nome do dataset.
        melhoradas: Instâncias com razão maior após o refino.
        iguais: Instâncias com razão inalterada.
        pioradas: Instâncias com razão menor após o refino.
        ganho_medio: Média dos ganhos de razão.
    """

    dataset: str
    melhoradas: int
    iguais: int
    pioradas: int
    ganho_medio: float


@dataclass(frozen=True)
class ConjuntoA0020:
    """Uma das soluções mostradas no diagrama de ``a/instance_0020``.

    Attributes:
        nome: Identificador da solução (``gulosa``, ``refino`` ou ``ótimo``).
        pedidos: Índices dos pedidos selecionados.
        corredores: Índices dos corredores visitados.
        unidades: Unidades coletadas pela onda.
        objetivo: Unidades por corredor visitado.
    """

    nome: str
    pedidos: tuple[int, ...]
    corredores: tuple[int, ...]
    unidades: int
    objetivo: float


@dataclass(frozen=True)
class DiagramaA0020:
    """Dados para o diagrama explicativo de ``a/instance_0020``.

    Attributes:
        nome: Identificador da instância.
        lb: Limite inferior de unidades da onda.
        ub: Limite superior de unidades da onda.
        unidades_pedido: Unidades em cada pedido, na ordem dos índices.
        unidades_corredor: Unidades disponíveis em cada corredor.
        conjuntos: Soluções gulosa, refinada e ótima.
    """

    nome: str
    lb: int
    ub: int
    unidades_pedido: list[int]
    unidades_corredor: list[int]
    conjuntos: list[ConjuntoA0020]


def ler_comparacao(caminho: Path) -> list[RegistroComparacao]:
    """Lê uma tabela produzida por ``scripts/avaliar.py``.

    Args:
        caminho: Arquivo CSV com as colunas de comparação.

    Returns:
        Registros na ordem em que aparecem no arquivo.
    """
    with caminho.open(newline="") as entrada:
        return [
            RegistroComparacao(
                dataset=linha["dataset"],
                instancia=linha["instancia"],
                objetivo=_numero(linha["objetivo"]),
                melhor=_numero(linha["melhor"]),
                viavel=linha["viavel"].strip().lower() == "true",
                razao=_numero(linha["razao"]),
                perda_absoluta=_numero(linha["perda_absoluta"]),
            )
            for linha in csv.DictReader(entrada)
        ]


def resumir(registros: list[RegistroComparacao]) -> ResumoMetricas:
    """Calcula as duas métricas oficiais para um conjunto de instâncias.

    Soluções inviáveis entram com objetivo zero, conforme a avaliação do trabalho.

    Args:
        registros: Instâncias a agregar.

    Returns:
        Média das razões e razão das somas.
    """
    return resumir_metricas(
        (registro.objetivo if registro.viavel else 0.0, registro.melhor) for registro in registros
    )


def resumos_por_dataset(registros: list[RegistroComparacao]) -> list[ResumoDataset]:
    """Agrupa as métricas por dataset.

    Args:
        registros: Instâncias a agregar.

    Returns:
        Um resumo por dataset, em ordem alfabética.
    """
    resumos: list[ResumoDataset] = []
    for dataset in sorted({registro.dataset for registro in registros}):
        bloco = [registro for registro in registros if registro.dataset == dataset]
        metricas = resumir(bloco)
        resumos.append(
            ResumoDataset(dataset, len(bloco), metricas.media_razoes, metricas.razao_somas)
        )
    return resumos


def comparar_metricas(
    antes: list[RegistroComparacao], depois: list[RegistroComparacao]
) -> list[ComparacaoMetrica]:
    """Compara as duas métricas por dataset e no total.

    Args:
        antes: Registros do baseline.
        depois: Registros após o refino.

    Returns:
        Linhas com os valores antes, depois e o ganho de cada métrica.
    """
    datasets = sorted({registro.dataset for registro in antes + depois})
    grupos = [
        (
            dataset,
            [registro for registro in antes if registro.dataset == dataset],
            [registro for registro in depois if registro.dataset == dataset],
        )
        for dataset in datasets
    ]
    grupos.append(("global", antes, depois))

    linhas: list[ComparacaoMetrica] = []
    for grupo, bloco_antes, bloco_depois in grupos:
        metricas_antes = resumir(bloco_antes)
        metricas_depois = resumir(bloco_depois)
        linhas.extend(
            [
                _comparacao(
                    grupo,
                    "Média das razões",
                    metricas_antes.media_razoes,
                    metricas_depois.media_razoes,
                ),
                _comparacao(
                    grupo,
                    "Razão das somas",
                    metricas_antes.razao_somas,
                    metricas_depois.razao_somas,
                ),
            ]
        )
    return linhas


def evolucao_por_instancia(
    antes: list[RegistroComparacao], depois: list[RegistroComparacao]
) -> list[EvolucaoInstancia]:
    """Relaciona a razão de cada instância antes e depois do refino.

    Args:
        antes: Registros do baseline.
        depois: Registros após o refino.

    Returns:
        Evoluções em ordem alfabética de ``dataset/instancia``.

    Raises:
        ValueError: Se as duas tabelas não cobrem exatamente as mesmas instâncias.
    """
    mapa_antes = {_chave(registro): registro for registro in antes}
    mapa_depois = {_chave(registro): registro for registro in depois}
    if set(mapa_antes) != set(mapa_depois):
        raise ValueError("as tabelas antes e depois têm conjuntos diferentes de instâncias")

    return [
        EvolucaoInstancia(
            dataset=mapa_antes[chave].dataset,
            instancia=mapa_antes[chave].instancia,
            chave=chave,
            razao_antes=mapa_antes[chave].razao,
            razao_depois=mapa_depois[chave].razao,
            ganho=mapa_depois[chave].razao - mapa_antes[chave].razao,
        )
        for chave in sorted(mapa_antes)
    ]


def maiores_perdas(
    registros: list[RegistroComparacao], quantidade: int = 10
) -> list[PerdaInstancia]:
    """Seleciona as instâncias com maior perda absoluta restante.

    Args:
        registros: Registros após o refino.
        quantidade: Número máximo de instâncias retornadas.

    Returns:
        Perdas em ordem decrescente, com empate por chave alfabética.

    Raises:
        ValueError: Se ``quantidade`` não for positiva.
    """
    if quantidade <= 0:
        raise ValueError("quantidade deve ser positiva")
    ordenados = sorted(registros, key=lambda registro: (-registro.perda_absoluta, _chave(registro)))
    return [
        PerdaInstancia(_chave(registro), registro.perda_absoluta)
        for registro in ordenados[:quantidade]
    ]


def resumir_ganhos(evolucoes: list[EvolucaoInstancia]) -> list[GanhoDataset]:
    """Conta melhorias e calcula o ganho médio de razão por dataset.

    Args:
        evolucoes: Mudanças por instância.

    Returns:
        Um resumo por dataset, em ordem alfabética.
    """
    resumos: list[GanhoDataset] = []
    for dataset in sorted({evolucao.dataset for evolucao in evolucoes}):
        bloco = [evolucao for evolucao in evolucoes if evolucao.dataset == dataset]
        resumos.append(
            GanhoDataset(
                dataset=dataset,
                melhoradas=sum(evolucao.ganho > TOLERANCIA_GANHO for evolucao in bloco),
                iguais=sum(abs(evolucao.ganho) <= TOLERANCIA_GANHO for evolucao in bloco),
                pioradas=sum(evolucao.ganho < -TOLERANCIA_GANHO for evolucao in bloco),
                ganho_medio=sum(evolucao.ganho for evolucao in bloco) / len(bloco),
            )
        )
    return resumos


def preparar_diagrama_a0020(
    instancia: Instancia,
    gulosa: Solucao,
    refino: Solucao,
    otimo: Solucao,
) -> DiagramaA0020:
    """Prepara as três soluções do diagrama explicativo de ``a/0020``.

    Args:
        instancia: Instância ``a/instance_0020``.
        gulosa: Solução da construtiva original.
        refino: Solução após o refino do grupo.
        otimo: Solução ótima usada apenas como referência didática.

    Returns:
        Unidades por pedido/corredor e os conjuntos selecionados nas três soluções.
    """
    return DiagramaA0020(
        nome=instancia.nome,
        lb=instancia.lb,
        ub=instancia.ub,
        unidades_pedido=list(instancia.unidades_pedido),
        unidades_corredor=[sum(corredor.values()) for corredor in instancia.corredores],
        conjuntos=[
            _conjunto_a0020("gulosa", instancia, gulosa),
            _conjunto_a0020("refino", instancia, refino),
            _conjunto_a0020("ótimo", instancia, otimo),
        ],
    )


def rotulo_curto(chave: str) -> str:
    """Resume ``x/instance_0010.txt`` como ``x/0010`` para os rótulos das figuras.

    Args:
        chave: Identificador ``dataset/instancia``.

    Returns:
        Identificador abreviado.
    """
    dataset, separador, instancia = chave.partition("/")
    if not separador:
        return chave
    numero = Path(instancia).stem.removeprefix("instance_")
    return f"{dataset}/{numero}"


def _conjunto_a0020(nome: str, instancia: Instancia, solucao: Solucao) -> ConjuntoA0020:
    """Avalia uma solução e monta a entrada correspondente do diagrama."""
    avaliacao = avaliar(instancia, solucao)
    return ConjuntoA0020(
        nome=nome,
        pedidos=tuple(sorted(solucao.pedidos)),
        corredores=tuple(sorted(solucao.corredores)),
        unidades=avaliacao.unidades,
        objetivo=avaliacao.objetivo,
    )


def _chave(registro: RegistroComparacao) -> str:
    """Monta o identificador ``dataset/instancia`` de um registro."""
    return f"{registro.dataset}/{registro.instancia}"


def _comparacao(grupo: str, metrica: str, antes: float, depois: float) -> ComparacaoMetrica:
    """Cria uma linha de comparação com o ganho já calculado."""
    return ComparacaoMetrica(grupo, metrica, antes, depois, depois - antes)


def _numero(valor: str | None) -> float:
    """Converte um campo numérico do CSV, tratando vazio como zero."""
    if valor is None or not valor.strip():
        return 0.0
    return float(valor)
