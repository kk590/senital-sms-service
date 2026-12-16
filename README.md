# Senital SMS Service

Open-source emergency SMS gateway for **Senital AI** fall detection.

Uses **[textbee](https://github.com/textbee/textbee)** — a fully open-source Android SMS gateway.  
Your own phone + SIM sends the messages. **No Twilio. No per-message fees.**

---

## How it works

```
Senital AI  →  This service (Render)  →  textbee API  →  Your Android phone  →  SMS
```

1. You install the free textbee Android app on any phone with a SIM.
2. This thin FastAPI service (deployed on Render) receives authenticated requests from Senital AI.
3. It forwards the message to textbee, which pushes it to your phone.
4. Your phone sends the real SMS over the carrier network.

---

## Features

- `POST /send-sms` – send an SMS (protected by API key)
- `GET /health` – health check
- Automatic OpenAPI docs at `/docs`
- Works with hosted textbee **or** self-hosted textbee
- Zero commercial SMS provider dependency

---

## 1. Set up textbee (one-time)

1. Create a free account at [textbee.dev](https://textbee.dev)
2. Download the Android app from [textbee.dev/download](https://textbee.dev/download)
3. Open the app → **Sign in with textbee** and connect the phone
4. Grant SMS permissions
5. In the dashboard → **Generate API Key** → copy it

(You can also fully self-host textbee with Docker — see their [GitHub](https://github.com/textbee/textbee).)

---

## 2. Deploy this service on Render

1. Go to [Render Dashboard](https://dashboard.render.com/) → **New +** → **Web Service**
2. Connect the repo: `kk590/senital-sms-service`
3. Settings:

| Setting         | Value                                              |
|-----------------|----------------------------------------------------|
| Runtime         | Python 3                                           |
| Build Command   | `pip install -r requirements.txt`                  |
| Start Command   | `uvicorn main:app --host 0.0.0.0 --port $PORT`     |
| Instance Type   | Free                                               |

4. Environment Variables:

| Key                | Value                                                                 |
|--------------------|-----------------------------------------------------------------------|
| `TEXTBEE_API_KEY`  | The API key you generated in the textbee dashboard                    |
| `API_KEY`          | A long random secret that protects *this* service (e.g. `openssl rand -hex 32`) |
| `TEXTBEE_BASE_URL` | *(optional)* Only if you self-host textbee. Default: `https://api.textbee.dev/api/v1` |

5. Deploy.

---

## 3. API Usage

### Send SMS

```http
POST /send-sms
Content-Type: application/json
X-API-Key: <your-API_KEY>

{
  "to": "+919876543210",
  "message": "🚨 Senital Alert: Possible fall detected. Please check immediately."
}
```

**Success**
```json
{
  "success": true,
  "batch_id": "66b1f2c3a4d5e6f7a8b9c0d2",
  "status": "queued"
}
```

**Error**
```json
{
  "success": false,
  "error": "textbee error (400): ..."
}
```

### Health check

```http
GET /health
→ {"status": "ok", "service": "senital-sms", "backend": "textbee"}
```

---

## Integrating with Senital AI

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
        timeout=15,
    )
    return resp.json()
```

---

## Local development

```bash
git clone https://github.com/kk590/senital-sms-service.git
cd senital-sms-service
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export TEXTBEE_API_KEY=your_textbee_key
export API_KEY=super-secret-key-change-me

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

## Why textbee?

|                    | textbee                          | Twilio              |
|--------------------|----------------------------------|---------------------|
| Cost per SMS       | Your carrier plan (often free)   | Per-message fee     |
| Sender number      | Your own real SIM                | Rented number       |
| Open source        | Yes (AGPLv3)                     | No                  |
| Self-hostable      | Yes                              | No                  |
| Setup time         | ~3 minutes                       | Account + compliance |

---

## License

MIT – free to use in the Senital project.
