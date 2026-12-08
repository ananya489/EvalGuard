"""Per-request correlation id, available to logging anywhere in the request."""

import re
import uuid

from contextvars import ContextVar


request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

# Accept caller-supplied ids only if they are short and plain.
_VALID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def resolve_request_id(incoming: str | None) -> str:
    """Reuse a well-formed incoming X-Request-ID, otherwise generate one."""

    if incoming and _VALID.fullmatch(incoming):
        return incoming

    return uuid.uuid4().hex


def current_request_id() -> str | None:
    return request_id_var.get()
