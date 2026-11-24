"""Testes da leitura de instâncias."""

from __future__ import annotations

from pathlib import Path

import pytest

from wave_picking import Instancia, ler_instancia


def test_le_dimensoes_e_limites_do_exemplo(instancia_exemplo: Instancia) -> None:
    """O cabeçalho e a última linha definem dimensões, LB e UB."""
    assert instancia_exemplo.nome == "exemplo"
    assert instancia_exemplo.n_pedidos == 5
    assert instancia_exemplo.n_itens == 5
    assert instancia_exemplo.n_corredores == 5
    assert (instancia_exemplo.lb, instancia_exemplo.ub) == (5, 12)


def test_le_pedidos_e_corredores_como_mapas(instancia_exemplo: Instancia) -> None:
    """Cada linha vira um mapa item → unidades (Tabelas 1 e 2 do enunciado)."""
    assert instancia_exemplo.pedidos[3] == {0: 1, 2: 2, 3: 1, 4: 1}
    assert instancia_exemplo.corredores[2] == {1: 2, 3: 1, 4: 2}


def test_pre_calcula_unidades_de_cada_pedido(instancia_exemplo: Instancia) -> None:
    """``unidades_pedido`` soma as quantidades de cada pedido."""
    assert instancia_exemplo.unidades_pedido == [4, 2, 3, 5, 1]


def test_arquivo_truncado_gera_erro(tmp_path: Path) -> None:
    """Um arquivo com menos linhas que o cabeçalho anuncia é rejeitado."""
    arquivo = tmp_path / "truncado.txt"
    arquivo.write_text("2 1 1\n1 0 1\n")
    with pytest.raises(IndexError):
        ler_instancia(arquivo)
