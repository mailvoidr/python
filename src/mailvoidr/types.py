"""Typed shapes of what you send to and get back from the Mailvoidr API.

Field names match the REST API exactly, so the API docs apply as-is.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Union

from typing_extensions import NotRequired, TypedDict

Recipients = Union[str, List[str]]
"""One address, a list, or a comma-separated string. ``"Name <email>"`` is accepted."""


# ``from`` is a Python keyword, so these are declared with the functional syntax.
SendEmailParams = TypedDict(
    "SendEmailParams",
    {
        "from": str,
        "to": Recipients,
        "from_name": NotRequired[str],
        "cc": NotRequired[Recipients],
        "bcc": NotRequired[Recipients],
        "reply_to": NotRequired[Union[str, List[str]]],
        "subject": NotRequired[str],
        "html": NotRequired[str],
        "text": NotRequired[str],
        "template_id": NotRequired[str],
        "template_version_id": NotRequired[str],
        "variables": NotRequired[Dict[str, Any]],
        "track_opens": NotRequired[bool],
        "track_clicks": NotRequired[bool],
    },
)

CreateCampaignParams = TypedDict(
    "CreateCampaignParams",
    {
        "name": str,
        "audience_id": NotRequired[str],
        "from": NotRequired[str],
        "from_name": NotRequired[Optional[str]],
        "reply_to": NotRequired[Optional[str]],
        "subject": NotRequired[Optional[str]],
        "preview_text": NotRequired[Optional[str]],
        "html": NotRequired[Optional[str]],
        "text": NotRequired[Optional[str]],
        "template_id": NotRequired[Optional[str]],
        "variables": NotRequired[Optional[Dict[str, Any]]],
        "timezone": NotRequired[Optional[str]],
        "targets_us": NotRequired[bool],
        "ab_enabled": NotRequired[bool],
        "ab_subject_a": NotRequired[Optional[str]],
        "ab_subject_b": NotRequired[Optional[str]],
        "ab_test_share": NotRequired[Optional[int]],
        "ab_wait_minutes": NotRequired[Optional[int]],
    },
)


class CreateAudienceParams(TypedDict):
    name: str
    description: NotRequired[Optional[str]]
    double_opt_in: NotRequired[bool]
    from_name: NotRequired[Optional[str]]
    from_email: NotRequired[Optional[str]]


class AddSubscriberParams(TypedDict):
    email: str
    first_name: NotRequired[Optional[str]]
    last_name: NotRequired[Optional[str]]
    fields: NotRequired[Dict[str, Any]]
    tags: NotRequired[List[str]]
    consent_attested: NotRequired[bool]
    consent_text: NotRequired[Optional[str]]


class EmailUsage(TypedDict):
    used: int
    limit: Optional[int]
    remaining: Optional[int]


class SendEmailResponse(TypedDict):
    success: bool
    id: str
    message_id: Optional[str]
    status: str
    """``"captured"`` with a test key, otherwise the live status such as ``"queued"``."""
    email_usage: NotRequired[Optional[EmailUsage]]


class EmailRecipient(TypedDict):
    address: str
    type: str
    status: str
    attempts: int
    smtp_code: Optional[int]
    response: Optional[str]
    delivered_at: Optional[str]
    failed_at: Optional[str]
    bounced_at: Optional[str]


Email = TypedDict(
    "Email",
    {
        "success": bool,
        "id": str,
        "message_id": Optional[str],
        "status": str,
        "from": str,
        "to": List[str],
        "subject": Optional[str],
        "error": Optional[str],
        "queued_at": Optional[str],
        "sent_at": Optional[str],
        "bounced_at": Optional[str],
        "recipients": List[EmailRecipient],
    },
)

# Records with many fields: typed loosely, see the API docs for every key.
Audience = Dict[str, Any]
Subscriber = Dict[str, Any]
Campaign = Dict[str, Any]
SandboxInbox = Dict[str, Any]
SandboxMessage = Dict[str, Any]


class SandboxMessageListMeta(TypedDict):
    per_page: int
    next_cursor: Optional[str]
    prev_cursor: Optional[str]


class SandboxMessageList(TypedDict):
    data: List[Dict[str, Any]]
    meta: SandboxMessageListMeta
