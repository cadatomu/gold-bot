"""Carga de configuración: variables de entorno + config.yml."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class SearchSpec:
    query: str
    sources: list[str]
    max_price: float | None = None
    location: str | None = None
    limit: int = 20


@dataclass
class Config:
    telegram_token: str
    telegram_chat_id: str
    interval_min: int
    searches: list[SearchSpec] = field(default_factory=list)
    fb_city: str = "mexico-city"
    notify_cycle_summary: bool = True

    @property
    def active_sources(self) -> list[str]:
        s: set[str] = set()
        for spec in self.searches:
            s.update(spec.sources)
        return sorted(s)


def load(path: str = "searchbot/config.yml") -> Config:
    raw = {}
    p = Path(path)
    if p.exists():
        raw = yaml.safe_load(p.read_text()) or {}

    searches = [
        SearchSpec(
            query=s["query"],
            sources=s.get("sources", ["websearch"]),
            max_price=s.get("max_price"),
            location=s.get("location"),
            limit=s.get("limit", 20),
        )
        for s in raw.get("searches", [])
    ]

    return Config(
        telegram_token=os.getenv("TELEGRAM_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        interval_min=int(os.getenv("INTERVAL_MIN", raw.get("interval_min", 30))),
        searches=searches,
        fb_city=raw.get("fb_city", "mexico-city"),
        notify_cycle_summary=raw.get("notify_cycle_summary", True),
    )
