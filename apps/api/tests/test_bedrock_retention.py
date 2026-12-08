"""Bedrock must itself say a model keeps nothing before a statement goes to it."""

import json
from datetime import UTC, datetime, timedelta

import httpx2
import pytest

from clients.bedrock_retention import BedrockRetentionGuard
from clients.chat_completions_client import ChatCompletionsGateway
from dependencies import logger
from services.ai_types import AiCall
from services.errors import AiKeyRejected, AiRetentionNotNone

BASE = "https://bedrock-mantle.us-east-1.api.aws/v1"
KIMI = AiCall("ABSK-one", "moonshotai.kimi-k2.5", 16000, "low")


class FakeBedrock:
    """Answers model lookups with a retention mode, and chat calls with a table."""

    def __init__(self, mode: str, status: int = 200) -> None:
        self.mode, self.status = mode, status
        self.seen: list[httpx2.Request] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.seen.append(request)
        if request.method == "GET":
            body = {"id": "moonshotai.kimi-k2.5", "data_retention": {"mode": self.mode}}
            return httpx2.Response(self.status, json=body)
        answer = {"choices": [{"message": {"content": "| Date |"}, "finish_reason": "stop"}]}
        return httpx2.Response(200, json=answer)

    def paths(self) -> list[str]:
        return [f"{r.method} {r.url.path}" for r in self.seen]


def _setup(mode: str, status: int = 200, clock: list[datetime] | None = None):
    bedrock = FakeBedrock(mode, status)
    now = clock or [datetime(2026, 12, 8, 15, tzinfo=UTC)]
    transport = httpx2.MockTransport(bedrock.handle)
    guard = BedrockRetentionGuard(logger, BASE, lambda: now[0], transport=transport)
    gateway = ChatCompletionsGateway(
        logger, BASE, transport=transport, max_retries=0, retention=guard
    )
    return bedrock, gateway, now


async def test_a_model_on_its_default_retention_gets_nothing():
    bedrock, gateway, _ = _setup("default")
    with pytest.raises(AiRetentionNotNone, match="default"):
        await gateway.read_statement(KIMI, "05-Dic-25 FARMACITY 215 12.400,00", "Copy it.")
    assert bedrock.paths() == ["GET /v1/models/moonshotai.kimi-k2.5"]
    assert all(b"FARMACITY" not in (r.content or b"") for r in bedrock.seen)


async def test_none_lets_requests_through_and_is_remembered_for_a_while_per_key():
    bedrock, gateway, now = _setup("none")
    await gateway.read_statement(KIMI, "statement", "Copy it.")
    await gateway.read_statement(KIMI, "statement", "Copy it.")
    assert bedrock.paths().count("GET /v1/models/moonshotai.kimi-k2.5") == 1
    other_key = AiCall("ABSK-two", KIMI.model, KIMI.max_tokens, KIMI.effort)
    await gateway.check(other_key)
    assert bedrock.paths().count("GET /v1/models/moonshotai.kimi-k2.5") == 2
    now[0] += timedelta(minutes=11)
    bedrock.mode = "default"
    with pytest.raises(AiRetentionNotNone):
        await gateway.check(KIMI)
    sent = [json.loads(r.content) for r in bedrock.seen if r.method == "POST"]
    assert len(sent) == 3


async def test_a_model_the_key_cant_see_reads_as_a_rejected_key():
    _, gateway, _ = _setup("none", status=404)
    with pytest.raises(AiKeyRejected):
        await gateway.check(KIMI)
