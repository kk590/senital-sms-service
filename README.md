# Senital SMS Service

Lightweight, secure web service that sends emergency SMS alerts (designed for **Senital AI** fall-detection system).

Built with **FastAPI + Twilio**. Ready to deploy on **Render** in a few clicks.

---

## Features

- `POST /send-sms` – send an SMS (protected by API key)
- `GET /health` – health check
- Automatic OpenAPI docs at `/docs`
- Environment-variable based configuration (no secrets in code)

---

## Quick Start (local)

```bash
# 1. Clone
git clone https://github.com/kk590/senital-sms-service.git
cd senital-sms-service

# 2. Create virtualenv & install
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Set env vars
export TWILIO_ACCOUNT_SID=ACxxxxxxxx
export TWILIO_AUTH_TOKEN=your_auth_token
export TWILIO_FROM_NUMBER=+15551234567
export API_KEY=super-secret-key-change-me

# 4. Run
uvicorn main:app --reload --port 8000
```

Test:

```bash
curl -X POST http://localhost:8000/send-sms \
  -H "Content-Type: application/json" \
  -H "X-API-Key: super-secret-key-change-me" \
  -d '{"to": "+919876543210", "message": "Senital Alert: Fall detected. Please check."}'
```

---

## Deploy on Render (recommended)

### 1. Create a new Web Service

1. Go to [Render Dashboard](https://dashboard.render.com/) → **New +** → **Web Service**
2. Connect the GitHub repo: `kk590/senital-sms-service`
3. Settings:

| Setting            | Value                          |
|--------------------|--------------------------------|
| Name               | `senital-sms` (or whatever)    |
| Region             | Closest to your users          |
| Branch             | `main`                         |
| Runtime            | **Python 3**                   |
| Build Command      | `pip install -r requirements.txt` |
| Start Command      | `uvicorn main:app --host 0.0.0.0 --port $PORT` |
| Instance Type      | Free (or Starter)              |

### 2. Environment Variables

In the Render service → **Environment**:

| Key                   | Value                                      |
|-----------------------|--------------------------------------------|
| `TWILIO_ACCOUNT_SID`  | Your Twilio Account SID                    |
| `TWILIO_AUTH_TOKEN`   | Your Twilio Auth Token                     |
| `TWILIO_FROM_NUMBER`  | Your Twilio phone number (E.164)           |
| `API_KEY`             | A long random secret (e.g. `openssl rand -hex 32`) |

### 3. Deploy

Click **Create Web Service**. Render will build and deploy.  
Your service URL will look like: `https://senital-sms.onrender.com`

---

## API Usage

### Send SMS

```http
POST /send-sms
Content-Type: application/json
X-API-Key: <your-api-key>

{
  "to": "+919876543210",
  "message": "🚨 Senital Alert: Possible fall detected at 14:32. Please check immediately."
}
```

**Success response**
```json
{
  "success": true,
  "sid": "SMxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "status": "queued"
}
```

**Error response**
```json
{
  "success": false,
  "error": "Twilio error: ..."
}
```

### Health check

```http
GET /health
→ {"status": "ok", "service": "senital-sms"}
```

---

## Integrating with Senital AI

From your fall-detection backend / edge device, just call the endpoint when a high-confidence fall is detected:

```python
import requests

def send_emergency_sms(phone: str, message: str):
    resp = requests.post(
        "https://YOUR-SERVICE.onrender.com/send-sms",
        headers={
            "Content-Type": "application/json",
            "X-API-Key": "YOUR_API_KEY",
        },
        json={"to": phone, "message": message},
        timeout=10,
    )
    return resp.json()
```

---

## Security Notes

- Never commit Twilio credentials or `API_KEY`.
- Use a strong random `API_KEY`.
- Consider adding rate limiting (e.g. with `slowapi`) for production.
- Twilio trial accounts can only send to verified numbers.

---

## License

MIT – free to use in the Senital project.
