# The AI and statement imports

Why the pipeline is split the way it is, and the traps around it. The rules themselves are in [PRODUCT.md](../PRODUCT.md#statement-imports).

## Two small jobs instead of one big one

A statement goes through two model calls with different jobs:

- **Reading** (`AiGateway.read_statement`): the PDF or picture goes in, a markdown table comes out. The prompt forbids interpretation. This is the expensive part (a whole document of input), so it runs on a small vision model (Haiku 5.5 by default) at low effort.
- **Understanding merchants** (`AiGateway.guess_merchants`): only the descriptors memory doesn't know, all in one request, with structured output (a JSON schema with the category as an enum). Most imports after the first few send few or none, because memory answers.

A third call, **the assistant** (`AiGateway.assist`), comes after both: see below.

Keeping the model to copying means the api can check everything that matters: dates, amounts, currencies and duplicates are parsed in `services/markdown_table.py`, not trusted from the model. A model that adds up a column or fixes a date wrongly can't corrupt totals.

## Prompts are built in one place and shown

`services/prompts.py` builds both prompts as segments, marking the ones that came from the person (profile, threshold, rules, confirmed merchants). `GET /api/ai/prompts/{kind}` returns those same segments, and Settings renders them. If you change what a prompt says, change it there and nowhere else; the preview follows. The prompts are in English for every person; the merchant model writes its reasons in the person's language.

The merchant prompt lists up to `ai.known_merchants_in_prompt` confirmed merchants, most used first, so the model reuses their names for close variants. The descriptors to identify go in the user turn, keeping the system prompt stable between imports.

## The assistant proposes, the api decides

The assistant gets the whole import (in the last message, rebuilt for every request so it sees the lines after changes already applied) and a system prompt with the person's categories, cards, rules and confirmed merchants. It answers with strict JSON: a message, actions and questions. Every action is checked in `services/import_assistant.py` before it's shown (its lines exist and aren't duplicates, its category or card is theirs or is created in the same answer; plain names are resolved to ids), and repeats of changes already on screen are dropped. Only actions the person applies run, through `ImportEditor`, the same code their own edits use, so the two can't disagree.

Traps:

- The conversation lives in the pending import, in memory, like the rest of it. Earlier answers go back to the model as the JSON they were, so it knows what it already proposed.
- Its first look runs right after matching in the same background job. On a server without AI it's skipped quietly; a failure is a `notice` on the conversation, never on the import.
- Logs say how many actions were dropped and their types, never their values: those can be the person's words.
- The web describes actions from their type and values with its own copy; only the message, the questions and each `why` are the model's prose.

## The nerd view

Every gateway method returns a `Trace` with its `Reply`: the request body as the client built it and the model's raw text, plus stop reason, request id, the model that answered, cached tokens and time. The reader and the assistant keep one `Inference` per call on the pending import, and `GET /api/imports/{id}/inferences` returns them to its owner.

Traps:

- The trace is built from the body the client really sent, so it can't drift from the request. `services/ai_trace.redacted` swaps inline files (a base64 `data` block, a `data:` URL) for their size; text pulled out of a PDF stays, since that's what the model read. The key travels in a header and never appears in a body.
- Traces hold the person's prompts and statement lines, so they follow the same rule as everything else on a pending import: memory only, gone on add or discard, never logged. Don't copy them into `ai_usage` or a log line.
- A gateway may return no trace; the web says so instead of showing an empty prompt.

## Background reading

Reading a statement takes from a few seconds to a minute, longer than a request should hold a connection (and nginx's 30 s proxy timeout). The upload stores the file in the import row and answers 202; `ImportJobs.read` runs after the response in a session of its own and moves the import through `reading → matching → ready` (or `failed` with a code). The web polls `GET /api/imports/{id}` every 1.2 s while it's reading.

Traps:

- The request's session is closed by the time the job runs. Never pass it, or anything loaded through it, into the job; pass the import id.
- A domain error ends the import as `failed` with a code from `import_reader.FAILURE_CODES`. Anything else is logged with its stack and the import stays in `reading` until it's discarded or cleaned up after `imports.keep_days`.
- With more than one uvicorn worker, a crashed worker loses its job. That's acceptable at this scale; a queue would be the fix if it ever matters.
- Tests replace `get_import_jobs` so reading happens inline in the test's transaction, before the upload answers.

## Providers and keys

- Every AI call goes through `AiGateway` (`services/ai_types.py`). `clients/anthropic_client.py` is the only file that imports a provider SDK. It maps the SDK's typed errors to domain errors (key refused, busy or out of credit, unavailable, request rejected, refused) so the web can say what to do.
- Sonnet and Opus requests carry server-side refusal fallbacks (`fallbacks: "default"`); Haiku has none. Which models get them is data (`resources/ai_providers.json`).
- **Test** in Settings looks the model up with the key (`models.retrieve`), which spends no tokens.
- A key a person saves is sealed with Fernet under a key derived from `ENCRYPTION_SECRET` (`services/secret_box.py`) and only its last four characters are ever returned. Changing `ENCRYPTION_SECRET` makes saved keys unreadable; Settings then asks to paste the key again.
- `ANTHROPIC_API_KEY` is a server-wide fallback for people without their own key. On a public server, pair it with `ALLOWED_EMAILS`, or anyone who signs in spends it.

## Adding a provider

1. A gateway in `clients/` implementing `AiGateway`, mapping that SDK's errors to the same domain errors.
2. Register it in `dependencies.ai_gateways`.
3. Its models in `resources/ai_providers.json` (id, label, tier, whether to send fallbacks).
4. A server-wide key variable, if wanted, in `settings.py`, `.env.example` and both compose files.

## Cost

Each import costs one reading call (the document's tokens plus the table) and at most one merchant call per 60 unknown descriptors. Nothing else in the app calls the AI. Merchant memory, rules and the threshold exist partly to keep the second call small.
