"""Fuente dedicada de inmuebles en México.

Los portales mexicanos (Inmuebles24, Lamudi, Vivanuncios...) usan Cloudflare y
render por JavaScript, así que un scraper directo con requests es frágil e
inestable. En vez de eso, esta fuente hace búsquedas acotadas por sitio
(`site:`) sobre cada portal usando WebSearch (DuckDuckGo) y normaliza los
resultados, extrayendo precio y ubicación del título/snippet cuando es posible.

Ventaja: estable y sin llaves. Desventaja: depende de lo que el buscador haya
indexado (no es tiempo-real perfecto), por eso se complementa bien con la
fuente `mercadolibre`.
"""
from __future__ import annotations

import logging
import re

from ..models import Listing
from .base import Source
from .websearch import WebSearch

log = logging.getLogger(__name__)

# Portales inmobiliarios MX más relevantes.
DEFAULT_PORTALS = [
    "inmuebles24.com",
    "lamudi.com.mx",
    "vivanuncios.com.mx",
    "casasyterrenos.com",
    "propiedades.com",
]

_PRICE_RE = re.compile(r"\$\s?([\d][\d.,]*)")


class RealEstateMX(Source):
    name = "realestate"

    def __init__(self, portals: list[str] | None = None):
        self._portals = portals or DEFAULT_PORTALS
        self._web = WebSearch()

    def search(self, query, max_price=None, location=None, limit=20):
        per_portal = max(2, limit // len(self._portals))
        out: list[Listing] = []
        seen_urls: set[str] = set()

        for portal in self._portals:
            q = f"{query} site:{portal}"
            try:
                results = self._web.search(q, location=location, limit=per_portal)
            except Exception as e:
                log.error("realestate[%s] error: %s", portal, e)
                continue
            for r in results:
                if r.url in seen_urls:
                    continue
                seen_urls.add(r.url)
                price = _extract_price(f"{r.title} {r.snippet or ''}")
                if max_price is not None and price is not None and price > max_price:
                    continue
                out.append(Listing(
                    source=self.name,
                    title=r.title,
                    url=r.url,
                    price=price,
                    currency="MXN",
                    location=location,
                    snippet=r.snippet,
                    query=query,
                ))
                if len(out) >= limit:
                    return out
        return out


def _extract_price(text: str) -> float | None:
    """Busca un precio plausible (>= 1000) en el texto."""
    for m in _PRICE_RE.finditer(text):
        raw = m.group(1).replace(",", "")
        # quita separadores de miles tipo "12.000"
        if raw.count(".") == 1 and len(raw.split(".")[1]) == 3:
            raw = raw.replace(".", "")
        try:
            val = float(raw)
        except ValueError:
            continue
        if val >= 1000:          # descarta "$3 fotos", "$0", etc.
            return val
    return None
