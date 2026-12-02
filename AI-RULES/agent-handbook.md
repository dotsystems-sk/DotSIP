# Handbook for AI agents: build on DotSIP without its source code

Read this file first. It is written for an AI coding agent that has only the two DotSIP binaries, this folder, and a person who can click in the admin. With it you can configure DotSIP, write the server DotSIP calls, and write the program that calls DotSIP. Every detail is in the file each section links to; this page tells you which file, in which order, what to check before the first call, and what must never be done.

The aim is a setup that works on the first call. Do not find out by trial calls what these pages already say. Follow the steps, run the list in **Before the first call**, and read the call history as **After the first call** shows.

## What DotSIP is, in one paragraph

DotSIP connects to SIP providers (trunks, GSM gateways) and to SIP phones, answers and places calls, and can put a voice AI agent on a call. It has no dialplan. Every decision about a call is made by **your** server: before a call is answered DotSIP asks your route endpoint what to do, and while an AI agent talks, DotSIP asks your tool endpoints to do the work. Your own application controls calls, rooms, recordings and the configuration through the DotSIP integration API.

## The four connections

| # | Who calls whom | Transport | What it is for | Contract |
| --- | --- | --- | --- | --- |
| 1 | DotSIP → your **route endpoint** | `http`, `https`, `ws` or `wss` | One question per call: answer with an agent, forward, put in a queue, play, gather digits, hang up | [route-decision.md](route-decision.md) |
| 2 | DotSIP → your **tool endpoints** | `http`, `https`, `ws` or `wss` | One request each time the AI agent uses a tool; your answer is what the agent says or does | [tool-call.md](tool-call.md), [api-server.md](api-server.md) |
| 3 | Your **application** → DotSIP integration API | `http` or `https` on the API key's port | Configure everything, place calls, control live calls, read events, history and recordings | [integration-api.md](integration-api.md), [call-control.md](call-control.md) |
| 4 | Your **application** ↔ DotSIP WebSocket `/v1/ws` | `ws` or `wss` on the same port | The same call control as 3, plus a live stream of call events | [call-control.md](call-control.md) section WebSocket |

Connections 1 and 2 are servers **you write**. DotSIP is their client. Connections 3 and 4 are DotSIP's server; **your** program is the client.

### How DotSIP calls your endpoints (1 and 2)

- **HTTP**: one `POST` with a UTF-8 JSON body, `Content-Type: application/json; charset=utf-8`, `Accept: application/json`, `User-Agent: DotSIP-Route/1`. Answer `200` with one JSON object.
- **WebSocket**: DotSIP opens the connection, sends one text message with the same JSON, reads one text message back, and closes. No ping, no second message. Keep no state on the socket.
- **Redirects are not followed.** A `3xx` is a failure.
- **Size**: the request is at most 1 MiB, your answer at most 64 KB.
- **Time**: a route answer within the route row's `timeout_ms` (default 5000 ms); a tool answer within 5 seconds. Late is the same as failed.
- **TLS**: `https` and `wss` check the certificate. A route row can turn the check off with `verify_ssl` false, for a test only.
- **Repeats**: a tool request carries `invocation_id` (also as the HTTP header `Idempotency-Key`) and `tool_call_id`. The same id can arrive twice after a network error; return the same result and do not do the work twice.
- **Failure**: a timeout, a transport error or a body that is not a JSON object. On a route this runs the route row's failover; on a tool the agent is told the tool failed.

### How your program calls DotSIP (3 and 4)

- The operator creates an API key in the admin, page **API**, chooses its port and bind, turns it on and copies the secret once.
- Every request sends `Authorization: Bearer <secret>` (or `X-Api-Key: <secret>`).
- A key can be limited to scopes. The list and what each one allows is in [integration-api.md](integration-api.md) section Scopes.
- Start with `GET /v1`: it lists every path of this installation and the scope each method needs. If a path you need answers `403`, the key lacks that scope; ask the operator to tick it. You cannot create keys, admin users or a license; a person does that in the admin.
- A refused request (`400`, `409`) stores nothing. Read `error` and `field`, fix the body, send it again.
- The admin site (port 9080 by default) is for people and does not accept the key.
- A new installation has no database and no administrator. A person creates both on the first start: in a setup window on Windows (`dotsip.exe`), in the console on Linux (`./dotsip --nogui run`). Until then nothing else starts and port 9080 shows only a page saying the setup is waiting. You cannot do this step through the API.

