"""Checks, with Bedrock itself, that a model keeps nothing before anything is sent to it.

BEDROCK_NO_DATA_RETENTION is the operator's word; this is Bedrock's. Each model reports the
retention mode that applies to it (`GET /v1/models/{id}` on bedrock-mantle: `data_retention.mode`,
resolved from the project, account and model defaults), and only `none` lets a request through.
The answer is kept for a few minutes per key and model, so a change in the console is noticed
soon without a lookup before every call.
"""

import hashlib
from collections.abc import Callable
from datetime import datetime, timedelta
from logging import Logger

import httpx2

from services.errors import AiKeyRejected, AiRetentionNotNone, AiUnavailable

_TIMEOUT_SECONDS = 30.0


class BedrockRetentionGuard:
    """Raises AiRetentionNotNone unless Bedrock says the model retains nothing for this key."""

    def __init__(
        self,
        logger: Logger,
        base_url: str,
        now: Callable[[], datetime],
        keep_for: timedelta = timedelta(minutes=10),
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        # pylint: disable=too-many-arguments,too-many-positional-arguments
        self._logger = logger
        self._base_url = base_url.rstrip("/")
        self._now = now
        self._keep_for = keep_for
        self._transport = transport
        self._confirmed: dict[tuple[str, str], datetime] = {}

    async def ensure_none(self, api_key: str, model_id: str) -> None:
        """Pass quietly when the model's retention mode is `none`; raise otherwise."""
        # Keys may belong to different AWS accounts: remember per key, by a hash of it.
        slot = (hashlib.sha256(api_key.encode()).hexdigest(), model_id)
        confirmed = self._confirmed.get(slot)
        if confirmed is not None and self._now() - confirmed < self._keep_for:
            return
        mode = await self._mode(api_key, model_id)
        if mode != "none":
            self._confirmed.pop(slot, None)
            self._logger.warning("Bedrock retains data for %s (mode %s)", model_id, mode)
            raise AiRetentionNotNone(mode)
        self._confirmed[slot] = self._now()

    async def _mode(self, api_key: str, model_id: str) -> str:
        url = f"{self._base_url}/models/{model_id}"
        headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
        async with httpx2.AsyncClient(transport=self._transport, timeout=_TIMEOUT_SECONDS) as http:
            try:
                response = await http.get(url, headers=headers)
            except httpx2.HTTPError as error:
                raise AiUnavailable(type(error).__name__) from error
        if response.status_code in (401, 403, 404):
            raise AiKeyRejected(f"status {response.status_code}")
        if response.status_code >= 400:
            raise AiUnavailable(f"status {response.status_code}")
        try:
            return str(response.json()["data_retention"]["mode"])
        except (ValueError, KeyError, TypeError) as error:
            raise AiUnavailable("no retention mode in the answer") from error
