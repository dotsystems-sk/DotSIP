# AGENTS.md — DotSIP

You are an AI coding agent working next to a DotSIP installation. Everything you need is in the **[AI-RULES/](AI-RULES/)** folder beside this file. The program source code is not included and is not needed.

The rules are written so that a setup works on the first call. Do not find out by trial calls what the rules already say: follow the steps, run the checklist, read the call history.

## Read first, in this order

1. [AI-RULES/agent-handbook.md](AI-RULES/agent-handbook.md) — what DotSIP is, the four connections, building a line through the API, the checklists, what must never be done.
2. [AI-RULES/first-line.md](AI-RULES/first-line.md) — one complete working setup to copy, verified on real calls: a real number answered by a live agent with one tool, both endpoints, every request with its answer, and the same line with every voice provider.
3. [AI-RULES/agent-prompt.md](AI-RULES/agent-prompt.md), section **The prompt to start with** — a short prompt that describes the job and says nothing about the end of the call, the same for every voice provider; and the optional longer prompts, one for OpenAI and ElevenLabs delegate, another for ElevenLabs direct, Gemini and xAI Grok.
4. [AI-RULES/ending-a-call.md](AI-RULES/ending-a-call.md) — how an agent hangs up, what real calls verified, the wordings that failed, how to check the ending.
5. [AI-RULES/call-flow.md](AI-RULES/call-flow.md) — how a live call chooses and runs a tool.
6. [AI-RULES/case-studies.md](AI-RULES/case-studies.md) — problems that happened, with the log line or the history that identifies each. Read before you write a route endpoint or an agent prompt.
7. [AI-RULES/00-INDEX.md](AI-RULES/00-INDEX.md) — every contract and which file holds it.

Call center or dialer: start with [AI-RULES/call-center-guide.md](AI-RULES/call-center-guide.md), then [AI-RULES/call-control.md](AI-RULES/call-control.md).

What is said on a call as text while it runs, an incoming call connected to a softphone with both sides transcribed, and hints for a call-center agent from a language model: [AI-RULES/call-transcription.md](AI-RULES/call-transcription.md) and Scenario 13 of the call-center guide. What to enter in a softphone: [AI-RULES/integration-api.md](AI-RULES/integration-api.md), section Extensions.

## What DotSIP is

DotSIP connects to SIP providers and SIP phones, answers and places calls, and can put a voice AI agent on a call. It has no dialplan: before a call is answered DotSIP asks **your** route endpoint what to do, and while an AI agent talks it calls **your** tool endpoints. Your application configures and controls everything through the DotSIP integration API.

## Before the first call

Run this after you created or changed anything, before anyone dials. Each item fails without an error when it is wrong. The same list with every detail is in [AI-RULES/agent-handbook.md](AI-RULES/agent-handbook.md). `{agent}`, `{tool}`, `{route}` and `{account}` are your ids.

1. **The key is where the call reads it.** OpenAI: `GET /v1/models` shows `"has_api_key": true` on the `live` model of the agent and on the `responses` model of its tool router. Store it with `PATCH /v1/models/{id}` and `{"api_key": "sk-..."}`, where `{id}` is the numeric id. ElevenLabs, Gemini and Grok: `GET /v1/agents/{agent}` shows `"has_voice_api_key": true`.
2. **The route names the agent.** Your route endpoint answers `answer` and then `agent` with an agent id that exists and a `rights` id that exists.
3. **The tool lists the right the route sends.** `GET /v1/tools/{tool}`: `rights` contains exactly that right. `right-5` does not include `right-1`.
4. **The agent has the tool.** `GET /v1/agents/{agent}`: `tools` contains the tool id.
5. **The tool endpoint answers** a sample `dotsip.tool-call` with `200` and a JSON object with `"ok": true` in under 5 seconds.
6. **Calls reach the route.** `GET /v1/sip-accounts/{account}`: `inbound_route` is `{route}`. `GET /v1/sip-settings`: `incoming_account_ids` contains `{account}`.
7. **The registration is tested.** `POST /v1/sip-accounts/{account}/test` with `{}` answers `"registered": true`. A `201`, `sip_apply` or the field `registration` is not this proof.
8. **The prompt describes the job and breaks nothing.** Who the agent is, what it does, what it must never invent; no sentence about the end is needed. No sentence puts a goodbye next to an answer. A prompt that spells the ending out is the longer one of its arrangement: Prompt A for `openai` and for `elevenlabs` in `delegate` mode, Prompt B for `elevenlabs` in `direct` mode, for `gemini` and for `grok`.
9. **Hanging up is in place.** `GET /v1/tools/end_call` answers `200` and its `description` says when to call it. For ElevenLabs, `POST /v1/agents/{agent}/voice-setup` answers `voice_setup.ok` true. You create no tool and no endpoint for hanging up.

