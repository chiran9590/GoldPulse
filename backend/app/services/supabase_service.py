from datetime import datetime, timezone

import httpx

from app.config import settings


def get_headers():
    key = settings.supabase_service_role_key

    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates,return=minimal",
    }


def save_daily_state(
    prediction_as_of,
    predictions,
    refresh_status,
    news=None,
):
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError("Supabase credentials are not configured")

    url = (
        f"{settings.supabase_url.rstrip('/')}"
        "/rest/v1/goldpulse_daily_state?on_conflict=id"
    )

    payload = {
        "id": 1,
        "prediction_as_of": prediction_as_of,
        "predictions": predictions,
        "refresh_status": refresh_status,
        "news": news or {},
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }

    response = httpx.post(
        url,
        headers=get_headers(),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()


def get_daily_state():
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError("Supabase credentials are not configured")

    url = (
        f"{settings.supabase_url.rstrip('/')}"
        "/rest/v1/goldpulse_daily_state"
    )

    response = httpx.get(
        url,
        headers=get_headers(),
        params={"id": "eq.1", "select": "*"},
        timeout=30,
    )
    response.raise_for_status()

    rows = response.json()
    return rows[0] if rows else None
