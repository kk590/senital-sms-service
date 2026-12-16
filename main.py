"""
Senital SMS Service
-------------------
Open-source emergency SMS gateway for Senital AI fall detection.

Uses textbee (https://github.com/textbee/textbee) — an open-source
Android SMS gateway. Your own phone + SIM sends the messages.
No Twilio, no per-message fees.

Endpoints:
  GET  /health          - Health check
  POST /send-sms        - Send an SMS (requires X-API-Key header)

Environment variables (set in Render):
  TEXTBEE_API_KEY       - API key from textbee dashboard
  TEXTBEE_BASE_URL      - Optional. Default: https://api.textbee.dev/api/v1
                          (change this if you self-host textbee)
  API_KEY               - Shared secret that protects *this* service
"""

import os
from typing import Optional

import httpx
from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field

app = FastAPI(
    title="Senital SMS Service",
    description="Open-source emergency SMS gateway for Senital AI (powered by textbee)",
    version="2.0.0",
)


class SMSRequest(BaseModel):
    to: str = Field(..., description="Recipient phone number in E.164 format (e.g. +919876543210)")
    message: str = Field(..., min_length=1, max_length=1600, description="SMS body")


class SMSResponse(BaseModel):
    success: bool
    batch_id: Optional[str] = None
    status: Optional[str] = None
    error: Optional[str] = None


def verify_api_key(x_api_key: Optional[str] = Header(None)) -> None:
    expected = os.getenv("API_KEY")
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API_KEY not configured on server",
        )
    if not x_api_key or x_api_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


@app.get("/health")
def health():
    """Simple health check for Render / uptime monitors."""
    return {"status": "ok", "service": "senital-sms", "backend": "textbee"}


@app.post("/send-sms", response_model=SMSResponse)
async def send_sms(
    body: SMSRequest,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """
    Send an SMS via textbee (open-source Android SMS gateway).

    Required header: X-API-Key
    """
    verify_api_key(x_api_key)

    textbee_key = os.getenv("TEXTBEE_API_KEY")
    if not textbee_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="TEXTBEE_API_KEY not configured",
        )

    base_url = os.getenv("TEXTBEE_BASE_URL", "https://api.textbee.dev/api/v1").rstrip("/")
    url = f"{base_url}/gateway/send-sms"

    payload = {
        "recipients": [body.to],
        "message": body.message,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={
                    "x-api-key": textbee_key,
                    "Content-Type": "application/json",
                },
            )

        if resp.status_code == 200:
            data = resp.json().get("data", {})
            return SMSResponse(
                success=True,
                batch_id=data.get("smsBatchId"),
                status="queued",
            )

        # textbee returned an error
        try:
            err_body = resp.json()
            error_msg = err_body.get("message") or err_body.get("error") or resp.text
        except Exception:
            error_msg = resp.text or f"HTTP {resp.status_code}"

        return SMSResponse(
            success=False,
            error=f"textbee error ({resp.status_code}): {error_msg}",
        )

    except httpx.TimeoutException:
        return SMSResponse(success=False, error="Timeout talking to textbee")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


@app.get("/")
def root():
    return {
        "service": "Senital SMS Service",
        "backend": "textbee (open-source)",
        "docs": "/docs",
        "health": "/health",
    }
