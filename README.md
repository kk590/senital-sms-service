# Shared SMS Gateway

A **common open-source SMS web service** that any of your SaaS products can use.

Built for multiple products (Senital, Measulor, ScopePilot, etc.) sharing one SMS backend.

**Backend:** [textbee](https://github.com/textbee/textbee) (open-source Android SMS gateway)  
**No Twilio. No per-message commercial fees.** Your own phone + SIM does the sending.

**Deploy on:** [Vercel](#deploy-on-vercel) (recommended) · [Render](#deploy-on-render)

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
              │  Shared SMS Gateway │  ← this service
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

## Deploy on Vercel

Vercel auto-detects the FastAPI `app` in `main.py`.

### One-click / Git

1. Go to [vercel.com/new](https://vercel.com/new)
2. Import `kk590/senital-sms-service`
3. Framework preset: leave as detected (or **Other**)
4. Add environment variables (see below)
5. Deploy

### CLI

```bash
npm i -g vercel
vercel link
vercel env add TEXTBEE_API_KEY
vercel env add PRODUCTS
# optional:
# vercel env add TEXTBEE_BASE_URL
# vercel env add ADMIN_KEY
vercel --prod
```

### Environment variables (Vercel → Project → Settings → Environment Variables)

| Key | Required | Description |
|-----|----------|-------------|
| `TEXTBEE_API_KEY` | Yes | API key from [textbee dashboard](https://textbee.dev) |
| `PRODUCTS` | Yes | JSON map of products (see format below) |
| `TEXTBEE_BASE_URL` | No | Default `https://api.textbee.dev/api/v1` |
| `ADMIN_KEY` | No | Protects `GET /products` |

#### `PRODUCTS` format (paste as one line in Vercel)

```json
{"senital":{"api_key":"sk_senital_xxx","name":"Senital AI"},"measulor":{"api_key":"sk_measulor_xxx","name":"Measulor"}}
```

Generate keys:

```bash
openssl rand -hex 24
```

After deploy, your base URL looks like:

`https://senital-sms-service.vercel.app`

Test:

```bash
curl https://YOUR-APP.vercel.app/health

curl -X POST https://YOUR-APP.vercel.app/v1/sms/send \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sk_measulor_xxx" \
  -d '{"to":"+919876543210","message":"Measulor OTP test"}'
```

---

## Deploy on Render

1. **New → Web Service** → connect this repo
2. Runtime: **Python 3**
3. Build: `pip install -r requirements.txt`
4. Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Set the same env vars as above (`TEXTBEE_API_KEY`, `PRODUCTS`, …)

Or use the included `render.yaml` Blueprint.

---

## textbee setup (one-time)

1. Create account at [textbee.dev](https://textbee.dev)
2. Install the Android app → connect a phone with SIM
3. Generate an API key → put it in `TEXTBEE_API_KEY`

(You can self-host textbee later; then set `TEXTBEE_BASE_URL`.)

---

## API

### Send SMS

```http
POST /v1/sms/send
Content-Type: application/json
X-API-Key: sk_measulor_xxx

{
  "to": "+919876543210",
  "message": "Your login code is 482913",
  "reference": "otp-abc" 
}
```

**Success**
```json
{
  "success": true,
  "product": "measulor",
  "batch_id": "66b1f2c3…",
  "status": "queued"
}
```

### Health

```http
GET /health
```

### List products

```http
GET /products
X-Admin-Key: <ADMIN_KEY>
```

Interactive docs: `/docs`

---

## Using from Measulor (phone OTP)

On Measulor set:

```bash
SMS_PROVIDER=shared
SMS_GATEWAY_URL=https://YOUR-APP.vercel.app
SMS_GATEWAY_API_KEY=sk_measulor_xxx
OTP_DEV_RETURN_CODE=false
```

---

## Using from any SaaS product

```python
import requests

resp = requests.post(
    "https://YOUR-APP.vercel.app/v1/sms/send",
    headers={
        "Content-Type": "application/json",
        "X-API-Key": "sk_your_product_xxx",
    },
    json={
        "to": "+919876543210",
        "message": "Hello from my SaaS",
        "reference": "optional-id",
    },
    timeout=15,
)
print(resp.json())
```

---

## Adding a new product

1. Generate a key: `openssl rand -hex 24`
2. Add it to the `PRODUCTS` JSON env on Vercel/Render
3. Redeploy / restart
4. Give that key to the product’s backend

No code change required.

---

## Local development

```bash
git clone https://github.com/kk590/senital-sms-service.git
cd senital-sms-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export TEXTBEE_API_KEY=your_textbee_key
export PRODUCTS='{"measulor":{"api_key":"sk_test_123","name":"Measulor"}}'

# Option A: uvicorn
uvicorn main:app --reload --port 8000

# Option B: Vercel local
# vercel dev
```

```bash
curl -X POST http://localhost:8000/v1/sms/send \
  -H "Content-Type: application/json" \
  -H "X-API-Key: sk_test_123" \
  -d '{"to":"+919876543210","message":"Test"}'
```

---

## License

MIT
