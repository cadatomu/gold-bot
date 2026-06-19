"""Interfaz común de las fuentes de búsqueda."""
from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Listing


class Source(ABC):
    name: str = "base"

    @abstractmethod
    def search(self, query: str, max_price: float | None = None,
               location: str | None = None, limit: int = 20) -> list[Listing]:
        """Devuelve resultados normalizados. Nunca debe lanzar: captura y []"""
        raise NotImplementedError
