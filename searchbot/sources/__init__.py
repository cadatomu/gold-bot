"""Registro de fuentes disponibles."""
from .base import Source
from .facebook import FacebookMarketplace
from .mercadolibre import MercadoLibre
from .realestate import RealEstateMX
from .websearch import WebSearch

__all__ = [
    "Source", "MercadoLibre", "WebSearch", "FacebookMarketplace",
    "RealEstateMX", "build_source",
]


def build_source(name: str, **kwargs) -> Source:
    name = name.lower()
    if name == "mercadolibre":
        return MercadoLibre(**kwargs)
    if name == "websearch":
        return WebSearch()
    if name == "realestate":
        return RealEstateMX(**kwargs)
    if name == "facebook":
        return FacebookMarketplace(**kwargs)
    raise ValueError(f"Fuente desconocida: {name}")