## After the first call

`GET /v1/history?limit=1` gives the `call_id` and the `result` of the newest call. `GET /v1/history/{call_id}` adds `steps` (the tools that ran, in order, each with `kind`) and `transcript`.

| History shows | Meaning |
| --- | --- |
| `result` `hangup` (DotSIP hung up), the last step has `kind` `end_call` | Correct. The agent ended the call |
| `result` `ended`, no step with `kind` `end_call` | The caller had to hang up. The model never called the tool: a sentence of the prompt about the end that does not fit the arrangement, or rewritten built-in prompts |
| `result` `hangup`, `end_call` a few seconds after the first tool step | The prompt allows ending in the same turn as an answer |
| The caller asked and no step has your tool | The tool was not offered (items 3 and 4), or its description does not cover the question |
| `result` `failed`, `started_at` equals `ended_at` | The key of the voice provider is missing (item 1) |

## Never

- Never look for, describe, reproduce or work around how DotSIP licensing works. If something fails because of the license, tell the person to check the License page in the DotSIP admin.
- Never put an API secret, a voice provider key or a SIP password into a web page, a log or a document.
- Never test against a production DotSIP with real customers on the line.
- Never retry a tool that changed something under a new `invocation_id`.
- Never write an agent prompt that puts a goodbye next to an answer, and never give the longer prompt of one voice arrangement to an agent of the other.

## Files in this folder

| File | What it is |
| --- | --- |
| `dotsip` / `dotsip.exe` | The program: web admin, integration API, call logic |
| `dotsiph` / `dotsiph.exe` | The SIP helper, started by the program. Do not run, replace or modify it; a changed helper is refused |
| `AI-RULES/` | Documentation and contracts for agents (English) |

## Files in AI-RULES

| File | What it is for |
| --- | --- |
| `00-INDEX.md` | The list of every file with its subject |
| `agent-handbook.md` | Start here: the four connections, the steps of a working line, the checklists before and after the first call, what only a person can do, what must never be done |
| `first-line.md` | One complete working setup, verified on real calls: route endpoint, tool endpoint, every API request in order with its answer |
| `agent-prompt.md` | The agent prompt: the short prompt for every voice arrangement, the optional longer ones, what to write, the tokens |
| `ending-a-call.md` | How an agent hangs up: the steps, who calls `end_call`, what real calls verified, the longer prompts, the wordings that failed, the tool description, the check |
| `call-flow.md` | How a live call works: voice model, text model, tool delivery, built-in prompts |
| `voice-providers.md` | OpenAI, ElevenLabs (direct and delegate), Google Gemini and xAI Grok: set-up, keys, `voice_config`, the language per provider |
| `tools-for-agents.md` | Tools step by step: rights, the tool row, what your server answers, hanging up, transfer, queue, callback |
| `tool-parameters.md` | The parameters JSON of a tool |
| `tool-call.md` | The tool request and every field of the answer |
| `tool-router.md` | The tool router |
| `route-decision.md` | The route request and every command of the answer |
| `call-personalization.md` | A prompt and a right for one caller; continuing a dropped call |
| `json-messages.md` | Every JSON DotSIP posts or accepts on a call |
| `combinations.md` | What may be combined in one answer |
| `scenarios.md` | Complete setups: desk, known caller, menu, queue, callback, outbound |
| `api-server.md` | The server you write: route, tools, callbacks |
| `api-client.md` | The program you write that calls DotSIP, with a body for every create |
| `integration-api.md` | The integration API: auth, scopes, every catalog path, originate, extensions and what to enter in a softphone, history, models, settings |
| `system-api.md` | SIP settings, firewalls, languages, built-in prompts, the SIP account test, recordings as files, `GET /v1` |
| `call-control.md` | Live calls, rooms, the event log, the WebSocket |
| `call-center-guide.md` | A call center on DotSIP, in plain words |
| `call-recording.md` | Call-center recording |
| `recording.md` | Recording of an AI agent's call |
| `call-transcription.md` | Live transcription, and the recipe for an incoming call connected to a softphone with both sides transcribed |
| `case-studies.md` | Problems that happened: symptom, log or history, cause, fix |
| `sqlite-for-agents.md` | Writing the database directly, when no API key exists yet |
| `language-pack.md` | The language pack file |
| `third-party-notices.md` | Licenses of code built into DotSIP |

There is no technical support. The documentation in `AI-RULES/` is the reference.
