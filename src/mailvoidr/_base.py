from __future__ import annotations

import json
import os
import random
from typing import Any, Dict, Mapping, Optional, Tuple

import httpx

from ._errors import MailvoidrError
from ._version import VERSION

DEFAULT_BASE_URL = "https://api.mailvoidr.com/api/v1"
DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2


class BaseClient:
    """Settings and request/response handling shared by the sync and async clients."""

    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: float,
        max_retries: int,
    ) -> None:
        api_key = api_key or os.environ.get("MAILVOIDR_API_KEY")
        if not api_key:
            raise MailvoidrError(
                'Missing API key. Pass Mailvoidr("mailvoidr_...") or set MAILVOIDR_API_KEY.'
            )
        self.api_key = api_key
        self.base_url = (base_url or os.environ.get("MAILVOIDR_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries

    def _build(
        self,
        method: str,
        path: str,
        *,
        body: Any = None,
        query: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        raw: bool = False,
    ) -> Tuple[str, Dict[str, str], Dict[str, str], Optional[bytes], int]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "message/rfc822, text/plain, */*" if raw else "application/json",
            "User-Agent": f"mailvoidr-python/{VERSION}",
        }
        content: Optional[bytes] = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            content = json.dumps(body).encode("utf-8")
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        params: Dict[str, str] = {}
        for key, value in (query or {}).items():
            if value is None or value == "":
                continue
            params[key] = ("true" if value else "false") if isinstance(value, bool) else str(value)

        can_retry = method == "GET" or bool(idempotency_key)
        attempts = self.max_retries + 1 if can_retry else 1
        return self.base_url + path, headers, params, content, attempts

    @staticmethod
    def _should_retry(response: httpx.Response) -> bool:
        return response.status_code == 429 or response.status_code >= 500

    @staticmethod
    def _delay(attempt: int, response: Optional[httpx.Response] = None) -> float:
        if response is not None:
            try:
                retry_after = float(response.headers.get("Retry-After", ""))
                if retry_after >= 0:
                    return min(retry_after, 30.0)
            except ValueError:
                pass
        return min(0.5 * 2 ** (attempt - 1), 8.0) + random.random() * 0.25

    def _network_error(self, exc: Exception) -> MailvoidrError:
        if isinstance(exc, httpx.TimeoutException):
            return MailvoidrError(f"Request timed out after {self.timeout}s.")
        return MailvoidrError(f"Could not reach Mailvoidr: {exc}")

    @staticmethod
    def _parse(response: httpx.Response, raw: bool) -> Any:
        text = response.text

        if response.is_success and raw:
            return text

        body: Any = None
        if text:
            try:
                body = json.loads(text)
            except ValueError:
                body = text

        if response.is_success:
            return body

        data: Dict[str, Any] = body if isinstance(body, dict) else {}
        errors = data.get("errors") if isinstance(data.get("errors"), dict) else None
        first_field_error = next((m for msgs in (errors or {}).values() for m in msgs), None)

        message = (
            (data.get("error") if isinstance(data.get("error"), str) else None)
            or (data.get("message") if isinstance(data.get("message"), str) else None)
            or first_field_error
            or f"Mailvoidr returned HTTP {response.status_code}."
        )
        if 300 <= response.status_code < 400:
            message = (
                f"Unexpected redirect (HTTP {response.status_code}). "
                "Check that base_url points at the Mailvoidr API."
            )

        raise MailvoidrError(message, status=response.status_code, errors=errors, body=body)
