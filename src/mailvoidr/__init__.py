"""Official Mailvoidr SDK for Python."""

from ._client import AsyncMailvoidr, Mailvoidr
from ._errors import MailvoidrError
from ._version import VERSION

__version__ = VERSION
__all__ = ["Mailvoidr", "AsyncMailvoidr", "MailvoidrError", "VERSION"]