## Build a working line, step by step, through the API only

This is the order that works. Each step is one request to the integration API. The complete example, with both endpoints and every answer, is [first-line.md](first-line.md). Bodies and every field are in [integration-api.md](integration-api.md) and [api-client.md](api-client.md); the voice part is in [voice-providers.md](voice-providers.md).

1. **Rights.** `GET /v1/rights`. `right-1` to `right-5` exist and `right-1` is the default. They are labels, not ranks: `right-5` does not include `right-1`. Decide which right your route endpoint gives a caller. The examples use `right-1`.
2. **Your route endpoint** (connection 1). It answers a call with:
   ```json
   {"format_version": 2,
    "commands": [{"do": "answer"}, {"do": "agent", "agent": "<agent id>", "rights": "right-1"}]}
   ```
3. **A route.** `POST /v1/routes` with the URL of that endpoint.
4. **Your tool endpoint** (connection 2). It answers a `dotsip.tool-call` with a JSON object, for example `{"ok": true, "message": "The light in the kitchen is on."}`. The whole object is given to the agent.
5. **Tools.** `POST /v1/tools` for each action your server can do: id, a description the model reads, JSON-schema parameters, the endpoint URL, and `rights` with the right from step 1. A tool is offered on a call only when the agent lists it **and** the tool lists the exact right of the call. How to write parameters the model fills correctly: [tool-parameters.md](tool-parameters.md). Do not create a tool for hanging up: `end_call` exists.
6. **The key on the model.** For an OpenAI voice, and for ElevenLabs in delegate mode, the OpenAI key is stored on the model, never on the agent. `GET /v1/models` lists the models. `PATCH /v1/models/{id}` with `{"api_key": "sk-..."}` stores the key; `{id}` is the numeric `id` from the list, and the request needs the scope `credentials:write`. Do it for the `live` model the agent will use and for the `responses` model of the tool router. The answer must show `"has_api_key": true`.
7. **An agent.** `POST /v1/agents` with `tools`, `prompt`, and the voice: `voice_provider` `openai`, `elevenlabs`, `gemini` or `grok`, `voice_api_key` for ElevenLabs, Google or xAI, and `voice_config`. `live_model` is needed for `openai` only. An OpenAI agent's `voice_config` takes only `first_message` and `language`; any other key, `voice` for example, is refused with `400`. Without `language` an OpenAI agent speaks the installation's `voice_language` (`GET /v1/languages`, [system-api.md](system-api.md)). For ElevenLabs the answer has `voice_setup`; `ok` true means the ElevenLabs agent is ready. Take the prompt from [agent-prompt.md](agent-prompt.md), section **The prompt to start with**: a few sentences that describe the job, with nothing about tools or the end of the call. The same short prompt serves every voice arrangement; it was verified on real calls with OpenAI, ElevenLabs delegate and direct, Gemini and Grok. The longer prompts of that page, which spell the ending out, are optional and differ by arrangement.
8. **A SIP account.** `POST /v1/sip-accounts` for the provider's number or the GSM gateway, with `inbound_route` set to the route of step 3. Its password is write-only. A provider's number and a GSM gateway are the same to DotSIP: both are SIP accounts.
9. **Incoming calls.** `PATCH /v1/sip-settings` with `incoming_account_ids` that contains the account. The field replaces the stored list: read it with `GET /v1/sip-settings` and send the old ids too. Needs the scope `system:write`.
10. **The checklist** below, then the first call, then the check after it.

