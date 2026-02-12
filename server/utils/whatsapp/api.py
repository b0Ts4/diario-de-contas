from __future__ import annotations

import os
from typing import Optional

import httpx


def send_location_message(
    recipient: str,
    latitude: float,
    longitude: float,
    name: Optional[str] = None,
    address: Optional[str] = None,
) -> None:
    access_token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_number_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    if not access_token or not phone_number_id:
        raise RuntimeError("WHATSAPP_ACCESS_TOKEN/WHATSAPP_PHONE_NUMBER_ID não configurados.")

    url = f"https://graph.facebook.com/v19.0/{phone_number_id}/messages"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}

    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "location",
        "location": {
            "latitude": latitude,
            "longitude": longitude,
        },
    }

    if name:
        payload["location"]["name"] = name
    if address:
        payload["location"]["address"] = address

    with httpx.Client(timeout=30) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
