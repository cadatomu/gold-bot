"""Fuente MercadoLibre México (sitio MLM).

Usa la API pública de búsqueda. MercadoLibre ha ido endureciendo el acceso:
algunos endpoints ahora piden un access token (OAuth). Por eso:
  - Si hay MELI_ACCESS_TOKEN en el entorno, se manda como Bearer.
  - Si el token expira (401/403) y hay MELI_REFRESH_TOKEN + credenciales de app,
    se refresca automáticamente y se reintenta una vez.
  - Sin token se intenta igual (puede funcionar o devolver 401/403 según la zona).
Cubre productos e inmuebles (renta de casas/deptos): el endpoint de búsqueda es
el mismo; basta con la query adecuada.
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

    # ── refresh automático ────────────────────────────────────────────────────
    def _try_refresh(self) -> bool:
        rt = os.getenv("MELI_REFRESH_TOKEN", "")
        cid = os.getenv("MELI_CLIENT_ID", "")
        secret = os.getenv("MELI_CLIENT_SECRET", "")
        if not (rt and cid and secret):
            return False
        try:
            from ..scripts.meli_token import refresh
            tok = refresh(rt, cid, secret)
            self._token = tok.get("access_token", "")
            new_rt = tok.get("refresh_token")
            if new_rt:
                os.environ["MELI_REFRESH_TOKEN"] = new_rt
            os.environ["MELI_ACCESS_TOKEN"] = self._token
            log.info("MercadoLibre: token refrescado automáticamente.")
            return bool(self._token)
        except Exception as e:
            log.error("MercadoLibre: fallo al refrescar token: %s", e)
            return False

    def _request(self, params: dict) -> requests.Response:
        headers = {"User-Agent": "searchbot/1.0"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return requests.get(_API, params=params, headers=headers, timeout=20)

    def search(self, query, max_price=None, location=None, limit=20):
        params = {"q": query, "limit": min(limit, 50)}
        if max_price is not None:
            params["price"] = f"*-{int(max_price)}"
        try:
            r = self._request(params)
            if r.status_code in (401, 403) and self._try_refresh():
                r = self._request(params)
            if r.status_code in (401, 403):
                log.warning("MercadoLibre exige token válido (HTTP %s). "
                            "Configura/refresca MELI_ACCESS_TOKEN.", r.status_code)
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
