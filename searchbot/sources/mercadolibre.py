"""Fuente MercadoLibre México (sitio MLM).

Usa la API pública de búsqueda. MercadoLibre ha ido endureciendo el acceso:
algunos endpoints ahora piden un access token (OAuth). Por eso:
  - Si hay MELI_ACCESS_TOKEN en el entorno, se manda como Bearer.
  - Si no, se intenta sin token (puede funcionar o devolver 401/403 según la zona).
Cubre tanto productos como inmuebles (renta de casas/deptos) porque el
endpoint de búsqueda es el mismo; basta con la query adecuada.
"""
from __future__ import annotations

import logging
import os

import requests

from ..models import Listing
from .base import Source

log = logging.getLogger(__name__)

_API = "https://api.mercadolibre.com/sites/MLM/search"


class MercadoLibre(Source):
    name = "mercadolibre"

    def __init__(self, access_token: str | None = None):
        self._token = access_token or os.getenv("MELI_ACCESS_TOKEN", "")

    def search(self, query, max_price=None, location=None, limit=20):
        params = {"q": query, "limit": min(limit, 50)}
        if max_price is not None:
            params["price"] = f"*-{int(max_price)}"
        headers = {"User-Agent": "searchbot/1.0"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            r = requests.get(_API, params=params, headers=headers, timeout=20)
            if r.status_code in (401, 403):
                log.warning("MercadoLibre exige token (HTTP %s). "
                            "Configura MELI_ACCESS_TOKEN.", r.status_code)
                return []
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            log.error("MercadoLibre error: %s", e)
            return []

        out: list[Listing] = []
        for it in data.get("results", []):
            loc = (
                it.get("address", {}).get("state_name")
                or it.get("seller_address", {}).get("city", {}).get("name")
            )
            if location and loc and location.lower() not in loc.lower():
                continue
            out.append(Listing(
                source=self.name,
                title=it.get("title", "(sin título)"),
                url=it.get("permalink", ""),
                price=it.get("price"),
                currency=it.get("currency_id", "MXN"),
                location=loc,
                image=it.get("thumbnail"),
                query=query,
            ))
        return out
