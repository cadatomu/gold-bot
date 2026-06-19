"""Notificaciones Telegram para el search bot."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable

import requests

from .models import Listing

log = logging.getLogger(__name__)
_TIMEOUT = 15


class Telegram:
    def __init__(self, token: str, chat_id: str):
        self._token = token
        self._chat_id = str(chat_id)
        self._base = f"https://api.telegram.org/bot{token}"
        self._offset = 0

    def enabled(self) -> bool:
        return bool(self._token and self._chat_id)

    def _ts(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    def send(self, text: str, disable_preview: bool = False) -> None:
        if not self.enabled():
            log.info("[TG sin configurar] %s", text)
            return
        try:
            r = requests.post(
                f"{self._base}/sendMessage",
                json={
                    "chat_id": self._chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": disable_preview,
                },
                timeout=_TIMEOUT,
            )
            r.raise_for_status()
        except Exception as e:
            log.error("Telegram send error: %s", e)

    def send_listing(self, item: Listing) -> None:
        src = {
            "mercadolibre": "🛒 MercadoLibre",
            "facebook": "📘 Facebook",
            "websearch": "🌐 Web",
            "realestate": "🏠 Inmueble",
        }.get(item.source, item.source)
        lines = [f"{src} — <b>{_esc(item.title)}</b>"]
        if item.price is not None:
            lines.append(f"💰 {item.price_str()}")
        if item.location:
            lines.append(f"📍 {_esc(item.location)}")
        if item.snippet:
            lines.append(_esc(item.snippet[:200]))
        lines.append(f'🔗 <a href="{item.url}">Ver anuncio</a>')
        self.send("\n".join(lines))

    def send_start(self, sources: list[str], n_searches: int, interval_min: int) -> None:
        self.send(
            "🔎 <b>SearchBot arrancado</b>\n"
            f"Fuentes   : {', '.join(sources) or '(ninguna)'}\n"
            f"Búsquedas : {n_searches}\n"
            f"Intervalo : cada {interval_min} min\n"
            f"🕐 {self._ts()}"
        )

    def send_cycle(self, found: int, new: int, errors: int) -> None:
        self.send(
            f"📊 <b>Ciclo completado</b>\n"
            f"Resultados revisados : {found}\n"
            f"Novedades enviadas   : {new}\n"
            f"Errores de fuente    : {errors}\n"
            f"🕐 {self._ts()}"
        )

    def send_error(self, msg: str) -> None:
        self.send(f"⚠️ <b>ERROR</b>\n{_esc(msg[:400])}")

    def poll_commands(self, handlers: dict[str, Callable]) -> None:
        if not self.enabled():
            return
        try:
            r = requests.get(
                f"{self._base}/getUpdates",
                params={"offset": self._offset, "timeout": 1},
                timeout=10,
            )
            for update in r.json().get("result", []):
                self._offset = update["update_id"] + 1
                msg = update.get("message", {})
                text = (msg.get("text") or "").strip().lower()
                chat = str(msg.get("chat", {}).get("id", ""))
                if chat != self._chat_id:
                    continue
                for cmd, fn in handlers.items():
                    if text.startswith(cmd.lower()):
                        fn()
                        break
        except Exception as e:
            log.debug("Telegram poll error: %s", e)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
