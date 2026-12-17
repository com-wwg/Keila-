# Fresh KEILA AI platform

Fresh Flask + SQLite platform using the black/blue dotted visual design and six-item bottom navigation shown in the supplied screenshots.

## Run in Termux

```bash
cd ~/keila700_fresh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Admin

Create an admin from the same project by setting credentials and visiting `/admin/create` once:

```bash
export ADMIN_PHONE='your-admin-phone'
export ADMIN_PASSWORD='your-admin-password'
```

Then open `/admin/create` while the server is running.

## Notes

- Registration, login, referral capture, salary/reward claims, settings, gift codes, raffle eligibility, AI purchases, deposits, withdrawals, support and admin transaction approval are implemented.
- Deposit/withdrawal pages record requests; they do not connect to MTN/Airtel/payment processors until a real provider is configured.
- AI income shown in the account is calculated from purchased machine records; no external mining hardware or blockchain connection is assumed.
- No external fonts, analytics, or remote UI libraries are used, so the interface does not wait for third-party assets to render.


## Cloudflare Workers deployment

This repository includes a Python Workers entry point (`src/worker.py`), Wrangler
configuration (`wrangler.jsonc`), and Python Workers dependencies (`pyproject.toml`).
Use Cloudflare **Workers**, not a Pages static-site build.

Local Python development remains available with `python app.py` (after installing
`requirements.txt`). Cloudflare Python Workers development/deployment uses:

```bash
uv run --group dev pywrangler dev
uv run --group dev pywrangler deploy
```

**Important database limitation:** the current application still uses a local SQLite
file (`codex700.db`) throughout its routes and initializes it at import time.
A local SQLite file inside a Worker is not durable shared production storage.
Do not use this deployment for live accounts, balances, deposits, withdrawals, or
other financial records until the database layer is migrated to Cloudflare D1 (or
another durable database) and the existing SQLite data is migrated. The Worker
configuration fixes the current Wrangler static-directory detection error; it
does not by itself complete that database migration.


### Cloudflare Workers Builds settings (required)

Set the Cloudflare Workers Builds deploy/build command to:

```bash
pip install uv && uv run --group dev pywrangler deploy
```

Do not use `npx wrangler deploy` for this Python Worker: it does not bundle the
Python Workers SDK from this project's `pyproject.toml`. The Worker name in
`wrangler.jsonc` is `uganda` to match the current Cloudflare CI project name.
If you rename the Worker in Cloudflare, update that value to the same name.
