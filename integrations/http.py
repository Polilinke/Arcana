"""Shared HTTP helpers for first-party integrations."""
from __future__ import annotations
import httpx

USER_AGENT = "ArcanaDesktop/0.1 (official integrations)"

def get_json(url: str, *, params: dict | None = None, headers: dict | None = None,
             timeout: float = 12.0) -> dict:
    try:
        response = httpx.get(url, params=params, headers={"User-Agent": USER_AGENT, **(headers or {})},
                             timeout=timeout, follow_redirects=True)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Provider returned an unexpected response.")
        return data
    except httpx.TimeoutException as exc:
        raise RuntimeError("The service took too long to respond. Try again.") from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status == 401: message = "The connected account or credential was rejected."
        elif status == 403: message = "The account does not have permission for this action."
        elif status == 404: message = "The requested item was not found."
        elif status == 429: message = "The service rate limit was reached. Try again later."
        else: message = f"The service returned HTTP {status}."
        raise RuntimeError(message) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise RuntimeError("The service is temporarily unavailable or returned invalid data.") from exc
