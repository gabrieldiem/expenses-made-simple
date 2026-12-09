"""The Anthropic gateway: what goes over the wire (only ZDR-eligible features), what comes
back, and how the provider's failures are reported."""

import json

import httpx2
import pytest

from clients.anthropic_client import AnthropicGateway, VertexTarget
from dependencies import logger
from services.ai_types import AiCall, Document, Usage
from services.errors import AiBusy, AiKeyRejected, AiRefused

HAIKU = AiCall("sk-ant-test", "claude-haiku-5-5", 16000, "low")


def _message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1000, "output_tokens": 50, "cache_read_input_tokens": 0},
    }


def _gateway(status: int, body: dict, seen: list[httpx2.Request]) -> AnthropicGateway:
    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(status, json=body)

    return AnthropicGateway(logger, transport=httpx2.MockTransport(handle), max_retries=0)


def _body(seen: list[httpx2.Request]) -> dict:
    return json.loads(seen[0].content)


async def test_text_from_a_statement_goes_as_a_plain_text_document_with_low_effort():
    seen: list[httpx2.Request] = []
    gateway = _gateway(200, _message("| Date | Description | Cur | Amount | Kind |"), seen)
    reply = await gateway.read_statement(HAIKU, "05-Dic-25 FARMACITY 215 12.400,00", "Copy it.")
    assert reply.value.startswith("| Date") and reply.usage == Usage(1000, 50)
    body = _body(seen)
    assert seen[0].url.path == "/v1/messages" and "beta" not in seen[0].url.query.decode()
    assert "anthropic-beta" not in seen[0].headers
    assert seen[0].headers["authorization"] == "Bearer sk-ant-test"
    assert (body["model"], body["system"], body["output_config"]) == (
        "claude-haiku-5-5",
        "Copy it.",
        {"effort": "low"},
    )
    assert "fallbacks" not in body and "thread" not in body
    document = body["messages"][0]["content"][0]
    assert document == {
        "type": "document",
        "source": {
            "type": "text",
            "media_type": "text/plain",
            "data": "05-Dic-25 FARMACITY 215 12.400,00",
        },
    }


async def test_a_scan_goes_inline_never_through_the_files_api():
    seen: list[httpx2.Request] = []
    reply = await _gateway(200, _message("| Date |"), seen).read_statement(
        HAIKU, Document(b"%PDF", "application/pdf"), "Copy it."
    )
    block = _body(seen)["messages"][0]["content"][0]
    assert block == {
        "type": "document",
        "source": {"type": "base64", "media_type": "application/pdf", "data": "JVBERg=="},
    }
    assert all("/files" not in str(r.url) for r in seen)
    # The nerd view gets the request as sent and the raw answer, never the file or the key.
    trace = reply.trace
    assert trace is not None and (trace.response, trace.stop_reason) == ("| Date |", "end_turn")
    assert trace.request["system"] == "Copy it." and "JVBERg==" not in json.dumps(trace.request)
    assert trace.request["messages"][0]["content"][0]["source"]["data"] == (
        "[4 bytes of the file, not shown]"
    )
    assert "sk-ant-test" not in json.dumps(trace.request)


async def test_guesses_come_back_structured_with_the_categories_as_an_enum():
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
    reply = await _gateway(200, _message(json.dumps(guesses)), seen).guess_merchants(
        HAIKU, "Who?", ["DLO*RAPPI"], ["dining", "groceries"]
    )
    assert [(g.merchant, g.confidence) for g in reply.value] == [("Rappi", 93)]
    schema = _body(seen)["output_config"]["format"]["schema"]
    assert schema["properties"]["guesses"]["items"]["properties"]["category"]["enum"] == [
        "dining",
        "groceries",
    ]
    assert _body(seen)["messages"][0]["content"] == "Descriptors:\n- DLO*RAPPI"


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, AiKeyRejected), (403, AiKeyRejected), (404, AiKeyRejected), (429, AiBusy)],
)
async def test_provider_failures_become_domain_errors(status, error):
    with pytest.raises(error):
        await _gateway(
            status, {"type": "error", "error": {"type": "x", "message": "no"}}, []
        ).check(HAIKU)


