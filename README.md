# Mailvoidr for Python

The official Mailvoidr SDK for Python 3.9+. It has a normal (sync) client and an async client for apps built on asyncio, such as FastAPI.

```bash
pip install mailvoidr
```

## Send an email

```python
from mailvoidr import Mailvoidr

mailvoidr = Mailvoidr("mailvoidr_live_...")  # or set MAILVOIDR_API_KEY and call Mailvoidr()

email = mailvoidr.emails.send({
    "from": "Acme <hello@yourdomain.com>",
    "to": "jane@example.com",
    "subject": "Welcome to Acme",
    "html": "<p>Thanks for signing up!</p>",
})

print(email["id"], email["status"])  # "queued"
```

You pass the email as a dict because `from` is a reserved word in Python. The keys are the same as in the API docs.

### Fields

| Field | Notes |
| --- | --- |
| `from` | Required. `"hello@yourdomain.com"` or `"Acme <hello@yourdomain.com>"`. The domain must be verified in your workspace. |
| `to` | Required. One address, a list, or a comma-separated string. Up to 50. |
| `cc`, `bcc`, `reply_to` | Optional. |
| `subject` | Required unless you send a template. |
| `html`, `text` | Send one or both. |
| `template_id`, `variables` | Send a saved template instead of `html`/`text`. |
| `from_name` | Sender name. If you also write a name inside `from`, this one is used. |
| `track_opens`, `track_clicks` | Optional booleans. |

### Check delivery

```python
status = mailvoidr.emails.get(email["id"])
print(status["status"], status["recipients"])
```

### Avoid double sends

When you pass an `idempotency_key`, a retry with the same key returns the first result and doesn't send again:

```python
mailvoidr.emails.send({...}, idempotency_key=f"welcome-{user.id}")
```

## Async

```python
from mailvoidr import AsyncMailvoidr

async with AsyncMailvoidr("mailvoidr_live_...") as mailvoidr:
    await mailvoidr.emails.send({...})
```

The async client has the same methods as the sync one. You just `await` each call.

## Test in the sandbox

Use a test key (`mailvoidr_test_...`). Every email is caught in your sandbox and never reaches a real inbox:

```python
mailvoidr = Mailvoidr("mailvoidr_test_...")

mailvoidr.emails.send({"from": "app@example.com", "to": "user@example.com", "subject": "Hi", "text": "Hello"})

page = mailvoidr.sandbox.messages.list(search="Hi")
message = mailvoidr.sandbox.messages.get(page["data"][0]["id"])
source = mailvoidr.sandbox.messages.raw(page["data"][0]["id"])
```

You can also list unread messages with `list(unread=True)`, page through results with `list(cursor=page["meta"]["next_cursor"])`, mark them all as read with `mark_all_read()`, and delete them all with `clear()`.

## Audiences and campaigns

These need a live key with the right scopes.

```python
audience = mailvoidr.audiences.create({"name": "Newsletter", "double_opt_in": True})

mailvoidr.audiences.add_subscriber(audience["id"], {
    "email": "jane@example.com",
    "first_name": "Jane",
    "tags": ["beta"],
})

# Saved as a draft. You send it from the Mailvoidr dashboard.
mailvoidr.campaigns.create({
    "name": "March update",
    "audience_id": audience["id"],
    "from": "news@yourdomain.com",
    "subject": "What we shipped in March",
    "html": "<p>...</p>",
})
```

## Errors

A failed request raises a `MailvoidrError`:

```python
from mailvoidr import MailvoidrError

try:
    mailvoidr.emails.send({...})
except MailvoidrError as err:
    print(err.status)   # 401, 402 (plan limit), 403, 422, 429 ...
    print(err.message)  # a plain explanation from the API
    print(err.errors)   # {"from": ["The from field must be a valid email address."]}
```

## Options

```python
Mailvoidr(
    "mailvoidr_live_...",
    base_url="https://api.mailvoidr.com/api/v1",  # default
    timeout=30.0,                                 # seconds per request
    max_retries=2,                                # for network errors, 429 and 5xx
    http_client=None,                             # bring your own httpx.Client
)
```

Retries only happen for reads and for sends that have an `idempotency_key`, so an email is never sent twice by accident. Call `mailvoidr.close()` when you're done, or use `with Mailvoidr(...) as mailvoidr:`.
