"""Safaricom Daraja STK Push client."""

from __future__ import annotations

import base64
import json
from datetime import datetime
from decimal import Decimal
from urllib import error, parse, request

from django.conf import settings


class MpesaError(Exception):
    pass


def mpesa_configured() -> bool:
    return bool(
        settings.MPESA_CONSUMER_KEY
        and settings.MPESA_CONSUMER_SECRET
        and settings.MPESA_SHORTCODE
        and settings.MPESA_PASSKEY
        and settings.MPESA_CALLBACK_URL
    )


def _base_url() -> str:
    if settings.MPESA_ENVIRONMENT == "production":
        return "https://api.safaricom.co.ke"
    return "https://sandbox.safaricom.co.ke"


def _http_json(method: str, url: str, payload: dict | None = None, headers: dict | None = None) -> dict:
    data = None
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            return json.loads(body) if body else {}
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise MpesaError(f"Daraja HTTP {exc.code}: {detail}") from exc
    except error.URLError as exc:
        raise MpesaError(f"Daraja connection error: {exc.reason}") from exc


def get_access_token() -> str:
    if not mpesa_configured():
        raise MpesaError("M-Pesa is not configured. Set MPESA_* in .env.")
    credentials = base64.b64encode(
        f"{settings.MPESA_CONSUMER_KEY}:{settings.MPESA_CONSUMER_SECRET}".encode("utf-8")
    ).decode("utf-8")
    url = f"{_base_url()}/oauth/v1/generate?{parse.urlencode({'grant_type': 'client_credentials'})}"
    data = _http_json("GET", url, headers={"Authorization": f"Basic {credentials}"})
    token = data.get("access_token")
    if not token:
        raise MpesaError("Failed to obtain Daraja access token")
    return token


def normalize_phone(phone: str) -> str:
    digits = "".join(ch for ch in phone if ch.isdigit())
    if digits.startswith("0") and len(digits) == 10:
        digits = "254" + digits[1:]
    if digits.startswith("7") and len(digits) == 9:
        digits = "254" + digits
    if not (digits.startswith("254") and len(digits) == 12):
        raise MpesaError("Phone must be a Kenyan mobile number (e.g. 2547XXXXXXXX)")
    return digits


def stk_password_and_timestamp() -> tuple[str, str]:
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    raw = f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}"
    password = base64.b64encode(raw.encode("utf-8")).decode("utf-8")
    return password, timestamp


def initiate_stk_push(*, phone: str, amount: Decimal, account_reference: str, description: str) -> dict:
    token = get_access_token()
    password, timestamp = stk_password_and_timestamp()
    payload = {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": settings.MPESA_TRANSACTION_TYPE,
        "Amount": int(amount),  # Daraja expects whole shillings for STK
        "PartyA": phone,
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": phone,
        "CallBackURL": settings.MPESA_CALLBACK_URL,
        "AccountReference": account_reference[:12],
        "TransactionDesc": description[:13],
    }
    url = f"{_base_url()}/mpesa/stkpush/v1/processrequest"
    data = _http_json(
        "POST",
        url,
        payload=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    if data.get("ResponseCode") not in ("0", 0):
        raise MpesaError(data.get("ResponseDescription") or data.get("errorMessage") or "STK push failed")
    return data
