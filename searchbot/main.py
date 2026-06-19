"""SearchBot — busca en varias fuentes y avisa novedades por Telegram.

Uso:
    python -m searchbot.main            # loop continuo
    python -m searchbot.main --once     # una sola pasada (útil para probar/cron)
"""
from __future__ import annotations

import argparse
import logging
import time

from dotenv import load_dotenv

from . import config as cfg
from .sources import build_source
from .store import SeenStore
from .telegram import Telegram

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("searchbot")


def run_cycle(conf: cfg.Config, tg: Telegram, store: SeenStore) -> None:
    # cache de instancias de fuente (reutiliza navegador/credenciales)
    cache: dict[str, object] = {}

    def get_source(name: str):
        if name not in cache:
            kwargs = {"city": conf.fb_city} if name == "facebook" else {}
            cache[name] = build_source(name, **kwargs)
        return cache[name]

    total_found = total_new = errors = 0

    for spec in conf.searches:
        for sname in spec.sources:
            try:
                src = get_source(sname)
            except Exception as e:
                log.error("No se pudo crear fuente %s: %s", sname, e)
                errors += 1
                continue
            try:
                results = src.search(
                    spec.query, max_price=spec.max_price,
                    location=spec.location, limit=spec.limit,
                )
            except Exception as e:
                log.error("Fuente %s falló en '%s': %s", sname, spec.query, e)
                errors += 1
                continue

            log.info("[%s] '%s' -> %d resultados", sname, spec.query, len(results))
            total_found += len(results)
            for item in results:
                if store.is_new(item):
                    tg.send_listing(item)
                    store.mark(item)
                    total_new += 1

    log.info("Ciclo: %d revisados, %d novedades, %d errores",
             total_found, total_new, errors)
    if conf.notify_cycle_summary:
        tg.send_cycle(total_found, total_new, errors)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="una sola pasada y salir")
    args = ap.parse_args()

    load_dotenv()
    conf = cfg.load()
    tg = Telegram(conf.telegram_token, conf.telegram_chat_id)
    store = SeenStore("data/searchbot_state.db")

    if not conf.searches:
        log.warning("No hay búsquedas en searchbot/config.yml — nada que hacer.")
        return

    log.info("Fuentes activas: %s | %d búsquedas | cada %d min",
             conf.active_sources, len(conf.searches), conf.interval_min)
    tg.send_start(conf.active_sources, len(conf.searches), conf.interval_min)

    if args.once:
        run_cycle(conf, tg, store)
        store.close()
        return

    try:
        while True:
            try:
                run_cycle(conf, tg, store)
            except Exception as e:
                log.exception("Error en ciclo")
                tg.send_error(str(e))
            # espera fragmentada para poder atender /status
            slept = 0
            interval = conf.interval_min * 60
            while slept < interval:
                tg.poll_commands({"/status": lambda: tg.send(
                    f"✅ SearchBot activo. {len(conf.searches)} búsquedas, "
                    f"{store.count()} items vistos.")})
                time.sleep(5)
                slept += 5
    except KeyboardInterrupt:
        log.info("Detenido por el usuario.")
    finally:
        store.close()


if __name__ == "__main__":
    main()
