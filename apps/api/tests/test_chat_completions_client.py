"""The Chat Completions gateway (Kimi K2.5 on Bedrock): what goes over the wire, what comes
back, and how the host's failures are reported."""

import io
import json

import httpx2
import pytest
from PIL import Image

from clients.chat_completions_client import ChatCompletionsGateway
from dependencies import logger
from services.ai_types import AiCall, Document, Usage
from services.errors import AiBusy, AiKeyRejected, AiRefused, AiRequestRejected
from tests.files import scanned_pdf

KIMI = AiCall("ABSK-test", "moonshotai.kimi-k2.5", 16000, "low")
BASE = "https://bedrock-mantle.us-east-1.api.aws/v1"


def _answer(text: str, finish: str = "stop") -> dict:
    return {
        "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 1200, "completion_tokens": 80},
    }


def _gateway(status: int, body: dict, seen: list[httpx2.Request]) -> ChatCompletionsGateway:
    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(status, json=body)

    return ChatCompletionsGateway(
        logger, BASE, transport=httpx2.MockTransport(handle), max_retries=0, retry_delay=0
    )


def _photo_pdf() -> bytes:
    """A scan: one JPEG picture per page."""
    out = io.BytesIO()
    pages = [Image.new("RGB", (200, 280), color) for color in ("white", "#eeeeee")]
    pages[0].save(out, format="PDF", save_all=True, append_images=pages[1:])
    return out.getvalue()


async def test_statement_text_goes_with_the_system_prompt_to_bedrock_with_the_key():
    seen: list[httpx2.Request] = []
    reply = await _gateway(200, _answer("| Date |"), seen).read_statement(
        KIMI, "05-Dic-25 FARMACITY 215 12.400,00", "Copy it."
    )
    assert reply.value == "| Date |" and reply.usage == Usage(1200, 80)
    assert str(seen[0].url) == f"{BASE}/chat/completions"
    assert seen[0].headers["authorization"] == "Bearer ABSK-test"
    body = json.loads(seen[0].content)
    assert body["model"] == "moonshotai.kimi-k2.5" and body["max_tokens"] == 16000
    assert body["temperature"] == 0  # the same statement reads the same way every time
    assert body["messages"][0] == {"role": "system", "content": "Copy it."}
    assert "FARMACITY 215" in body["messages"][1]["content"][0]["text"]
    assert "store" not in body and "stream" not in body


async def test_a_photo_goes_inline_and_a_scan_goes_as_its_page_pictures():
    seen: list[httpx2.Request] = []
    gateway = _gateway(200, _answer("| Date |"), seen)
    reply = await gateway.read_statement(KIMI, Document(b"\x89PNG...", "image/png"), "Copy it.")
    await gateway.read_statement(KIMI, Document(_photo_pdf(), "application/pdf"), "Copy it.")
    photo = json.loads(seen[0].content)["messages"][1]["content"][0]
    assert photo["image_url"]["url"].startswith("data:image/png;base64,")
    # The nerd view gets the request as sent and the raw answer, never the picture or the key.
    assert reply.trace is not None and reply.trace.response == "| Date |"
    shown = reply.trace.request["messages"][1]["content"][0]["image_url"]["url"]
    assert shown.startswith("data:image/png;base64,[") and "ABSK-test" not in json.dumps(
        reply.trace.request
    )
    scan_parts = json.loads(seen[1].content)["messages"][1]["content"]
    pictures = [p for p in scan_parts if p["type"] == "image_url"]
    assert len(pictures) == 2
    assert all(p["image_url"]["url"].startswith("data:image/jpeg;base64,") for p in pictures)


async def test_a_pdf_without_pictures_is_refused_before_anything_is_sent():
    seen: list[httpx2.Request] = []
    with pytest.raises(AiRequestRejected):
        await _gateway(200, _answer(""), seen).read_statement(
            KIMI, Document(scanned_pdf(), "application/pdf"), "Copy it."
        )
    assert seen == []


async def test_guesses_come_back_through_a_strict_schema_with_the_categories_as_an_enum():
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
    reply = await _gateway(200, _answer(json.dumps(guesses)), seen).guess_merchants(
        KIMI, "Who?", ["DLO*RAPPI"], ["dining", "groceries"]
    )
    assert [(g.merchant, g.confidence) for g in reply.value] == [("Rappi", 93)]
    response_format = json.loads(seen[0].content)["response_format"]
    assert response_format["json_schema"]["strict"] is True
    schema = response_format["json_schema"]["schema"]
    assert schema["properties"]["guesses"]["items"]["properties"]["category"]["enum"] == [
        "dining",
        "groceries",
    ]


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, AiKeyRejected), (403, AiKeyRejected), (404, AiKeyRejected), (429, AiBusy)],
)
async def test_host_failures_become_domain_errors(status, error):
    with pytest.raises(error):
        await _gateway(status, {"message": "not available for this account"}, []).check(KIMI)


async def test_a_filtered_answer_is_a_refusal_not_an_empty_table():
    with pytest.raises(AiRefused):
        await _gateway(200, _answer("", "content_filter"), []).read_statement(KIMI, "x", "Copy it.")