Every agent can hang up. `end_call` is offered on every call, whatever tools the agent lists and whatever right the route gave, and DotSIP confirms it itself. You create nothing for it, tick nothing, and your server receives nothing. Speaking a goodbye does not end a call: the model must call `end_call`. The built-in prompts and the description of `end_call` make it do so; an agent prompt with no sentence about the end is enough. The whole subject, with the optional longer prompts and the wordings that failed, is [ending-a-call.md](ending-a-call.md).

The order matters only where one row names another: a route before a SIP account that points at it, a tool before an agent that lists it, a model before an agent that uses it. A change of an agent, a tool, a route, a right or a model applies to the next call. Nothing is restarted.

## Before the first call

Run this list after you created or changed anything, and before anyone dials. Every item is something that failed on a real installation or that fails without an error. `{agent}`, `{tool}`, `{route}` and `{account}` are your ids.

1. **The key is where the call reads it.** `GET /v1/agents/{agent}` gives `voice_provider`, `live_model` and `router_id`.
   - OpenAI voice: `GET /v1/models/{live_model}` must show `"has_api_key": true`. `GET /v1/routers/{router_id}` gives `model_id`, the text model; `GET /v1/models/{model_id}` must show `"role": "responses"` and `"has_api_key": true`. When `model_id` is empty, an OpenAI voice uses the program's default text model, and ElevenLabs in delegate mode has none. Only a person can set it on the built-in router, in the admin, page **Tool routers**.
   - ElevenLabs, Gemini or Grok voice: `GET /v1/agents/{agent}` must show `"has_voice_api_key": true`. ElevenLabs in delegate mode also needs the OpenAI key on the models, as above. For ElevenLabs, `POST /v1/agents/{agent}/voice-setup` must answer `200` with `voice_setup.ok` true.
   - To fix: `PATCH /v1/models/{id}` with `{"api_key": "sk-..."}`, where `{id}` is the numeric `id` from `GET /v1/models`. The agent field `token` is not the key.
   - Without the key the call rings and drops, and the history shows `"result": "failed"`. For an OpenAI agent the log has `model.account agent={agent} missing_key` and `call.reject call_id=... reason=voice_unavailable`. For an ElevenLabs, Gemini or Grok agent read `has_voice_api_key`; the `missing_key` line is not written for them from version 0.2.1 (0.2.0 wrote it on every Grok call, where it means nothing).
2. **The route names the agent.** POST a sample `dotsip.route` to your route URL (the body is in [first-line.md](first-line.md)). The answer must be one JSON object with `answer` and then `agent`. Its `agent` must be an id for which `GET /v1/agents/{agent}` answers `200`. Its `rights` must be an id in `GET /v1/rights`. An unknown right gives the call none of your tools.
3. **The tool lists the right the route sends.** `GET /v1/tools/{tool}`: `rights` must contain exactly the id from item 2. `right-5` does not include `right-1`. To fix: `PATCH /v1/tools/{tool}` with `{"rights": ["right-1"]}`; the list replaces the stored one.
4. **The agent has the tool.** `GET /v1/agents/{agent}`: `tools` must contain the tool id. A tool that is not listed does not exist for the agent, whatever the prompt says.
5. **The tool endpoint answers.** POST a sample `dotsip.tool-call` to the tool's `endpoint`. The answer must be `200`, one JSON object with `"ok": true`, in under 5 seconds. If you pointed `end_call` at your own endpoint, POST `"tool": "end_call"` too: the answer must be `{"ok": true, "result": {"reason": "goodbye"}}`.
6. **Calls reach the route.** `GET /v1/sip-accounts/{account}`: `inbound_route` is `{route}`, `enabled` and `incoming` are `true`. `GET /v1/sip-settings`: `incoming_account_ids` contains `{account}`.
7. **The registration is tested, not assumed.** `POST /v1/sip-accounts/{account}/test` with the body `{}`. The answer must show `"registered": true`. The test always answers `200`; with `"registered": false` read `result` and `summary`. A `201` on the create, `sip_apply` `applied`, or one read of the field `registration` is not this proof.
8. **The prompt describes the job and breaks nothing.** `GET /v1/agents/{agent}`: `prompt` says who the agent is, what it does for callers and what it must never invent ([agent-prompt.md](agent-prompt.md), section The prompt to start with). It must not contain a sentence that puts a goodbye next to an answer, such as "One short farewell, then the call ends.", nor one that tells the agent to say goodbye first. If it spells the ending out, it is the longer prompt of the arrangement: Prompt A for `openai` and for `elevenlabs` in `delegate` mode, Prompt B for `elevenlabs` in `direct` mode, for `gemini` and for `grok`. `GET /v1/builtin-prompts` still has the section `# ENDING THE CALL` in both texts.
9. **Hanging up is in place.** `GET /v1/tools/end_call` must answer `200`, and its `description` must say when to call it, not only "End the call." For an ElevenLabs agent, `POST /v1/agents/{agent}/voice-setup` must answer `200` with `voice_setup.ok` true; in direct mode `voice_setup.tools` lists `end_call`. You create no tool and no endpoint for hanging up. The whole subject is [ending-a-call.md](ending-a-call.md).

