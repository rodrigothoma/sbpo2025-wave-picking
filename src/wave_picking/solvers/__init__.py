"""Estratégias de solução do Problema de Seleção de Pedidos em Ondas."""

from .base import Solver
from .grasp import Grasp
from .gulosa import GulosaPorCorredores

__all__ = ["Grasp", "GulosaPorCorredores", "Solver"]
