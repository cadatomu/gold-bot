"""Facebook Marketplace — scraper BEST-EFFORT (frágil y NO oficial).

⚠️ AVISO IMPORTANTE
   Automatizar Facebook va contra los Términos de Servicio de Meta. Facebook
   tiene anti-bots agresivos y puede bloquear/banear la cuenta usada. Este
   módulo es opcional, frágil (se rompe cuando Facebook cambia el HTML) y se
   ofrece solo porque el usuario lo pidió explícitamente. Úsalo bajo tu propio
   riesgo y, de preferencia, con una cuenta secundaria.

Requisitos:
   pip install playwright && playwright install chromium

Estrategia:
   - Abre marketplace con la query y parsea los enlaces /marketplace/item/...
   - Usa estado de sesión guardado (FB_STATE_FILE) si existe, para evitar login
     repetido. Para generarlo, ejecuta una vez en modo no-headless e inicia
     sesión a mano (ver searchbot/scripts/fb_login.py).
"""
from __future__ import annotations

import logging
import os
import re
from urllib.parse import quote

from ..models import Listing
from .base import Source

log = logging.getLogger(__name__)

_BASE = "https://www.facebook.com"


class FacebookMarketplace(Source):
    name = "facebook"

    def __init__(self, city: str = "mexico-city", state_file: str | None = None,
                 headless: bool = True):
        self._city = city
        self._state = state_file or os.getenv("FB_STATE_FILE", "fb_state.json")
        self._headless = headless

    def search(self, query, max_price=None, location=None, limit=20):
        try:
            from playwright.sync_api import sync_playwright
        except Exception:
            log.error("Facebook necesita Playwright: pip install playwright && "
                      "playwright install chromium")
            return []

        url = (f"{_BASE}/marketplace/{self._city}/search?query={quote(query)}"
               + (f"&maxPrice={int(max_price)}" if max_price else ""))
        out: list[Listing] = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=self._headless)
                ctx_kwargs = {}
                if os.path.exists(self._state):
                    ctx_kwargs["storage_state"] = self._state
                ctx = browser.new_context(**ctx_kwargs)
                page = ctx.new_page()
                page.goto(url, timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(4000)
                # Scroll para forzar carga de más tarjetas
                for _ in range(3):
                    page.mouse.wheel(0, 3000)
                    page.wait_for_timeout(1500)
                anchors = page.eval_on_selector_all(
                    'a[href*="/marketplace/item/"]',
                    "els => els.map(e => ({href: e.href, text: e.innerText}))",
                )
                browser.close()
        except Exception as e:
            log.error("Facebook scrape error: %s", e)
            return []

        seen = set()
        for a in anchors:
            href = a.get("href", "").split("?")[0]
            m = re.search(r"/marketplace/item/(\d+)", href)
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            text = (a.get("text") or "").strip()
            price = _parse_price(text)
            title = _first_nonprice_line(text) or "Anuncio Marketplace"
            out.append(Listing(
                source=self.name,
                title=title,
                url=href,
                price=price,
                location=location or self._city,
                query=query,
            ))
            if len(out) >= limit:
                break
        return out


def _parse_price(text: str) -> float | None:
    m = re.search(r"\$\s?([\d.,]+)", text)
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def _first_nonprice_line(text: str) -> str | None:
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("$"):
            return line[:120]
    return None