## After the first call

One test call, then read what happened. Do not judge the call by ear alone. The requests need the scope `recordings:read`.

1. `GET /v1/history?limit=1` returns the newest finished call. Note its `call_id` and `result`.
2. `GET /v1/history/{call_id}` adds `steps` and `transcript`. The list in step 1 does not carry them. `steps` lists the tools that ran, in order; each step has `ts` (the time, UTC) and `kind` (the tool id). `transcript` is what was said, one line for each turn. It is empty when transcripts are switched off (`history_transcripts` in `/v1/settings`).
3. Compare with this table.

| History shows | Meaning | What to do |
| --- | --- | --- |
| One step for each thing the caller asked, the last step has `kind` `end_call`, `result` is `hangup` | Correct. The agent used the tools and ended the call | Nothing |
| `result` `failed`, and `started_at` equals `ended_at` | The agent never started: the key of the voice provider is missing | Item 1 of the checklist |
| No new item at all | The call did not reach DotSIP or the route | Items 2, 6 and 7. `GET /v1/events` and the log say why |
| `result` `ringing` and no `ended_at` | The call was cut when SIP was reloaded | Do not change a SIP account or the SIP settings while a test call is up. Call again |
| The caller asked, and `steps` does not have the tool | The tool was not offered, its description does not cover the question, or the prompt tells the agent to answer from itself | Items 3, 4 and 8, and the tool's description ([case-studies.md](case-studies.md), entry 11) |
| `result` is `ended` and no step has `kind` `end_call` | The caller had to hang up. The model never called the tool | A sentence about the end in the prompt that does not fit the arrangement, rewritten built-in prompts, or a shortened description of `end_call`: [ending-a-call.md](ending-a-call.md) |
| `result` is `hangup`, and `end_call` comes a few seconds after the first tool step | The agent hung up too early. The prompt allows ending in the same turn as an answer | Remove the sentence that puts a goodbye next to an answer |

For an incoming call `result` is `hangup` when DotSIP ended the call (the agent did when the last step is `end_call`) and `ended` when the caller did. The transcript lines start with `Caller:` and `Agent:`. The log is the file `dotsip.log` in the log folder: `logs` in the program folder, unless `logging_dir` was changed. Search it for the `call_id`. Each row of the table is a case in [case-studies.md](case-studies.md), with its log lines.

## What the API can change, and what only a person in the admin can

| Through the API | Only in the admin |
| --- | --- |
| Models and their OpenAI keys, tools, tool routers, rights, agents and their voice keys, routes, groups, SIP phones, SIP accounts and their passwords | Admin users, passwords and two-factor login |
| Settings: SIP network behaviour, call recordings, agent recording, call history and transcripts, live transcription (`/v1/settings`) | API keys themselves, with their port, bind and firewall: a key cannot create, change or reveal a key |
| With the scope `system:write`: SIP settings, the web firewall and the SIP firewall, languages, the built-in prompts, the admin's port and bind, logging ([system-api.md](system-api.md)) | The license |
| Calls, rooms, recordings, live transcription, events, history, callbacks | The prompt and the text model of the built-in tool router; the command that runs after a recording |

