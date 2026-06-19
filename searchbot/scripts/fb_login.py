"""Genera el archivo de sesión de Facebook para el scraper de Marketplace.

⚠️ Automatizar Facebook va contra sus Términos. Usa una cuenta secundaria.

Uso:
    pip install playwright && playwright install chromium
    python -m searchbot.scripts.fb_login

Abre una ventana de Chromium: inicia sesión a mano, espera a ver tu feed y
pulsa ENTER en la terminal. Se guardará fb_state.json (o $FB_STATE_FILE) con
las cookies para reutilizar la sesión sin volver a loguear.
"""
from __future__ import annotations

import os


def main() -> None:
    from playwright.sync_api import sync_playwright

    state_file = os.getenv("FB_STATE_FILE", "fb_state.json")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto("https://www.facebook.com/login", wait_until="domcontentloaded")
        input("Inicia sesión en la ventana, espera a ver tu feed y pulsa ENTER aquí...")
        ctx.storage_state(path=state_file)
        browser.close()
    print(f"✅ Sesión guardada en {state_file}")


if __name__ == "__main__":
    main()
