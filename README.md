# leadflow

[![CI](https://github.com/Teixeira1221/leadflow/actions/workflows/ci.yml/badge.svg)](https://github.com/Teixeira1221/leadflow/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green)

**Never miss a lead from your website again.**
leadflow receives your contact form, saves every lead in a database, alerts your team on Telegram, Discord or email within seconds, and sends the customer an automatic reply.

```
Website form ──► leadflow ──► SQLite (every lead saved first)
                    ├──► Telegram / Discord / Slack / Zapier   "🆕 New lead #42 – Ana Silva"
                    ├──► Team inbox (Reply-To = customer)
                    └──► Auto-reply to the customer (PT or EN)
```

## Why a business needs it

Many small businesses (hotels, local accommodation, clinics, agencies, shops) get website messages in an inbox that nobody checks on weekends. A customer who waits a day often books somewhere else. leadflow makes sure that:

- **The team knows within seconds**, on the phone they already use.
- **The customer gets an answer immediately**, even at 2 a.m.
- **No lead is ever lost**: it is saved before any alert is sent, so a failed email or chat alert never drops it.
- **Leads are tracked** (new → contacted → won / lost) and exported to Excel at any time.

## Features

- Works with **any website** (WordPress, Wix, static HTML, React): a plain HTML form or a `fetch()` call.
- **Validation** of name, email, phone and message, with clear errors per field.
- **Spam protection**: hidden honeypot field, per-IP rate limit and an allowed-origins list (CORS).
- **Duplicate protection**: a double click or page refresh does not create two leads.
- Alerts on **Telegram, Discord, any webhook (Slack, n8n, Make, Zapier) and email**.
- **Auto-reply** in Portuguese or English. The team email has `Reply-To` set to the customer, so the team answers with one click.
- Works **with or without JavaScript**: without it, the visitor is redirected to your thank-you page.
- CLI to list leads, change their status and **export to CSV** (opens correctly in Excel, accents included).
- Tested with pytest and checked on GitHub Actions for Python 3.10, 3.12 and 3.13.

## Quick start

```bash
git clone https://github.com/Teixeira1221/leadflow.git
cd leadflow
pip install -r requirements.txt

cp .env.example .env          # add your business name, alerts and SMTP
export $(grep -v '^#' .env | xargs)
python -m leadflow serve      # http://127.0.0.1:8000
```

Send a test lead:

```bash
curl -X POST http://127.0.0.1:8000/lead \
  -H "Content-Type: application/json" \
  -d '{"name":"Ana Silva","email":"ana@example.pt","message":"Do you have a room for 2 in July?"}'
# {"id":1,"ok":true}
```

Manage leads:

```bash
python -m leadflow list                 # recent leads
python -m leadflow list --status new    # only the ones nobody answered yet
python -m leadflow status 1 contacted   # new → contacted → won / lost
python -m leadflow export leads.csv     # open in Excel or Google Sheets
```

## Add it to a website

Copy [`examples/contact-form.html`](examples/contact-form.html) and change the `action` URL. The form works as a normal HTML form, and the small script sends it without leaving the page.

## API

`POST /lead` takes JSON or form data:

| Field | Required | Notes |
|---|---|---|
| `name` | yes | 2–120 characters |
| `email` | yes | valid email |
| `message` | yes | 5–5000 characters |
| `phone` | no | digits, spaces, `+ ( ) - .` |
| `company` | no | |
| `source` | no | page or campaign; defaults to the `Referer` header |
| `website` | — | honeypot: must stay empty |

Responses: `200 {"ok": true, "id": 1}`, `400 {"ok": false, "errors": {...}}`, `403` (origin not allowed), `429` (too many messages).

`GET /health` returns `{"ok": true}` for uptime monitors.

## Configuration

All settings are environment variables. See [`.env.example`](.env.example).

| Variable | Default | Purpose |
|---|---|---|
| `BUSINESS_NAME` | `Our team` | Used in the auto-reply |
| `AUTO_REPLY_LANG` | `en` | `pt` or `en` |
| `AUTO_REPLY` | `true` | Send the automatic reply to the customer |
| `ALLOWED_ORIGINS` | any | Comma-separated websites allowed to post |
| `THANK_YOU_URL` | — | Redirect after a non-JavaScript form post |
| `RATE_LIMIT_PER_HOUR` | `5` | Messages per IP per hour |
| `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` | — | Telegram alerts |
| `DISCORD_WEBHOOK_URL` | — | Discord alerts |
| `WEBHOOK_URL` | — | Any webhook that accepts `{"text": "..."}` |
| `NOTIFY_EMAILS` | — | Team inbox(es), comma-separated |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | — | Email sending (Gmail: use an App Password) |
| `LEADFLOW_DB` | `leads.db` | SQLite file |

## Deploy

leadflow is a small Flask app. Run it with gunicorn on any VPS or on Render, Railway or Fly.io:

```bash
gunicorn -w 2 -b 0.0.0.0:8000 wsgi:app
```

Put it behind HTTPS (Caddy or the platform's own) and keep the SQLite file on a persistent disk. The rate limiter is kept in memory, which is right for a single small server.

## Project structure

```
leadflow/
  app.py       HTTP API: validation, spam protection, CORS
  storage.py   SQLite storage, status, CSV export
  notify.py    Telegram / Discord / webhook / email alerts and auto-reply
  config.py    settings from environment variables
  cli.py       serve, list, status, export
tests/         pytest suite
examples/      ready-to-use contact form
```

## Development

```bash
pip install -r requirements-dev.txt
ruff check .
pytest -v
```

## License

MIT © Gabriel Teixeira
