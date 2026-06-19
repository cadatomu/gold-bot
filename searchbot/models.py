"""Modelo de datos común a todas las fuentes."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Listing:
    """Un resultado normalizado, venga de donde venga."""
    source: str                      # "mercadolibre" | "facebook" | "websearch"
    title: str
    url: str
    price: Optional[float] = None    # MXN cuando aplica
    currency: str = "MXN"
    location: Optional[str] = None
    image: Optional[str] = None
    snippet: Optional[str] = None
    query: str = ""                  # qué búsqueda lo generó

    @property
    def uid(self) -> str:
        """ID estable para deduplicar entre corridas.

        Preferimos la URL (única por anuncio). Si no hay, hash de fuente+título.
        """
        base = self.url.strip() or f"{self.source}:{self.title}"
        return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]

    def price_str(self) -> str:
        if self.price is None:
            return "s/precio"
        return f"${self.price:,.0f} {self.currency}"
