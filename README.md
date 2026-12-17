# KEILA AI platform

The original Flask platform is retained. The Cloudflare Worker source is under `src/`; the local `app.py` remains the Termux entry point.

## Local testing (Termux)

```bash
cd ~/Keila-final
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Cloudflare Workers build

Use Cloudflare **Workers Builds**, not Pages. Keep the deploy command:

```bash
pip install uv && uv run --group dev pywrangler deploy
```

The Worker imports the Flask application from `src/app.py`; Jinja templates are embedded in `src/template_data.py`; public files are served from `static/` at `/static/`.

## Important production database limitation

The current application still uses Python `sqlite3` with a local file named `codex700.db`. Cloudflare Workers' local runtime filesystem is not durable shared storage. The Worker package fix does **not** migrate this database to D1. Do not use this deployment for real customer accounts, balances, deposits, withdrawals, or financial records until the SQLite data layer is migrated to Cloudflare D1 (or another durable database) and tested. This ZIP is suitable for packaging/build validation, not yet a production-ready financial service.

## Payment limitation

Deposit and withdrawal routes currently record requests; they are not connected to a real MTN, Airtel, card, or other payment processor.


Cloudflare Worker entrypoint: `src/app.py` (self-contained Flask app + Worker handler). The local `python app.py` entrypoint remains available.
