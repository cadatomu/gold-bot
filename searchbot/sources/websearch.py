"""Búsqueda web genérica vía DuckDuckGo (HTML endpoint, sin API key).

Endpoint público html.duckduckgo.com/html/ — devuelve HTML que parseamos con
BeautifulSoup. Es 'best-effort': si DuckDuckGo cambia el HTML o limita, devuelve [].
Puedes acotar a un sitio con el operador site: en la query, p.ej.:
  "casas en renta site:inmuebles24.com"
"""
from __future__ import annotations

import logging
from urllib.parse import parse_qs, urlparse

import requests

try:
    from bs4 import BeautifulSoup
    _HAS_BS4 = True
except Exception:
    _HAS_BS4 = False

from ..models import Listing
from .base import Source

log = logging.getLogger(__name__)

_URL = "https://html.duckduckgo.com/html/"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


class WebSearch(Source):
    name = "websearch"

    def search(self, query, max_price=None, location=None, limit=20):
        if not _HAS_BS4:
            log.error("websearch necesita beautifulsoup4 (pip install beautifulsoup4)")
            return []
        q = query
        if location:
            q = f"{q} {location}"
        try:
            r = requests.post(_URL, data={"q": q}, headers=_HEADERS, timeout=20)
            r.raise_for_status()
        except Exception as e:
            log.error("websearch error: %s", e)
            return []

        soup = BeautifulSoup(r.text, "html.parser")
        out: list[Listing] = []
        for res in soup.select(".result")[:limit]:
            a = res.select_one(".result__a")
            if not a:
                continue
            url = _clean_ddg_url(a.get("href", ""))
            if not url:
                continue
            snip = res.select_one(".result__snippet")
            out.append(Listing(
                source=self.name,
                title=a.get_text(strip=True),
                url=url,
                snippet=snip.get_text(strip=True) if snip else None,
                query=query,
            ))
        return out


def _clean_ddg_url(href: str) -> str:
    """DuckDuckGo envuelve el destino en /l/?uddg=<url-real>."""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        qs = parse_qs(parsed.query)
        if "uddg" in qs:
            return qs["uddg"][0]
    return href
