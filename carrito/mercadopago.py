from decimal import Decimal
import requests
from django.conf import settings


MP_API_BASE = "https://api.mercadopago.com"


def _headers():
    return {
        "Authorization": f"Bearer {settings.MP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


def crear_preferencia_checkout(
    *,
    items_payload: list[dict],
    payer_email: str,
    external_reference: str,
    success_url: str,
    failure_url: str,
    pending_url: str,
) -> dict:
    """
    Crea una preferencia de Checkout Pro en Mercado Pago.
    items_payload: lista de dicts con title, quantity, unit_price (float/str) y currency_id.
    """
    if not settings.MP_ACCESS_TOKEN:
        raise ValueError("Falta configurar MP_ACCESS_TOKEN en el entorno.")

    payload = {
        "items": items_payload,
        "payer": {
            "email": payer_email or "comprador.prueba@testuser.com",
        },
        "external_reference": external_reference,
        "back_urls": {
            "success": success_url,
            "failure": failure_url,
            "pending": pending_url,
        },
        "auto_return": "approved",
    }

    response = requests.post(
        f"{MP_API_BASE}/checkout/preferences",
        json=payload,
        headers=_headers(),
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def obtener_pago(payment_id: str) -> dict:
    """Consulta los detalles de un pago en la API de Mercado Pago."""
    if not settings.MP_ACCESS_TOKEN:
        raise ValueError("Falta configurar MP_ACCESS_TOKEN en el entorno.")

    response = requests.get(
        f"{MP_API_BASE}/v1/payments/{payment_id}",
        headers=_headers(),
        timeout=15,
    )
    response.raise_for_status()
    return response.json()