"""Tests del SearchBot. No tocan la red: las respuestas HTTP están simuladas."""
from __future__ import annotations

import os
import tempfile
from unittest.mock import MagicMock, patch

import pytest

from searchbot.models import Listing
from searchbot.store import SeenStore
from searchbot.sources import build_source
from searchbot.sources import mercadolibre as ml
from searchbot.sources import realestate as re_src
from searchbot.sources import websearch as ws


# ── models ────────────────────────────────────────────────────────────────────

def test_uid_stable_by_url():
    a = Listing(source="x", title="A", url="https://h/1")
    b = Listing(source="y", title="B", url="https://h/1")   # mismo url
    c = Listing(source="x", title="A", url="https://h/2")
    assert a.uid == b.uid                # misma url -> mismo uid
    assert a.uid != c.uid

def test_uid_without_url_uses_title():
    a = Listing(source="x", title="Hola", url="")
    b = Listing(source="x", title="Hola", url="")
    assert a.uid == b.uid

def test_price_str():
    assert Listing(source="x", title="t", url="u", price=12000).price_str() == "$12,000 MXN"
    assert Listing(source="x", title="t", url="u").price_str() == "s/precio"


# ── store (dedup) ─────────────────────────────────────────────────────────────

def test_store_dedup():
    path = tempfile.mktemp(suffix=".db")
    s = SeenStore(path)
    item = Listing(source="ml", title="Casa", url="https://h/1")
    dup = Listing(source="ml", title="Casa", url="https://h/1")
    assert s.is_new(item) is True
    s.mark(item)
    assert s.is_new(item) is False
    assert s.is_new(dup) is False       # mismo uid
    assert s.count() == 1
    s.close()
    os.remove(path)


# ── websearch (parseo HTML simulado) ──────────────────────────────────────────

_DDG_HTML = """
<div class="result"><a class="result__a"
  href="//duckduckgo.com/l/?uddg=https%3A%2F%2Finmuebles24.com%2Fcasa-1">Casa GDL</a>
  <a class="result__snippet">3 recamaras $12,000</a></div>
<div class="result"><a class="result__a"
  href="//duckduckgo.com/l/?uddg=https%3A%2F%2Finmuebles24.com%2Fcasa-2">Depto</a></div>
"""

def test_websearch_parses_and_unwraps_url():
    resp = MagicMock(text=_DDG_HTML)
    resp.raise_for_status = lambda: None
    with patch.object(ws.requests, "post", return_value=resp):
        r = ws.WebSearch().search("casa renta", limit=5)
    assert len(r) == 2
    assert r[0].url == "https://inmuebles24.com/casa-1"   # ya sin envoltorio DDG
    assert r[0].snippet and "recamaras" in r[0].snippet

def test_websearch_handles_error():
    with patch.object(ws.requests, "post", side_effect=RuntimeError("boom")):
        assert ws.WebSearch().search("x") == []


# ── mercadolibre (parseo + filtro + refresh) ──────────────────────────────────

_ML_JSON = {"results": [
    {"title": "iPhone 15", "permalink": "https://ml/1", "price": 13999,
     "currency_id": "MXN", "address": {"state_name": "Jalisco"}},
    {"title": "iPhone 15 Pro", "permalink": "https://ml/2", "price": 20000,
     "currency_id": "MXN", "address": {"state_name": "CDMX"}},
]}

def test_mercadolibre_parses_and_filters_location():
    resp = MagicMock(status_code=200)
    resp.json = lambda: _ML_JSON
    resp.raise_for_status = lambda: None
    with patch.object(ml.requests, "get", return_value=resp):
        r = ml.MercadoLibre().search("iphone", location="Jalisco", limit=5)
    assert len(r) == 1 and r[0].location == "Jalisco"

def test_mercadolibre_401_without_refresh_returns_empty():
    resp = MagicMock(status_code=401)
    with patch.object(ml.requests, "get", return_value=resp), \
         patch.dict(os.environ, {}, clear=True):
        assert ml.MercadoLibre().search("x") == []

def test_mercadolibre_refreshes_on_401():
    bad = MagicMock(status_code=401)
    good = MagicMock(status_code=200)
    good.json = lambda: _ML_JSON
    good.raise_for_status = lambda: None
    env = {"MELI_REFRESH_TOKEN": "rt", "MELI_CLIENT_ID": "c", "MELI_CLIENT_SECRET": "s"}
    with patch.object(ml.requests, "get", side_effect=[bad, good]), \
         patch("searchbot.scripts.meli_token.refresh",
               return_value={"access_token": "new", "refresh_token": "rt2"}), \
         patch.dict(os.environ, env, clear=True):
        r = ml.MercadoLibre().search("iphone", limit=5)
    assert len(r) == 2          # tras refrescar, el reintento sí trae datos


# ── realestate (extracción de precio + fan-out por portal) ────────────────────

@pytest.mark.parametrize("text,expected", [
    ("Casa en renta $15,000 al mes", 15000),
    ("Bonito depto $12.000 mensuales", 12000),   # separador de miles europeo
    ("Ver $3 fotos disponibles", None),          # descarta precios absurdos
    ("Sin precio aquí", None),
])
def test_realestate_price_extraction(text, expected):
    assert re_src._extract_price(text) == expected

def test_realestate_fans_out_and_filters_maxprice():
    def fake_search(q, location=None, limit=20):
        # un resultado por portal; precio embebido en el título
        return [Listing(source="websearch", title=f"Casa $10,000 ({q[-12:]})",
                        url=f"https://{q.split('site:')[-1]}/x")]
    with patch.object(re_src.WebSearch, "search", side_effect=fake_search):
        src = re_src.RealEstateMX(portals=["a.com", "b.com"])
        r = src.search("casa renta", max_price=18000, limit=10)
    assert len(r) == 2 and all(x.source == "realestate" for x in r)
    # con max_price 5000 todo queda fuera (precio 10000 > 5000)
    with patch.object(re_src.WebSearch, "search", side_effect=fake_search):
        r2 = re_src.RealEstateMX(portals=["a.com"]).search("x", max_price=5000)
    assert r2 == []


# ── registro de fuentes ───────────────────────────────────────────────────────

@pytest.mark.parametrize("name", ["websearch", "mercadolibre", "realestate", "facebook"])
def test_build_source(name):
    kwargs = {"city": "mexico-city"} if name == "facebook" else {}
    assert build_source(name, **kwargs).name == name

def test_build_source_unknown():
    with pytest.raises(ValueError):
        build_source("noexiste")
