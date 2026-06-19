"""Obtener / refrescar el access token de MercadoLibre (OAuth 2.0).

MercadoLibre exige token en varios endpoints. Flujo (una sola vez):

1) Crea una app en https://developers.mercadolibre.com.mx → copia App ID
   (client_id) y Secret. Pon un Redirect URI, p.ej. https://localhost/callback.

2) Exporta credenciales y abre la URL de autorización que imprime este script:
       export MELI_CLIENT_ID=xxxx
       export MELI_CLIENT_SECRET=yyyy
       export MELI_REDIRECT_URI=https://localhost/callback
       python -m searchbot.scripts.meli_token --auth-url

3) Inicia sesión, autoriza, y copia el  ?code=  de la URL de redirección:
       python -m searchbot.scripts.meli_token --code <CODE>

   Imprime ACCESS y REFRESH token. Guárdalos en searchbot/.env:
       MELI_ACCESS_TOKEN=...
       MELI_REFRESH_TOKEN=...

Refrescar manualmente (el bot también lo hace solo ante un 401):
       python -m searchbot.scripts.meli_token --refresh <REFRESH_TOKEN>
"""
from __future__ import annotations

import argparse
import os

import requests

AUTH_BASE = "https://auth.mercadolibre.com.mx/authorization"
TOKEN_URL = "https://api.mercadolibre.com/oauth/token"


def auth_url() -> str:
    cid = os.environ["MELI_CLIENT_ID"]
    redirect = os.getenv("MELI_REDIRECT_URI", "https://localhost/callback")
    return (f"{AUTH_BASE}?response_type=code&client_id={cid}"
            f"&redirect_uri={redirect}")


def exchange_code(code: str) -> dict:
    return _post({
        "grant_type": "authorization_code",
        "client_id": os.environ["MELI_CLIENT_ID"],
        "client_secret": os.environ["MELI_CLIENT_SECRET"],
        "code": code,
        "redirect_uri": os.getenv("MELI_REDIRECT_URI", "https://localhost/callback"),
    })


def refresh(refresh_token: str,
            client_id: str | None = None,
            client_secret: str | None = None) -> dict:
    return _post({
        "grant_type": "refresh_token",
        "client_id": client_id or os.environ["MELI_CLIENT_ID"],
        "client_secret": client_secret or os.environ["MELI_CLIENT_SECRET"],
        "refresh_token": refresh_token,
    })


def _post(data: dict) -> dict:
    r = requests.post(TOKEN_URL, data=data,
                      headers={"Accept": "application/json"}, timeout=20)
    r.raise_for_status()
    return r.json()


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--auth-url", action="store_true", help="imprime URL de login")
    g.add_argument("--code", help="intercambia el code por tokens")
    g.add_argument("--refresh", help="refresca con un refresh_token")
    args = ap.parse_args()

    if args.auth_url:
        print("Abre esta URL, autoriza y copia el ?code= de la redirección:\n")
        print(auth_url())
        return

    tok = exchange_code(args.code) if args.code else refresh(args.refresh)
    print("ACCESS  :", tok.get("access_token"))
    print("REFRESH :", tok.get("refresh_token"))
    print("EXPIRES :", tok.get("expires_in"), "seg")
    print("\nGuarda en searchbot/.env:")
    print(f"MELI_ACCESS_TOKEN={tok.get('access_token')}")
    print(f"MELI_REFRESH_TOKEN={tok.get('refresh_token')}")


if __name__ == "__main__":
    main()
