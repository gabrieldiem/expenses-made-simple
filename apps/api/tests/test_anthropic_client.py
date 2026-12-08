"""The Anthropic gateway: what goes over the wire, and how the provider's failures come back."""

import json

import httpx2
import pytest

from clients.anthropic_client import AnthropicGateway
from dependencies import logger
from services.ai_types import AiCall, Document
from services.errors import AiBusy, AiKeyRejected, AiRefused

HAIKU = AiCall("sk-ant-test", "claude-haiku-5-5", False, 16000, "low")
SONNET = AiCall("sk-ant-test", "claude-sonnet-5-5", True, 8000, "medium")


def _message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 5},
    }


def _gateway(status: int, body: dict, seen: list[httpx2.Request]) -> AnthropicGateway:
    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(status, json=body)

    return AnthropicGateway(logger, transport=httpx2.MockTransport(handle), max_retries=0)


async def test_a_pdf_goes_as_a_document_block_with_the_system_prompt_and_low_effort():
    seen: list[httpx2.Request] = []
    gateway = _gateway(200, _message("| Date | Description | Cur | Amount |"), seen)
    text = await gateway.read_statement(HAIKU, Document(b"%PDF", "application/pdf"), "Copy it.")
    assert text == "| Date | Description | Cur | Amount |"
    body = json.loads(seen[0].content)
    assert seen[0].url.path == "/v1/messages" and "beta" not in seen[0].url.query.decode()
    assert seen[0].headers["authorization"] == "Bearer sk-ant-test"
    assert (body["model"], body["system"], body["output_config"]) == (
        "claude-haiku-5-5",
        "Copy it.",
        {"effort": "low"},
    )
    document = body["messages"][0]["content"][0]
    assert document == {
        "type": "document",
        "source": {"type": "base64", "media_type": "application/pdf", "data": "JVBERg=="},
    }


async def test_sonnet_asks_for_server_side_fallbacks_and_guesses_come_back_structured():
    seen: list[httpx2.Request] = []
    guesses = {
        "guesses": [
            {
                "descriptor": "DLO*RAPPI",
                "merchant": "Rappi",
                "category": "dining",
                "confidence": 93,
                "reason": "Delivery.",
            }
        ]
    }
    gateway = _gateway(200, _message(json.dumps(guesses)), seen)
    found = await gateway.guess_merchants(
        SONNET, "Who are they?", ["DLO*RAPPI"], ["dining", "groceries"]
    )
    assert [(g.merchant, g.category, g.confidence) for g in found] == [("Rappi", "dining", 93)]
    body = json.loads(seen[0].content)
    assert "server-side-fallback-2026-07-01" in seen[0].headers["anthropic-beta"]
    assert body["fallbacks"] == "default"
    schema = body["output_config"]["format"]["schema"]
    assert schema["properties"]["guesses"]["items"]["properties"]["category"]["enum"] == [
        "dining",
        "groceries",
    ]
    assert body["messages"][0]["content"] == "Descriptors:\n- DLO*RAPPI"


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, AiKeyRejected), (403, AiKeyRejected), (404, AiKeyRejected), (429, AiBusy)],
)
async def test_provider_failures_become_domain_errors(status, error):
    body = {"type": "error", "error": {"type": "x", "message": "no"}}
    with pytest.raises(error):
        await _gateway(status, body, []).check(HAIKU)


async def test_a_refusal_is_reported_rather_than_read_as_an_empty_table():
    gateway = _gateway(200, _message("", stop_reason="refusal"), [])
    with pytest.raises(AiRefused):
        await gateway.read_statement(HAIKU, Document(b"img", "image/png"), "Copy it.")