The right column is deliberate. An API key must not be able to lock people out, give itself more rights, or run a program on the computer.

## When to write SQLite instead

Prefer the API: it validates every value and the running DotSIP sees the change at once. Write the SQLite file only when DotSIP is installed but no API key exists yet, and only as [sqlite-for-agents.md](sqlite-for-agents.md) shows. Rules:

- Stop DotSIP, or write only tables that file names, one short transaction at a time.
- Never write the `secrets` table. Passwords and keys there are encrypted with a key that lives outside the database; a plaintext value does not work and breaks nothing but itself. Set keys and passwords through the API or the admin.
- Never copy a database from one computer to another to "install" it. The encrypted values do not open on another computer.

## Never

- **Never look for, describe, reproduce or work around how DotSIP licensing works**, in code, in documents you write, or in answers to a user. If something fails because of the license, tell the person to check the License page in the admin. There is nothing in this folder about it on purpose.
- Never put an API secret, an OpenAI, ElevenLabs or Google key, or a SIP password into a web page a browser loads, into a log, or into a document. Keep them on your server.
- Never test against a production DotSIP with real customers on the line. Use a second installation, or a SIP phone of your own and the admin **Playground**.
- Never retry a tool that changed something (a booking, a payment, a switch) under a new `invocation_id`. Use the same id; that is what makes a repeat safe.
- Never write an agent prompt that puts a goodbye next to an answer, and never give the longer prompt of one voice arrangement to an agent of the other. See [agent-prompt.md](agent-prompt.md) and [ending-a-call.md](ending-a-call.md).

## Common pitfalls

[case-studies.md](case-studies.md) lists set-up problems that happened, each with what was done, what happened, the log line or the history that identifies it, and the rule. Read it before you write a route endpoint or an agent prompt.

## Where each detail is

| You want | Read |
| --- | --- |
| One complete setup to copy: both endpoints, every request and answer | [first-line.md](first-line.md) |
| The agent prompt: the short one for every voice arrangement, and the optional longer ones | [agent-prompt.md](agent-prompt.md) |
| How an agent hangs up, the wordings that failed, how to check an ending | [ending-a-call.md](ending-a-call.md) |
| How a live call works: voice model, text model, tool delivery, built-in prompts | [call-flow.md](call-flow.md) |
| Which voice provider and how to set it up, click by click | [voice-providers.md](voice-providers.md) |
| Tools, rights, hanging up, what a tool answer can do | [tools-for-agents.md](tools-for-agents.md) |
| Every field of the route request and every command of the answer | [route-decision.md](route-decision.md) |
| A different prompt or right for one caller, continuing a dropped call | [call-personalization.md](call-personalization.md) |
| Every field of the tool request and what the answer can do (transfer, queue, callback) | [tool-call.md](tool-call.md) |
| The server you write, with examples | [api-server.md](api-server.md) |
| The client you write, with a body for every create | [api-client.md](api-client.md) |
| Every path of the integration API | [integration-api.md](integration-api.md) |
| SIP settings, firewalls, languages, built-in prompts, program settings, the SIP account test, recordings as files; `GET /v1` lists every path with its scope | [system-api.md](system-api.md) |
| Placing calls, rooms, listening, events, the WebSocket | [call-control.md](call-control.md) |
| Agents who phone customers (a call center) | [call-center-guide.md](call-center-guide.md) |
| Recording | [call-recording.md](call-recording.md), [recording.md](recording.md) |
| What is said on a call as text while it runs; an incoming call connected to a softphone with both sides transcribed; hints for a call-center agent | [call-transcription.md](call-transcription.md), Scenario 13 in [call-center-guide.md](call-center-guide.md) |
| What to enter in a softphone that registers on DotSIP | [integration-api.md](integration-api.md), section Extensions |
| What can be combined in one answer | [combinations.md](combinations.md) |
| Complete example setups | [scenarios.md](scenarios.md) |
| Writing the database directly | [sqlite-for-agents.md](sqlite-for-agents.md) |
