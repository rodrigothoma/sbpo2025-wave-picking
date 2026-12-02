"""Testes da leitura e escrita de soluções."""

from __future__ import annotations

from pathlib import Path

import pytest

from wave_picking import Solucao, escrever_solucao, ler_solucao


def test_escreve_no_formato_oficial(tmp_path: Path) -> None:
    """Cada lista é precedida pelo seu tamanho, um valor por linha."""
    arquivo = tmp_path / "solucao.txt"
    escrever_solucao(Solucao([0, 1, 2, 4], [1, 3]), arquivo)
    assert arquivo.read_text() == "4\n0\n1\n2\n4\n2\n1\n3\n"


def test_leitura_inverte_a_escrita(tmp_path: Path) -> None:
    """Ler um arquivo gravado devolve a mesma solução."""
    solucao = Solucao([3, 0, 7], [2])
    arquivo = tmp_path / "subdir" / "solucao.txt"
    escrever_solucao(solucao, arquivo)
    assert ler_solucao(arquivo) == solucao


def test_solucao_vazia(tmp_path: Path) -> None:
    """Uma solução sem pedidos nem corredores é representada por dois zeros."""
    arquivo = tmp_path / "vazia.txt"
    escrever_solucao(Solucao([], []), arquivo)
    assert ler_solucao(arquivo) == Solucao([], [])


def test_arquivo_sem_corredores_gera_erro(tmp_path: Path) -> None:
    """Um arquivo que termina antes da lista de corredores é rejeitado."""
    arquivo = tmp_path / "incompleta.txt"
    arquivo.write_text("2\n0\n1\n")
    with pytest.raises(IndexError):
        ler_solucao(arquivo)
