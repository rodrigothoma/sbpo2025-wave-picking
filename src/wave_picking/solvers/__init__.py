"""Estratégias de solução do Problema de Seleção de Pedidos em Ondas."""

from .base import Solver
from .gulosa import GulosaPorCorredores

__all__ = ["GulosaPorCorredores", "Solver"]
