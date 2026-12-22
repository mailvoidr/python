from __future__ import annotations

import asyncio
import time
from types import TracebackType
from typing import Any, Mapping, Optional, Type, cast
from urllib.parse import quote

import httpx

from ._base import DEFAULT_MAX_RETRIES, DEFAULT_TIMEOUT, BaseClient
from .types import (
    AddSubscriberParams,
    Audience,
    Campaign,
    CreateAudienceParams,
    CreateCampaignParams,
    Email,
    SandboxInbox,
    SandboxMessage,
    SandboxMessageList,
    SendEmailParams,
    SendEmailResponse,
    Subscriber,
)


def _p(value: str) -> str:
    return quote(value, safe="")


class Mailvoidr(BaseClient):
    """Mailvoidr client.

    >>> mailvoidr = Mailvoidr("mailvoidr_live_...")   # or set MAILVOIDR_API_KEY
    >>> mailvoidr.emails.send({"from": "hi@acme.com", "to": "jane@example.com",
    ...                        "subject": "Hi", "html": "<p>Hi</p>"})
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(api_key, base_url, timeout, max_retries)
        self._http = http_client or httpx.Client(timeout=timeout, follow_redirects=False)
        self._owns_http = http_client is None
        self.emails = Emails(self)
        self.audiences = Audiences(self)
        self.campaigns = Campaigns(self)
        self.sandbox = Sandbox(self)

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Any = None,
        query: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        raw: bool = False,
    ) -> Any:
        url, headers, params, content, attempts = self._build(
            method, path, body=body, query=query, idempotency_key=idempotency_key, raw=raw
        )
        attempt = 0
        while True:
            attempt += 1
            try:
                response = self._http.request(method, url, headers=headers, params=params, content=content)
            except httpx.TransportError as exc:
                if attempt < attempts:
                    time.sleep(self._delay(attempt))
                    continue
                raise self._network_error(exc) from exc

            if self._should_retry(response) and attempt < attempts:
                time.sleep(self._delay(attempt, response))
                continue

            return self._parse(response, raw)

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> "Mailvoidr":
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()


class AsyncMailvoidr(BaseClient):
    """Async Mailvoidr client, for asyncio apps such as FastAPI.

    >>> async with AsyncMailvoidr("mailvoidr_live_...") as mailvoidr:
    ...     await mailvoidr.emails.send({...})
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        super().__init__(api_key, base_url, timeout, max_retries)
        self._http = http_client or httpx.AsyncClient(timeout=timeout, follow_redirects=False)
        self._owns_http = http_client is None
        self.emails = AsyncEmails(self)
        self.audiences = AsyncAudiences(self)
        self.campaigns = AsyncCampaigns(self)
        self.sandbox = AsyncSandbox(self)

    async def request(
        self,
        method: str,
        path: str,
        *,
        body: Any = None,
        query: Optional[Mapping[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        raw: bool = False,
    ) -> Any:
        url, headers, params, content, attempts = self._build(
            method, path, body=body, query=query, idempotency_key=idempotency_key, raw=raw
        )
        attempt = 0
        while True:
            attempt += 1
            try:
                response = await self._http.request(
                    method, url, headers=headers, params=params, content=content
                )
            except httpx.TransportError as exc:
                if attempt < attempts:
                    await asyncio.sleep(self._delay(attempt))
                    continue
                raise self._network_error(exc) from exc

            if self._should_retry(response) and attempt < attempts:
                await asyncio.sleep(self._delay(attempt, response))
                continue

            return self._parse(response, raw)

    async def close(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def __aenter__(self) -> "AsyncMailvoidr":
        return self

    async def __aexit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        await self.close()


# --- sync resources ---------------------------------------------------------


class Emails:
    def __init__(self, client: Mailvoidr) -> None:
        self._client = client

    def send(self, params: SendEmailParams, *, idempotency_key: Optional[str] = None) -> SendEmailResponse:
        """Send an email. A test key captures it in your sandbox; a live key delivers it."""
        return cast(
            SendEmailResponse,
            self._client.request("POST", "/mail/send", body=params, idempotency_key=idempotency_key),
        )

    def get(self, id: str) -> Email:
        """Delivery status of a live send. Needs a live key."""
        return cast(Email, self._client.request("GET", f"/mail/sends/{_p(id)}"))


class Audiences:
    def __init__(self, client: Mailvoidr) -> None:
        self._client = client

    def create(self, params: CreateAudienceParams) -> Audience:
        return cast(Audience, self._client.request("POST", "/mail/audiences", body=params)["audience"])

    def add_subscriber(self, audience_id: str, params: AddSubscriberParams) -> Subscriber:
        """Add someone to an audience. With double opt-in they stay "pending" until they confirm."""
        res = self._client.request("POST", f"/mail/audiences/{_p(audience_id)}/subscribers", body=params)
        return cast(Subscriber, res["subscriber"])


class Campaigns:
    def __init__(self, client: Mailvoidr) -> None:
        self._client = client

    def create(self, params: CreateCampaignParams) -> Campaign:
        """Saves a draft campaign. You send it from the Mailvoidr dashboard."""
        return cast(Campaign, self._client.request("POST", "/mail/campaigns", body=params)["campaign"])


class SandboxMessages:
    def __init__(self, client: Mailvoidr) -> None:
        self._client = client

    def list(
        self,
        *,
        search: Optional[str] = None,
        unread: Optional[bool] = None,
        read: Optional[bool] = None,
        cursor: Optional[str] = None,
    ) -> SandboxMessageList:
        query = {"search": search, "unread": unread, "read": read, "cursor": cursor}
        return cast(SandboxMessageList, self._client.request("GET", "/sandbox/messages", query=query))

    def get(self, id: str) -> SandboxMessage:
        return cast(SandboxMessage, self._client.request("GET", f"/sandbox/messages/{_p(id)}")["message"])

    def raw(self, id: str) -> str:
        """The full raw MIME source of a captured message."""
        return cast(str, self._client.request("GET", f"/sandbox/messages/{_p(id)}/raw", raw=True))

    def mark_all_read(self) -> Any:
        return self._client.request("POST", "/sandbox/messages/mark-all-read")

    def clear(self) -> Any:
        """Delete every captured message in the sandbox."""
        return self._client.request("DELETE", "/sandbox/messages")


class Sandbox:
    """Sandbox tools. Need a test key (mailvoidr_test_...)."""

    def __init__(self, client: Mailvoidr) -> None:
        self._client = client
        self.messages = SandboxMessages(client)

    def get(self) -> SandboxInbox:
        """Your sandbox inbox details and SMTP credentials."""
        return cast(SandboxInbox, self._client.request("GET", "/sandbox"))

    def send(self, params: SendEmailParams) -> SendEmailResponse:
        """Send a test email into the sandbox. It is captured, never delivered."""
        return cast(SendEmailResponse, self._client.request("POST", "/sandbox/send", body=params))


# --- async resources --------------------------------------------------------


class AsyncEmails:
    def __init__(self, client: AsyncMailvoidr) -> None:
        self._client = client

    async def send(
        self, params: SendEmailParams, *, idempotency_key: Optional[str] = None
    ) -> SendEmailResponse:
        """Send an email. A test key captures it in your sandbox; a live key delivers it."""
        return cast(
            SendEmailResponse,
            await self._client.request("POST", "/mail/send", body=params, idempotency_key=idempotency_key),
        )

    async def get(self, id: str) -> Email:
        """Delivery status of a live send. Needs a live key."""
        return cast(Email, await self._client.request("GET", f"/mail/sends/{_p(id)}"))


class AsyncAudiences:
    def __init__(self, client: AsyncMailvoidr) -> None:
        self._client = client

    async def create(self, params: CreateAudienceParams) -> Audience:
        res = await self._client.request("POST", "/mail/audiences", body=params)
        return cast(Audience, res["audience"])

    async def add_subscriber(self, audience_id: str, params: AddSubscriberParams) -> Subscriber:
        """Add someone to an audience. With double opt-in they stay "pending" until they confirm."""
        res = await self._client.request("POST", f"/mail/audiences/{_p(audience_id)}/subscribers", body=params)
        return cast(Subscriber, res["subscriber"])


class AsyncCampaigns:
    def __init__(self, client: AsyncMailvoidr) -> None:
        self._client = client

    async def create(self, params: CreateCampaignParams) -> Campaign:
        """Saves a draft campaign. You send it from the Mailvoidr dashboard."""
        res = await self._client.request("POST", "/mail/campaigns", body=params)
        return cast(Campaign, res["campaign"])


class AsyncSandboxMessages:
    def __init__(self, client: AsyncMailvoidr) -> None:
        self._client = client

    async def list(
        self,
        *,
        search: Optional[str] = None,
        unread: Optional[bool] = None,
        read: Optional[bool] = None,
        cursor: Optional[str] = None,
    ) -> SandboxMessageList:
        query = {"search": search, "unread": unread, "read": read, "cursor": cursor}
        return cast(SandboxMessageList, await self._client.request("GET", "/sandbox/messages", query=query))

    async def get(self, id: str) -> SandboxMessage:
        res = await self._client.request("GET", f"/sandbox/messages/{_p(id)}")
        return cast(SandboxMessage, res["message"])

    async def raw(self, id: str) -> str:
        """The full raw MIME source of a captured message."""
        return cast(str, await self._client.request("GET", f"/sandbox/messages/{_p(id)}/raw", raw=True))

    async def mark_all_read(self) -> Any:
        return await self._client.request("POST", "/sandbox/messages/mark-all-read")

    async def clear(self) -> Any:
        """Delete every captured message in the sandbox."""
        return await self._client.request("DELETE", "/sandbox/messages")


class AsyncSandbox:
    """Sandbox tools. Need a test key (mailvoidr_test_...)."""

    def __init__(self, client: AsyncMailvoidr) -> None:
        self._client = client
        self.messages = AsyncSandboxMessages(client)

    async def get(self) -> SandboxInbox:
        """Your sandbox inbox details and SMTP credentials."""
        return cast(SandboxInbox, await self._client.request("GET", "/sandbox"))

    async def send(self, params: SendEmailParams) -> SendEmailResponse:
        """Send a test email into the sandbox. It is captured, never delivered."""
        return cast(SendEmailResponse, await self._client.request("POST", "/sandbox/send", body=params))
