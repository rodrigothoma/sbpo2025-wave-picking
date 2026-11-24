"""Fixtures compartilhadas: o exemplo da Seção 3 da descrição do problema.

O exemplo tem 5 pedidos, 5 itens e 5 corredores, com LB = 5 e UB = 12. A solução
ótima (valor 5) seleciona os pedidos 0, 1, 2 e 4 e visita os corredores 1 e 3.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from wave_picking import Instancia, ler_instancia

CONTEUDO_EXEMPLO = """\
5 5 5
2 0 3 2 1
2 1 1 3 1
2 2 1 4 2
4 0 1 2 2 3 1 4 1
1 1 1
4 0 2 1 1 2 1 4 1
4 0 2 1 1 2 2 4 1
3 1 2 3 1 4 2
4 0 2 1 1 3 1 4 1
4 1 1 2 2 3 1 4 2
5 12
"""
"""Tabelas 1 e 2 do enunciado no formato oficial de instância."""


@pytest.fixture
def arquivo_exemplo(tmp_path: Path) -> Path:
    """Grava o exemplo do enunciado em um arquivo temporário."""
    arquivo = tmp_path / "exemplo.txt"
    arquivo.write_text(CONTEUDO_EXEMPLO)
    return arquivo


@pytest.fixture
def instancia_exemplo(arquivo_exemplo: Path) -> Instancia:
    """Instância do exemplo do enunciado, lida pelo leitor oficial do projeto."""
    return ler_instancia(arquivo_exemplo)
