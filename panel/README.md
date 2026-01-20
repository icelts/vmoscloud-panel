# VMOS Cloud Panel

A lightweight web panel to run multiple VMOS devices in parallel, manage processes, and view live logs.

## Quick start

```bash
cd panel
python -m venv .venv
. .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open http://localhost:5050

Default login: `admin` / `admin`

## Configure

Data files live in `panel/data/`:

- `config.json` - runtime settings, login credentials, and default env values
- `devices.json` - device list and per-device env overrides
- `logs/` - per-device log files

Set global defaults in the Settings page. These are merged into every device env. Per-device env overrides are edited in the device page.

## Device env examples

```json
{
  "VMOS_PAD_CODE": "ACP2508036D6TKHV",
  "VMOS_PROXY_HOST": "ip.mproxy.vn",
  "VMOS_PROXY_PORT": "12261",
  "VMOS_PROXY_ACCOUNT": "cashbag",
  "VMOS_PROXY_PASSWORD": "W0oGqAOWG8YHkH1",
  "VMOS_PROXY_METHOD": "smart_ip",
  "VMOS_LANGUAGE": "en",
  "VMOS_LANGUAGE_COUNTRY": "US"
}
```

## Notes

- Each device runs as a separate process for clean isolation and log separation.
- The panel merges `config.json` defaults + device env overrides and then starts `vmos_cloud_client.py`.
- Use the Settings page to update the Python path, working directory, or script path if needed.
- The panel now runs on FastAPI (via `uvicorn`) when you start `python app.py`.

## Email API

All email endpoints require `X-Api-Token` header (from Settings > Email API).

### Get email

```bash
curl -X POST http://127.0.0.1:5050/api/email/next \
  -H "X-Api-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"provider":"auto"}'
```

### Get activation link

```bash
curl -X POST http://127.0.0.1:5050/api/email/activate \
  -H "X-Api-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"YourPass123","timeout_s":180}'
```

### Update account status / token / 2FA

```bash
curl -X POST http://127.0.0.1:5050/api/account/status \
  -H "X-Api-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","status":"activated"}'

curl -X POST http://127.0.0.1:5050/api/account/token \
  -H "X-Api-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","token":"TOKEN_VALUE"}'

curl -X POST http://127.0.0.1:5050/api/account/2fa \
  -H "X-Api-Token: YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","twofa_secret":"SECRET"}'
```

## Email DB (MySQL)

In Settings > Email API, switch DB Engine to `mysql` and fill host/user/password/database.

To migrate existing SQLite data to MySQL:

```bash
python panel/migrate_email_db.py
```
