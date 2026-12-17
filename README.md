# Shared SMS Gateway

A **common open-source SMS web service** that any of your SaaS products can use.

Built for multiple products (Senital, Measulor, ScopePilot, etc.) sharing one SMS backend.

**Backend:** [textbee](https://github.com/textbee/textbee) (open-source Android SMS gateway)  
**No Twilio. No per-message commercial fees.** Your own phone + SIM does the sending.

---

## Architecture

```
┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│  Senital    │   │  Measulor   │   │ ScopePilot  │  ...any SaaS
└──────┬──────┘   └──────┬──────┘   └──────┬──────┘
       │                 │                 │
       │   X-API-Key (product-specific)    │
       └─────────────────┼─────────────────┘
                         ▼
              ┌─────────────────────┐
              │  Shared SMS Gateway │  ← this service (Render)
              │  /v1/sms/send       │
              └──────────┬──────────┘
                         ▼
              ┌─────────────────────┐
              │      textbee        │
              │  (Android phone)    │
              └─────────────────────┘
```

Each product gets its **own API key**. The gateway knows which product sent the message and logs it.

---

## Quick setup

### 1. textbee (one-time)

1. Create account at [textbee.dev](https://textbee.dev)
2. Install the Android app → connect a phone with SIM
3. Generate an API key in the dashboard

### 2. Deploy this service on Render

1. **New → Web Service** → connect `kk590/senital-sms-service`
2. Runtime: **Python 3**
3. Build: `pip install -r requirements.txt`
4. Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`

### 3. Environment variables

| Key | Required | Description |
|-----|----------|-------------|
| `TEXTBEE_API_KEY` | Yes | API key from textbee dashboard |
| `PRODUCTS` | Yes | JSON map of your products (see below) |
| `TEXTBEE_BASE_URL` | No | Default `https://api.textbee.dev/api/v1` (change if self-hosting) |
| `ADMIN_KEY` | No | Protects `GET /products` |

#### `PRODUCTS` format

```json
{
  "senital": {
    "api_key": "sk_senital_a1b2c3d4e5f6",
    "name": "Senital AI"
  },
  "measulor": {
    "api_key": "sk_measulor_x9y8z7w6v5",
    "name": "Measulor"
  },
  "scopepilot": {
    "api_key": "sk_scope_p0o9i8u7",
    "name": "ScopePilot AI"
  }
}
```

Generate strong keys, e.g.:

```bash
openssl rand -hex 24   # → use as sk_<product>_<hex>
```

On Render, put the entire JSON as the value of the `PRODUCTS` env var (single line is fine).

---

## API

### Send SMS

```http
POST /v1/sms/send
Content-Type: application/json
X-API-Key: sk_senital_a1b2c3d4e5f6

{
  "to": "+919876543210",
  "message": "🚨 Fall detected. Please check immediately.",
  "reference": "fall-event-abc123"   // optional, for your own tracking
}
```

**Success**
```json
{
  "success": true,
  "product": "senital",
  "batch_id": "66b1f2c3a4d5e6f7a8b9c0d2",
  "status": "queued"
}
```

**Error**
```json
{
  "success": false,
  "product": "senital",
  "error": "textbee error (400): ..."
}
```

### Health

```http
GET /health
```

### List products (optional)

```http
GET /products
X-Admin-Key: <ADMIN_KEY>
```

---

## Using it from any SaaS product

```python
import requests

SMS_GATEWAY_URL = "https://your-sms-gateway.onrender.com"
PRODUCT_API_KEY = "sk_senital_a1b2c3d4e5f6"   # different key per product

def send_sms(to: str, message: str, reference: str | None = None):
    payload = {"to": to, "message": message}
    if reference:
        payload["reference"] = reference

    resp = requests.post(
        f"{SMS_GATEWAY_URL}/v1/sms/send",
        headers={
            "Content-Type": "application/json",
            "X-API-Key": PRODUCT_API_KEY,
        },
        json=payload,
        timeout=15,
    )
    return resp.json()
```

Each product only needs:
- The shared gateway URL
- Its own `X-API-Key`

---

## Adding a new product later

1. Generate a new key: `openssl rand -hex 24`
2. Add an entry to the `PRODUCTS` JSON env var on Render
3. Redeploy / restart the service
4. Give that key to the new product’s backend

No code change required.

---

## Local development

```bash
git clone https://github.com/kk590/senital-sms-service.git
cd senital-sms-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export TEXTBEE_API_KEY=your_textbee_key
export PRODUCTS='{"senital":{"api_key":"sk_test_123","name":"Senital AI"}}'

uvicorn main:app --reload --port 8000
```

```bash
curl -X POST http://localhost:8000/v1/sms/send \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sk_test_123" \
  -d '{"to":"+919876543210","message":"Test from shared gateway"}'
```

---

## Why this design?

| Goal | How it’s solved |
|------|-----------------|
| One SMS backend for all products | Single Render service |
| Isolate products | Separate API keys per product |
| Know who sent what | Product slug logged + returned |
| Add products without code changes | Just update `PRODUCTS` env |
| Stay open-source / cheap | textbee + your own SIM |
| No vendor lock-in | Can self-host textbee anytime |

---

## License

MIT