async def test_a_refusal_is_reported_rather_than_read_as_an_empty_table():
    with pytest.raises(AiRefused):
        await _gateway(200, _message("", stop_reason="refusal"), []).read_statement(
            HAIKU, "x", "Copy it."
        )


async def test_on_bedrock_the_same_request_goes_to_aws_with_the_bedrock_key():
    seen: list[httpx2.Request] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=_message("OK"))

    gateway = AnthropicGateway(
        logger,
        base_url="https://bedrock-mantle.us-east-1.api.aws/anthropic",
        transport=httpx2.MockTransport(handle),
        max_retries=0,
    )
    call = AiCall("ABSK-test-key", "anthropic.claude-haiku-5-5", 16000, "low")
    await gateway.read_statement(call, "05-Dic-25 FARMACITY 215 12.400,00", "Copy it.")
    await gateway.check(call)
    assert [str(r.url) for r in seen] == [
        "https://bedrock-mantle.us-east-1.api.aws/anthropic/v1/messages"
    ] * 2
    assert {r.headers["authorization"] for r in seen} == {"Bearer ABSK-test-key"}
    assert _body(seen)["model"] == "anthropic.claude-haiku-5-5"
    check = json.loads(seen[1].content)
    assert check["messages"] == [{"role": "user", "content": "Reply with OK."}]


@pytest.mark.parametrize(
    ("location", "host"),
    [("global", "aiplatform.googleapis.com"), ("us", "aiplatform.us.rep.googleapis.com")],
)
async def test_on_google_cloud_the_request_goes_to_the_projects_claude(location, host):
    seen: list[httpx2.Request] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=_message("| Date |"))

    gateway = AnthropicGateway(
        logger,
        transport=httpx2.MockTransport(handle),
        max_retries=0,
        vertex=VertexTarget("expenses-made-simple", location, access_token="ya29.test"),
    )
    call = AiCall("google-application-default-credentials", "claude-haiku-5-5", 16000, "low")
    await gateway.read_statement(call, "05-Dic-25 FARMACITY 215 12.400,00", "Copy it.")
    await gateway.check(call)
    assert {str(r.url) for r in seen} == {
        f"https://{host}/v1/projects/expenses-made-simple/locations/{location}"
        "/publishers/anthropic/models/claude-haiku-5-5:rawPredict"
    }
    assert seen[0].headers["authorization"] == "Bearer ya29.test"
    assert json.loads(seen[1].content)["messages"] == [
        {"role": "user", "content": "Reply with OK."}
    ]


def _never_read_the_machine(*_args, **_kwargs):
    raise AssertionError("the machine's own Google credentials must never be read")


async def test_without_google_credentials_in_the_env_the_key_is_rejected_and_no_file_is_read(
    monkeypatch,
):
    monkeypatch.setattr("google.auth.default", _never_read_the_machine)
    gateway = AnthropicGateway(logger, max_retries=0, vertex=VertexTarget("p", "global"))
    with pytest.raises(AiKeyRejected):
        await gateway.check(AiCall("x", "claude-haiku-5-5", 16, "low"))


async def test_google_credentials_come_from_the_env_and_are_built_once(monkeypatch):
    # pylint: disable=import-outside-toplevel
    from google.oauth2.credentials import Credentials

    loaded: list[dict] = []

    def load(info, scopes=None, **_kwargs):
        loaded.append(info)
        assert scopes == ["https://www.googleapis.com/auth/cloud-platform"]
        return Credentials(token="ya29.from-env"), None

    monkeypatch.setattr("google.auth.default", _never_read_the_machine)
    monkeypatch.setattr("google.auth.load_credentials_from_dict", load)
    seen: list[httpx2.Request] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json=_message("OK"))

    info = {"type": "service_account", "client_email": "sa@p.iam.gserviceaccount.com"}
    target = VertexTarget("p", "global", credentials=info)
    assert "service_account" not in repr(target)
    gateway = AnthropicGateway(
        logger, transport=httpx2.MockTransport(handle), max_retries=0, vertex=target
    )
    for _ in range(2):
        await gateway.check(AiCall("x", "claude-haiku-5-5", 16, "low"))
    assert loaded == [info]
    assert {r.headers["authorization"] for r in seen} == {"Bearer ya29.from-env"}
