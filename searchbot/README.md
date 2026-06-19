# SearchBot 🔎 → Telegram

Bot que busca en **varias fuentes de internet** y te manda **solo las novedades**
por Telegram. Pensado para México: casas/deptos en renta, precios de productos y
búsqueda web general.

> Subproyecto independiente dentro del repo. No tiene relación con el bot de
> trading (`bot/`, `src/`).

## Fuentes

| Fuente         | Llaves         | Estado    | Notas                                                        |
|----------------|----------------|-----------|--------------------------------------------------------------|
| `websearch`    | ninguna        | ✅ estable | DuckDuckGo. Acota con `site:inmuebles24.com` en la query.    |
| `realestate`   | ninguna        | ✅ estable | Inmuebles MX en varios portales (Inmuebles24, Lamudi, Vivanuncios...). |
| `mercadolibre` | opcional token | ✅ / ⚠️    | API pública MX (productos e inmuebles). Auto-refresh de token. |
| `facebook`     | login Playwright | ⚠️ frágil | Marketplace. Va **contra los TOS de Meta**; úsalo bajo tu riesgo. |

## Instalación

```bash
cd gold-bot
pip install -r searchbot/requirements.txt
cp searchbot/.env.example searchbot/.env      # y rellena TELEGRAM_TOKEN / CHAT_ID
```

### Telegram en 1 minuto
1. Habla con **@BotFather** → `/newbot` → copia el **token**.
2. Escríbele un mensaje a tu bot.
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` y copia tu **chat_id**.
4. Pégalos en `searchbot/.env`.

## Configurar búsquedas

Edita **`searchbot/config.yml`** (no se toca código). Ejemplo:

```yaml
interval_min: 30
searches:
  - query: "departamento renta"
    sources: [mercadolibre]
    location: "Jalisco"
    max_price: 12000
  - query: "casa en renta 3 recamaras site:inmuebles24.com"
    sources: [websearch]
    location: "Guadalajara"
```

## Ejecutar

```bash
# Una sola pasada (ideal para probar o para cron)
python -m searchbot.main --once

# Loop continuo (repite cada interval_min). Responde a /status en Telegram.
python -m searchbot.main
```

## MercadoLibre con token (opcional, evita 403)

Si una búsqueda de MercadoLibre devuelve 401/403, configura OAuth:

```bash
export MELI_CLIENT_ID=...        # de https://developers.mercadolibre.com.mx
export MELI_CLIENT_SECRET=...
python -m searchbot.scripts.meli_token --auth-url     # abre, autoriza, copia ?code=
python -m searchbot.scripts.meli_token --code <CODE>  # imprime ACCESS y REFRESH
```
Pega `MELI_ACCESS_TOKEN` y `MELI_REFRESH_TOKEN` en `.env`. Con `CLIENT_ID/SECRET`
+ `REFRESH`, el bot **refresca el token solo** cuando caduca.

## Tests

```bash
python -m pytest searchbot/tests/ -q     # 19 tests, sin tocar la red
```

## Facebook Marketplace (opcional)

```bash
pip install playwright && playwright install chromium
python -m searchbot.scripts.fb_login          # inicia sesión a mano (1 vez)
```
Luego descomenta el bloque `facebook` en `config.yml`. Recomendado: cuenta
secundaria. Es frágil: si Facebook cambia el HTML, deja de funcionar.

## Cómo crecer
- Nueva fuente: crea `searchbot/sources/mi_fuente.py` con una clase `Source` y
  regístrala en `sources/__init__.py:build_source`. El resto (dedup, Telegram,
  scheduler) ya funciona.
