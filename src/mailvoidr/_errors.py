from __future__ import annotations

from typing import Any, Dict, List, Optional


class MailvoidrError(Exception):
    """Raised when Mailvoidr rejects a request or cannot be reached.

    ``status`` is the HTTP status (0 when no response came back) and
    ``errors`` holds per-field validation messages when the API sent them.
    """

    def __init__(
        self,
        message: str,
        *,
        status: int = 0,
        errors: Optional[Dict[str, List[str]]] = None,
        body: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.errors: Dict[str, List[str]] = errors or {}
        self.body = body

    def __repr__(self) -> str:
        return f"MailvoidrError(status={self.status}, message={self.message!r})"
