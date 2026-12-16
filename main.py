"""
Senital SMS Service
-------------------
Simple, secure web service for sending emergency SMS alerts
(e.g. from Senital AI fall detection).

Endpoints:
  GET  /health          - Health check
  POST /send-sms        - Send an SMS (requires X-API-Key header)

Environment variables (set in Render):
  TWILIO_ACCOUNT_SID
  TWILIO_AUTH_TOKEN
  TWILIO_FROM_NUMBER    # E.164 format, e.g. +15551234567
  API_KEY               # Shared secret for authenticating requests
"""

import os
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field
from twilio.rest import Client
from twilio.base.exceptions import TwilioRestException

app = FastAPI(
    title="Senital SMS Service",
    description="Emergency SMS gateway for Senital AI fall detection alerts",
    version="1.0.0",
)


class SMSRequest(BaseModel):
    to: str = Field(..., description="Recipient phone number in E.164 format (e.g. +919876543210)")
    message: str = Field(..., min_length=1, max_length=1600, description="SMS body")
    # Optional: you can add more fields later (priority, template_id, etc.)


class SMSResponse(BaseModel):
    success: bool
    sid: Optional[str] = None
    status: Optional[str] = None
    error: Optional[str] = None


def get_twilio_client() -> Client:
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    if not account_sid or not auth_token:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Twilio credentials not configured",
        )
    return Client(account_sid, auth_token)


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
    return {"status": "ok", "service": "senital-sms"}


@app.post("/send-sms", response_model=SMSResponse)
def send_sms(
    body: SMSRequest,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """
    Send an SMS via Twilio.

    Required header: X-API-Key
    """
    verify_api_key(x_api_key)

    from_number = os.getenv("TWILIO_FROM_NUMBER")
    if not from_number:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="TWILIO_FROM_NUMBER not configured",
        )

    try:
        client = get_twilio_client()
        message = client.messages.create(
            body=body.message,
            from_=from_number,
            to=body.to,
        )
        return SMSResponse(
            success=True,
            sid=message.sid,
            status=message.status,
        )
    except TwilioRestException as e:
        # Don't leak internal Twilio details to the caller
        return SMSResponse(
            success=False,
            error=f"Twilio error: {e.msg} (code {e.code})",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# Optional: root redirect for convenience
@app.get("/")
def root():
    return {
        "service": "Senital SMS Service",
        "docs": "/docs",
        "health": "/health",
    }
