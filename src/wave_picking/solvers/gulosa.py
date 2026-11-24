"""Heurística construtiva gulosa por abertura de corredores.

Os corredores úteis são abertos um a um, do que oferece mais unidades úteis para o
que oferece menos. A cada abertura, entram na onda os pedidos que passaram a ter
todos os itens disponíveis no estoque livre dos corredores abertos, desde que o
total continue dentro de ``UB``. Cada passo ``k`` define uma solução candidata (os
``k`` primeiros corredores e os pedidos adicionados até ali); a melhor viável é a
resposta, depois de retirados os corredores que se tornaram desnecessários.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from ..avaliacao import calcular_objetivo, demanda_por_item
from ..instancia import Instancia, MapaItens
from ..preprocessamento import Preprocessamento, preprocessar
from ..refinamento import remover_corredores_redundantes
from ..solucao import Solucao


@dataclass(frozen=True)
class _Prefixo:
    """Solução formada pelos primeiros pedidos e corredores da construção.

    Attributes:
        n_pedidos: Quantidade de pedidos adicionados até o passo.
        n_corredores: Quantidade de corredores abertos até o passo.
        objetivo: Valor objetivo da solução.
    """

    n_pedidos: int
    n_corredores: int
    objetivo: float


class GulosaPorCorredores:
    """Construtiva gulosa que abre corredores em ordem de oferta útil.

    Não tem parâmetros: é determinística e roda em menos de um segundo nas maiores
    instâncias, servindo de solução de referência e de ponto de partida para
    métodos mais fortes.
    """

    def resolver(self, instancia: Instancia) -> Solucao:
        """Constrói a onda abrindo corredores até não haver como melhorar.

        Args:
            instancia: Instância do problema.

        Returns:
            O melhor prefixo viável encontrado, sem corredores redundantes. Se
            nenhum atingir ``LB``, parte de todos os pedidos adicionados com todos
            os corredores abertos.
        """
        preprocessamento = preprocessar(instancia)
        construcao = _ConstrucaoIncremental(instancia, preprocessamento.pedidos_candidatos)
        melhor: _Prefixo | None = None

        for corredor in ordenar_por_oferta_util(instancia, preprocessamento):
            construcao.abrir(corredor)
            melhor = _melhor_entre(melhor, construcao.prefixo_viavel())
            if melhor is not None and _nenhum_prefixo_maior_supera(instancia, melhor, construcao):
                break

        return remover_corredores_redundantes(instancia, construcao.solucao(melhor))


def ordenar_por_oferta_util(instancia: Instancia, preprocessamento: Preprocessamento) -> list[int]:
    """Ordena os corredores úteis pela oferta útil, da maior para a menor.

    A oferta útil de um corredor soma, para cada item, o mínimo entre o seu estoque
    e a demanda total dos pedidos candidatos: unidades que nenhum pedido pode
    consumir não contam. Empates são resolvidos pelo menor índice.

    Args:
        instancia: Instância do problema.
        preprocessamento: Resultado do pré-processamento da instância.

    Returns:
        Índices dos corredores úteis em ordem de abertura.
    """
    demanda = demanda_por_item(instancia, preprocessamento.pedidos_candidatos)
    return sorted(
        preprocessamento.corredores_uteis,
        key=lambda a: (-_oferta_util(instancia.corredores[a], demanda), a),
    )


def _oferta_util(corredor: MapaItens, demanda: MapaItens) -> int:
    """Soma as unidades do corredor limitadas à demanda total de cada item."""
    return sum(min(unidades, demanda.get(item, 0)) for item, unidades in corredor.items())


def _melhor_entre(atual: _Prefixo | None, novo: _Prefixo | None) -> _Prefixo | None:
    """Mantém o prefixo de maior objetivo (o mais antigo em caso de empate)."""
    if novo is None:
        return atual
    if atual is None or novo.objetivo > atual.objetivo:
        return novo
    return atual


def _nenhum_prefixo_maior_supera(
    instancia: Instancia, melhor: _Prefixo, construcao: _ConstrucaoIncremental
) -> bool:
    """Indica se abrir mais corredores não pode melhorar o objetivo.

    Com ``k + 1`` corredores o objetivo é no máximo ``UB / (k + 1)``.
    """
    proximo_n_corredores = len(construcao.corredores_abertos) + 1
    return melhor.objetivo >= instancia.ub / proximo_n_corredores


class _ConstrucaoIncremental:
    """Estado da onda enquanto os corredores são abertos.

    Mantém o estoque livre (aberto e ainda não consumido) de cada item e, para cada
    pedido candidato, quantos dos seus itens ainda não existem em nenhum corredor
    aberto. Um pedido com zero itens faltando está *pronto* e entra na onda assim
    que houver estoque livre e folga em ``UB``.
    """

    def __init__(self, instancia: Instancia, candidatos: Iterable[int]) -> None:
        """Prepara a construção com nenhum corredor aberto e a onda vazia.

        Args:
            instancia: Instância do problema.
            candidatos: Pedidos que podem entrar na onda.
        """
        self._instancia = instancia
        self._pedidos_por_item: dict[int, list[int]] = defaultdict(list)
        self._itens_faltando: dict[int, int] = {}
        for o in candidatos:
            self._itens_faltando[o] = len(instancia.pedidos[o])
            for item in instancia.pedidos[o]:
                self._pedidos_por_item[item].append(o)
        self._estoque_livre: MapaItens = defaultdict(int)
        self._itens_cobertos: set[int] = set()
        self._prontos: set[int] = set()
        self.unidades = 0
        self.pedidos_adicionados: list[int] = []
        self.corredores_abertos: list[int] = []

    def abrir(self, corredor: int) -> None:
        """Abre o corredor e adiciona os pedidos que passaram a caber na onda."""
        self.corredores_abertos.append(corredor)
        for item, unidades in self._instancia.corredores[corredor].items():
            if item not in self._itens_cobertos:
                self._cobrir(item)
            self._estoque_livre[item] += unidades
        for o in self._prontos_com_itens_do(corredor):
            self._tentar_adicionar(o)

    def prefixo_viavel(self) -> _Prefixo | None:
        """Retorna a solução do passo atual, se ela atingir ``LB``."""
        if self.unidades < self._instancia.lb:
            return None
        objetivo = calcular_objetivo(self.unidades, len(self.corredores_abertos))
        return _Prefixo(len(self.pedidos_adicionados), len(self.corredores_abertos), objetivo)

    def solucao(self, prefixo: _Prefixo | None) -> Solucao:
        """Monta a solução de um prefixo, ou a do passo atual se ``prefixo`` for ``None``."""
        if prefixo is None:
            return Solucao(list(self.pedidos_adicionados), list(self.corredores_abertos))
        return Solucao(
            self.pedidos_adicionados[: prefixo.n_pedidos],
            self.corredores_abertos[: prefixo.n_corredores],
        )

    def _cobrir(self, item: int) -> None:
        """Marca o item como disponível e atualiza os pedidos que o contêm."""
        self._itens_cobertos.add(item)
        for o in self._pedidos_por_item.get(item, ()):
            self._itens_faltando[o] -= 1
            if self._itens_faltando[o] == 0:
                self._prontos.add(o)

    def _prontos_com_itens_do(self, corredor: int) -> list[int]:
        """Pedidos prontos, ainda fora da onda, com algum item do corredor."""
        afetados = {
            o
            for item in self._instancia.corredores[corredor]
            for o in self._pedidos_por_item.get(item, ())
            if o in self._prontos
        }
        return sorted(afetados)

    def _tentar_adicionar(self, pedido: int) -> None:
        """Adiciona o pedido à onda se houver estoque livre e folga em ``UB``."""
        unidades_pedido = self._instancia.unidades_pedido[pedido]
        if self.unidades + unidades_pedido > self._instancia.ub:
            return
        itens = self._instancia.pedidos[pedido]
        if any(unidades > self._estoque_livre[item] for item, unidades in itens.items()):
            return
        for item, unidades in itens.items():
            self._estoque_livre[item] -= unidades
        self._prontos.discard(pedido)
        self.pedidos_adicionados.append(pedido)
        self.unidades += unidades_pedido
