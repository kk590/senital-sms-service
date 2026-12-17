"""
Shared SMS Gateway Service
--------------------------
A common, open-source SMS web service that any of your SaaS products can use.

Backend: textbee (https://github.com/textbee/textbee) — Android phone + SIM.
No Twilio, no per-message commercial fees.

Designed for multiple products (Senital, Measulor, ScopePilot, etc.).

Endpoints:
  GET  /health              - Health check
  GET  /products            - List registered products (admin)
  POST /v1/sms/send         - Send SMS (authenticated by product API key)

Auth model:
  Each SaaS product gets its own API key.
  Keys are defined in the PRODUCTS env var (JSON).

Example PRODUCTS env:
  {
    "senital":  {"api_key": "sk_senital_xxx",  "name": "Senital AI"},
    "measulor": {"api_key": "sk_measulor_xxx", "name": "Measulor"},
    "scopepilot": {"api_key": "sk_scope_xxx", "name": "ScopePilot AI"}
  }

Other env vars:
  TEXTBEE_API_KEY     - textbee API key
  TEXTBEE_BASE_URL    - optional, default https://api.textbee.dev/api/v1
  ADMIN_KEY           - optional, protects /products endpoint
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("sms-gateway")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Shared SMS Gateway",
    description="Common open-source SMS service for multiple SaaS products (powered by textbee)",
    version="3.0.0",
)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class SMSRequest(BaseModel):
    to: str = Field(..., description="Recipient in E.164 format, e.g. +919876543210")
    message: str = Field(..., min_length=1, max_length=1600, description="SMS body")
    # Optional metadata for your own tracking
    reference: Optional[str] = Field(None, description="Your internal reference / event id")


class SMSResponse(BaseModel):
    success: bool
    product: Optional[str] = None
    batch_id: Optional[str] = None
    status: Optional[str] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Product registry (loaded from env)
# ---------------------------------------------------------------------------
def load_products() -> Dict[str, Dict[str, str]]:
    """
    PRODUCTS env must be a JSON object:
    {
      "product_slug": {"api_key": "...", "name": "Display Name"},
      ...
    }
    """
    raw = os.getenv("PRODUCTS", "{}").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError("PRODUCTS must be a JSON object")
        return data
    except Exception as e:
        log.error("Failed to parse PRODUCTS env: %s", e)
        return {}


def resolve_product(api_key: Optional[str]) -> tuple[str, Dict[str, str]]:
    """
    Look up the product by its API key.
    Returns (product_slug, product_config).
    """
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header",
        )

    products = load_products()
    if not products:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="No products configured (PRODUCTS env is empty)",
        )

    for slug, cfg in products.items():
        if cfg.get("api_key") == api_key:
            return slug, cfg

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid API key",
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health")
def health():
    products = load_products()
    return {
        "status": "ok",
        "service": "shared-sms-gateway",
        "backend": "textbee",
        "products_registered": len(products),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/products")
def list_products(x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key")):
    """
    List registered products (names + slugs only, no keys).
    Protected by ADMIN_KEY if set.
    """
    admin = os.getenv("ADMIN_KEY")
    if admin and x_admin_key != admin:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    products = load_products()
    return {
        "products": [
            {"slug": slug, "name": cfg.get("name", slug)}
            for slug, cfg in products.items()
        ]
    }


@app.post("/v1/sms/send", response_model=SMSResponse)
async def send_sms(
    body: SMSRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    """
    Send an SMS on behalf of a registered product.

    Auth: X-API-Key header (product-specific key from PRODUCTS env)
    """
    product_slug, product_cfg = resolve_product(x_api_key)
    product_name = product_cfg.get("name", product_slug)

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

    log.info(
        "SMS request product=%s to=%s ref=%s",
        product_slug,
        body.to,
        body.reference or "-",
    )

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
            batch_id = data.get("smsBatchId")
            log.info(
                "SMS queued product=%s batch_id=%s",
                product_slug,
                batch_id,
            )
            return SMSResponse(
                success=True,
                product=product_slug,
                batch_id=batch_id,
                status="queued",
            )

        try:
            err_body = resp.json()
            error_msg = err_body.get("message") or err_body.get("error") or resp.text
        except Exception:
            error_msg = resp.text or f"HTTP {resp.status_code}"

        log.warning(
            "SMS failed product=%s status=%s error=%s",
            product_slug,
            resp.status_code,
            error_msg,
        )
        return SMSResponse(
            success=False,
            product=product_slug,
            error=f"textbee error ({resp.status_code}): {error_msg}",
        )

    except httpx.TimeoutException:
        log.error("Timeout product=%s", product_slug)
        return SMSResponse(success=False, product=product_slug, error="Timeout talking to textbee")
    except Exception as e:
        log.exception("Unexpected error product=%s", product_slug)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )


# Keep old path for backward compatibility (maps to same handler)
@app.post("/send-sms", response_model=SMSResponse, include_in_schema=False)
async def send_sms_legacy(
    body: SMSRequest,
    request: Request,
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
):
    return await send_sms(body, request, x_api_key)


@app.get("/")
def root():
    return {
        "service": "Shared SMS Gateway",
        "version": "3.0.0",
        "backend": "textbee (open-source)",
        "docs": "/docs",
        "health": "/health",
        "send": "POST /v1/sms/send",
    }
