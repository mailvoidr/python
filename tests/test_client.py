import json
from typing import Any, Dict, List

import httpx
import pytest

from mailvoidr import AsyncMailvoidr, Mailvoidr, MailvoidrError

MSG: Dict[str, Any] = {"from": "a@b.com", "to": "c@d.com", "subject": "s", "text": "t"}


class Recorder:
    def __init__(self, responses: List[Any]) -> None:
        self.responses = list(responses)
        self.calls: List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        nxt = self.responses.pop(0) if self.responses else httpx.Response(200, json={})
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def client(rec: Recorder, **kw: Any) -> Mailvoidr:
    http = httpx.Client(transport=httpx.MockTransport(rec))
    return Mailvoidr("mailvoidr_live_abc", http_client=http, **kw)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("mailvoidr._client.time.sleep", lambda s: None)


def test_sends_an_email_with_auth_and_json_headers() -> None:
    rec = Recorder([httpx.Response(202, json={"success": True, "id": "e1", "message_id": "m1", "status": "queued"})])
    res = client(rec).emails.send(
        {"from": "Acme <app@acme.com>", "to": "jane@example.com", "subject": "Hi", "html": "<p>Hi</p>"},
        idempotency_key="order-1",
    )
    assert res["id"] == "e1"
    req = rec.calls[0]
    assert str(req.url) == "https://api.mailvoidr.com/api/v1/mail/send"
    assert req.method == "POST"
    assert req.headers["Authorization"] == "Bearer mailvoidr_live_abc"
    assert req.headers["Accept"] == "application/json"
    assert req.headers["Idempotency-Key"] == "order-1"
    assert json.loads(req.content)["from"] == "Acme <app@acme.com>"


def test_raises_with_field_errors_on_422() -> None:
    m = "The from field must be a valid email address."
    rec = Recorder([httpx.Response(422, json={"message": m, "errors": {"from": [m]}})])
    with pytest.raises(MailvoidrError) as e:
        client(rec).emails.send({**MSG, "from": "bad"})  # type: ignore[typeddict-item]
    assert e.value.status == 422
    assert e.value.message == m
    assert e.value.errors == {"from": [m]}


def test_uses_api_error_field_as_message() -> None:
    rec = Recorder([httpx.Response(402, json={"success": False, "error": "You have reached your plan limit."})])
    with pytest.raises(MailvoidrError, match="plan limit") as e:
        client(rec).emails.send(MSG)  # type: ignore[arg-type]
    assert e.value.status == 402


def test_never_retries_a_send_without_idempotency_key() -> None:
    rec = Recorder([httpx.Response(503, json={}), httpx.Response(202, json={"id": "x"})])
    with pytest.raises(MailvoidrError):
        client(rec).emails.send(MSG)  # type: ignore[arg-type]
    assert len(rec.calls) == 1


def test_retries_a_send_with_idempotency_key() -> None:
    rec = Recorder([httpx.Response(429, headers={"Retry-After": "0"}), httpx.Response(202, json={"id": "x"})])
    res = client(rec).emails.send(MSG, idempotency_key="k1")  # type: ignore[arg-type]
    assert res["id"] == "x"
    assert len(rec.calls) == 2


def test_retries_reads_after_network_error() -> None:
    rec = Recorder([httpx.ConnectError("boom"), httpx.Response(200, json={"id": "e1", "status": "sent"})])
    assert client(rec).emails.get("e1")["status"] == "sent"
    assert str(rec.calls[1].url) == "https://api.mailvoidr.com/api/v1/mail/sends/e1"


def test_network_error_after_retries() -> None:
    rec = Recorder([httpx.ConnectError("boom")] * 3)
    with pytest.raises(MailvoidrError, match="Could not reach") as e:
        client(rec).emails.get("e1")
    assert e.value.status == 0
    assert len(rec.calls) == 3


def test_unwraps_audiences_subscribers_and_campaigns() -> None:
    rec = Recorder([
        httpx.Response(201, json={"audience": {"id": "a1"}, "message": "Audience created."}),
        httpx.Response(201, json={"subscriber": {"id": "s1", "status": "pending"}, "message": "..."}),
        httpx.Response(201, json={"campaign": {"id": "c1"}, "message": "Campaign created."}),
    ])
    mv = client(rec)
    assert mv.audiences.create({"name": "News"})["id"] == "a1"
    assert mv.audiences.add_subscriber("a1", {"email": "j@x.com"})["status"] == "pending"
    assert mv.campaigns.create({"name": "Launch"})["id"] == "c1"
    assert rec.calls[1].url.path == "/api/v1/mail/audiences/a1/subscribers"


def test_sandbox_list_filters_and_raw_source() -> None:
    rec = Recorder([
        httpx.Response(200, json={"data": [{"id": "m1"}], "meta": {"per_page": 20, "next_cursor": None, "prev_cursor": None}}),
        httpx.Response(200, json={"raw": "From: a@b.com\r\n\r\nhello"}),
    ])
    mv = client(rec, base_url="http://localhost:8000/api/v1/")
    assert mv.sandbox.messages.list(unread=True, search="welcome")["data"][0]["id"] == "m1"
    assert str(rec.calls[0].url) == "http://localhost:8000/api/v1/sandbox/messages?search=welcome&unread=true"
    assert mv.sandbox.messages.raw("m1") == "From: a@b.com\r\n\r\nhello"


async def test_async_raw_source() -> None:
    rec = Recorder([httpx.Response(200, json={"raw": "From: a@b.com\r\n\r\nhello"})])
    async with httpx.AsyncClient(transport=httpx.MockTransport(rec)) as http:
        mv = AsyncMailvoidr("mailvoidr_test_x", http_client=http)
        assert await mv.sandbox.messages.raw("m1") == "From: a@b.com\r\n\r\nhello"


def test_reports_redirect_instead_of_failing_silently() -> None:
    rec = Recorder([httpx.Response(302, headers={"Location": "/"})])
    with pytest.raises(MailvoidrError, match="redirect") as e:
        client(rec).emails.send(MSG)  # type: ignore[arg-type]
    assert e.value.status == 302


def test_needs_an_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAILVOIDR_API_KEY", raising=False)
    with pytest.raises(MailvoidrError, match="Missing API key"):
        Mailvoidr()
    monkeypatch.setenv("MAILVOIDR_API_KEY", "from_env")
    assert Mailvoidr().api_key == "from_env"


def test_context_manager_closes_owned_client() -> None:
    with Mailvoidr("k") as mv:
        pass
    assert mv._http.is_closed


async def test_async_client_sends_and_raises() -> None:
    rec = Recorder([
        httpx.Response(202, json={"success": True, "id": "e1", "message_id": None, "status": "captured"}),
        httpx.Response(401, json={"success": False, "error": "Invalid API key"}),
    ])
    http = httpx.AsyncClient(transport=httpx.MockTransport(rec))
    async with AsyncMailvoidr("mailvoidr_test_x", http_client=http) as mv:
        res = await mv.emails.send(MSG)  # type: ignore[arg-type]
        assert res["status"] == "captured"
        with pytest.raises(MailvoidrError, match="Invalid API key"):
            await mv.sandbox.messages.list()
    await http.aclose()
