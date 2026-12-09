"""What the nerd view shows of a request: the body as sent, without the file's bytes."""

import re
from typing import Any

_DATA_URL = re.compile(r"^data:([\w.+/-]+);base64,(.*)$", re.DOTALL)


def _placeholder(encoded: str) -> str:
    size = len(encoded) * 3 // 4 - (len(encoded) - len(encoded.rstrip("=")))
    return f"[{size:,} bytes of the file, not shown]"


def redacted(value: Any) -> Any:
    """A copy of a request body with every inline file (a base64 `data` next to
    `"type": "base64"`, or a `data:` URL) replaced by its size."""
    if isinstance(value, list):
        return [redacted(item) for item in value]
    if not isinstance(value, dict):
        return value
    copy = {key: redacted(item) for key, item in value.items()}
    if copy.get("type") == "base64" and isinstance(copy.get("data"), str):
        copy["data"] = _placeholder(value["data"])
    url = copy.get("url")
    match = _DATA_URL.match(url) if isinstance(url, str) else None
    if match:
        copy["url"] = f"data:{match.group(1)};base64,{_placeholder(match.group(2))}"
    return copy
