# Tools for agents

This is the procedure that puts a working tool on a live DotSIP call. Follow it in order. One complete setup with every request is in [first-line.md](first-line.md). A full desk, an office menu, and an outbound call are in [scenarios.md](scenarios.md). Every JSON body, with an example, is in [json-messages.md](json-messages.md). Field-by-field rules are in [tool-call.md](tool-call.md), [tool-router.md](tool-router.md), and [route-decision.md](route-decision.md). Table columns are in [sqlite-for-agents.md](sqlite-for-agents.md). Catalog writes can go through SQL or through [integration-api.md](integration-api.md).

A tool is an HTTP endpoint DotSIP calls after the model picks it. With an OpenAI voice the text model picks it and the voice model does not see the tool schemas; with ElevenLabs in direct mode, with Gemini and with Grok the speaking model picks it itself. Which model receives the full description, and how to shape many tools, is in [call-flow.md](call-flow.md). A tool router only stores the text model and its prompt. A route decides that this call is answered by an agent and which right the caller has. Those three are not interchangeable.

## What a live call actually does

1. Before answer, DotSIP POSTs `dotsip.route` to the route URL. Your reply names the agent and the right.
2. The agent starts a live voice session. The voice model speaks. It does not pick tools by itself.
3. When the voice model delegates, the text model in that same session sees the tool schemas and the router prompt. It returns one function call: a name and arguments.
4. DotSIP POSTs `dotsip.tool-call` to the URL stored on that tool. Your JSON comes back to the voice model.
5. DotSIP does not POST `dotsip.tool-router` on this path. The router URL is not called.

Every word the caller says is not sent to the text model as its own request. The text model runs when the voice model delegates, and again after a tool result when the session continues that work.

## Three texts, three jobs

Do not paste the JSON schema into a prompt. The schema is the tool's `parameters` object. The model receives it as a function definition.

| Text | Where it is stored | Who reads it | What to write |
| --- | --- | --- | --- |
| Agent prompt | `agents.prompt` | Voice model and text model | When to hand work to the backend. Not which JSON fields to fill. |
| Route prompt | `prompt` on the agent command in the route reply | Voice model and text model, this call only | Who is calling, tone, one-call instructions. |
| Router prompt | `tool_routers.prompt` | Text model only | How to choose among the tools already offered. Order, and when to choose none. |
| Tool description | `catalog_tools.description` | Text model, beside that one function | When this tool is the right one, and what it must not invent. |
| Tool parameters | `catalog_tools.parameters` | Text model, as the function schema | Argument names, types, and limits. |

For a desk that books times, the agent prompt says "delegate when the caller wants a free time or a booking" and when the call ends. The router prompt says "search_slots before book_slot". The tool description says when to call the tool and that the model must not invent a time. The parameters object says `day` is a required string. How to write the agent prompt so the model actually uses the tools is in [agent-prompt.md](agent-prompt.md), with one prompt to copy for each voice arrangement.

## Order of work

1. Rights you will assign. `right-1` through `right-5` already exist. A new right is a new id, not a rank.
2. The HTTP server that will answer `/route` and `/tool`.
3. The route row.
4. One tool per action, with its rights (`catalog_tools`, then `catalog_tool_rights`).
5. The key of the voice provider. OpenAI: on the model, `PATCH /v1/models/{id}` with `api_key`. ElevenLabs and Google: on the agent, `voice_api_key`.
6. The agent with its tools (`agents`, then `agent_tools`).
7. The SIP account's `inbound_route` or the extension's `outbound_route`, and the account in `incoming_account_ids` of the SIP settings.
8. A route reply that returns `answer` and `agent`.
9. The checklist in [agent-handbook.md](agent-handbook.md), section Before the first call.

Skip a router URL. Use `tool-router-builtin` unless this agent needs a different picker prompt or a different text model. That case is at the end.

## 1. Rights are exact ids

A tool is offered only when both are true:

- `agent_tools` has this agent and this tool id.
- `catalog_tool_rights` has this tool id and the right id stored on this call.

`right-5` does not include `right-1`. If the route sends `right-1`, a tool linked only to `right-5` is absent. There is no "this right and every weaker one" unless you insert every pair yourself.

If the route omits `rights`, DotSIP uses the right whose `is_default` is 1. A rights id that is not in `rights` does not fall back to that default, so the call gets no catalog tools. A tool result cannot change the right later. The field `rights` on a tool response is ignored.

`end_call` is the exception. It is offered on every call, whatever the agent lists and whatever right the call has. See Hanging up below.

## 2. The tool row

`id` is the function name. Lowercase letters, digits, and single hyphens are the safe pattern. The id is what the text model calls and what your server reads in `tool`. Max 64 characters from `A-Z`, `a-z`, `0-9`, `.`, `_`, `-` if you create it through the integration API.

`description` is one short paragraph with three parts: when to call the tool, what it does, and what the model says or must not invent afterwards (an extension, a URI, a price, an hour). The description is what makes the model call the tool at the right moment. On a real line a tool whose description only named the action ("End the call.") was not called; with a description that said when to call it, it was. Do not say "pick this if the caller says the id".

`endpoint` is where DotSIP POSTs `dotsip.tool-call`. `http` and `ws` do not verify TLS. `https` and `wss` do. The call path does call this URL. Timeout is 5000 ms. A timeout becomes `{ "ok": false, "error": "timeout" }` for the model.

`parameters` is one JSON object, stored as text if you insert SQL. Shape:

```json
{
  "type": "object",
  "properties": {
    "query": {
      "type": "string",
      "minLength": 1,
      "maxLength": 256,
      "description": "Caller words. Not an extension and not a SIP URI."
    }
  },
  "required": ["query"],
  "additionalProperties": false
}
```

How to write each `description`, why every property is required, and what gets the call dropped is in [tool-parameters.md](tool-parameters.md). Short form:

- `type` is `object`. Every key in `properties` is also in `required`. An empty value is still required: the description says to send `""`, `0`, or `false`.
- `additionalProperties` is false.
- Values are strings, numbers, booleans, and null. No arrays. One nested object is the deepest. More than 16 keys, more than 4096 bytes, or a list drops the call before your server sees it.
- `x-dotsip-wait` sits beside `properties`, not inside one. See [tool-call.md](tool-call.md).
- Do not put a URL, a token, or a SIP URI in `description` or `parameters`. The model reads both.

Integration API, after you have copied the key:

```http
POST /v1/tools HTTP/1.1
Host: 127.0.0.1:THE_KEY_PORT
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "search_slots",
  "description": "Find bookable times for a day. Do not invent a time that is not in the result.",
  "endpoint": "http://127.0.0.1:9098/tool",
  "parameters": {
    "type": "object",
    "properties": {
      "day": { "type": "string", "description": "Day the caller asked for, YYYY-MM-DD." }
    },
    "required": ["day"],
    "additionalProperties": false
  },
  "rights": ["right-1"]
}
```

The same body as SQL:

```sql
INSERT INTO catalog_tools(id, description, parameters, endpoint) VALUES (
  'search_slots',
  'Find bookable times for a day. Do not invent a time that is not in the result.',
  '{"type":"object","properties":{"day":{"type":"string","description":"Day the caller asked for, YYYY-MM-DD."}},"required":["day"],"additionalProperties":false}',
  'http://127.0.0.1:9098/tool'
);
INSERT INTO catalog_tool_rights(tool_id, right_id) VALUES ('search_slots', 'right-1');
```

One tool, one id. Add another right with another `catalog_tool_rights` row, or another id in the `rights` array. Replacing rights through `PATCH /v1/tools/{id}` replaces the whole set.

## 3. What your server answers

One process can serve the route and every tool. The examples use the paths `POST /route` and `POST /tool`. UTF-8 JSON. `Content-Type: application/json`.

Tool request, sent by DotSIP:

```json
{
  "format": "dotsip.tool-call",
  "format_version": 1,
  "call_id": "c-7f3a",
  "tool": "search_slots",
  "arguments": { "day": "2026-09-28" },
  "caller": { "number": "+421901234567", "name": null, "rights": "right-1" }
}
```

Reply the model can speak:

```json
{
  "ok": true,
  "result": {
    "day": "2026-09-28",
    "slots": ["09:00", "09:20"]
  }
}
```

`ok` true is success. `ok` false, or a missing `ok`, is an error result. Put the facts in `result`. The model reads the whole object. `prompt`, when non-empty, is appended to the live instructions for the rest of this call through `session.update`. The model still sees `prompt` in the result. `agent`, when non-empty, switches agent. The right does not change. The already open session is not given a new tool schema.

Do not return a SIP URI, an extension, or a secret. The whole object is shown to the model. If a phone number must be spoken, return the words in groups yourself, for example `"spoken": "zero two, one two three, four five, six seven eight"` for `0212345678`. A model reads a long string of digits badly.

`end_call` is the one name DotSIP interprets beyond the JSON: a confirmed `end_call` hangs up. DotSIP confirms it itself, so your server normally never sees it. See Hanging up below.

`escalate` does not call an endpoint. It is offered when it is checked on the agent and the caller's right includes it. The argument is `reason`. DotSIP POSTs the call's route with `event` `agent_request` and that reason. The route reply is the next plan: another agent stays on this call, and a PBX plan (hangup, transfer, menu, announce, forward) replaces the agent on the same SIP leg. The model only receives `{ "ok": true, "result": { "accepted": true } }`.

`send_dtmf` does not call an endpoint. The argument is `digits` (`0-9`, `*`, `#`, at most 32). DotSIP sends those tones as RFC 2833 on the live SIP leg. When the call is bridged, the tones go out the other leg, toward the IVR the agent called. The model receives the digits that were sent.

`transfer_to_phone` does not call an endpoint. The operator stores a list on the agent as `Name=extension`, one per line, at most eight. The model is offered those names and must pass one name in `phone`. It never sees the extension. DotSIP bridges the live call to that extension. The model receives `{ok: true, result: {accepted: true, name: "..."}}`. An unknown name is `{ok: false, error: "unknown"}`. When the list is empty the tool is not offered.

## Hanging up

Every agent can hang up. You create nothing for it.

- The tool is `end_call`. Every installation has it in the tool catalog. It is built in: DotSIP confirms the call itself and nothing is sent to your server.
- It is offered on every call, whatever the agent's `tools` list and whatever right the route gave. A right never hides it. You do not have to list it in `tools`.
- A spoken goodbye does not end a call, in any language. The model must call `end_call`. DotSIP then lets the farewell play and hangs up: at least 3 seconds after the confirmation, when the farewell has been played, and without a farewell when none has begun within `end_call_seconds` (default `4`) of the confirmation. The rules are in [ending-a-call.md](ending-a-call.md).
- The built-in prompts and the description of the tool make the model call it at the right moment. The agent prompt needs no sentence for it: an agent prompt with nothing about the end ended real calls with every voice provider on DotSIP 0.2.0. If the agent prompt does speak of the end, it must be in the form of the voice arrangement ([agent-prompt.md](agent-prompt.md), the longer prompts).

The description of `end_call` that ended real calls is the one the tool has on a new installation, word for word:

```text
Ends the phone call. Call it as soon as the caller is finished: they say goodbye in any words, say that is all or that they need nothing else, or ask to end the call. Call it instead of only saying goodbye: without this tool the line stays open. You say one short farewell after it is confirmed.
```

Its one parameter is `reason`, a string ("Why the call ends, in a word or two, for example goodbye."). On an installation updated from an older version, a row that still had the old factory description "End the call." gets the text above when the new program starts. Read it with `GET /v1/tools/end_call` and leave it. If it is only a few words, set the text above with `PATCH /v1/tools/end_call` and `{"description": "..."}`.

You may point `end_call` at an endpoint of your own, when your application must be told that the agent ends the call. This option was last used on real calls with the previous version (27 November 2026) and was not called on DotSIP 0.2.0. To use it: `PATCH /v1/tools/end_call` with `endpoint`, **and** `end_call` in the agent's `tools`. Only when both hold does DotSIP POST the `dotsip.tool-call` with `"tool": "end_call"` there; with only one of them DotSIP confirms the tool itself. It then hangs up only when the endpoint answers `ok` true:

```json
{ "ok": true, "result": { "reason": "goodbye" } }
```

`ok` true is what counts; `result.reason` is optional. It is one of `caller_requested`, `out_of_scope`, `goodbye`, `no_target`, `busy_no_alternative`, `tool_limit`. Any other text still hangs up, with reason `goodbye`. One endpoint can serve several tools by reading the field `tool`. An endpoint that is down, late, or that answers `ok` false leaves the caller on the line. To go back to DotSIP's own confirmation, remove `end_call` from the agent's `tools`.

On an installation updated from an older version, a row `end_call` that still had its factory endpoint `http://127.0.0.1:9099/tool` is switched to the built-in one (`builtin://end_call`) when the new program starts. A row that was pointed at another endpoint stays as it was.

The whole subject, with what the verified calls did, the optional longer prompts, the wordings that failed and the check in the call history, is [ending-a-call.md](ending-a-call.md).

## Commands a tool may run

A tool may also return `call` instead of `do`. `call` is one route action: `transfer`, `forward`, `hangup`, or `announce`. `place` bridges the same way as `forward`. DotSIP removes `call` before the model sees the body, waits until the spoken result goes quiet, then runs that action on this call. `forward` needs `account` and `number`. `announce` needs `audio_url` or `media`, and `then` is `hangup` or `ask`. `hangup` with `audio_url` plays that clip and then ends the call. A `hangup` without audio ends the call after the spoken result.

```json
{
  "ok": true,
  "result": { "message": "The order is booked. Goodbye." },
  "call": { "action": "hangup" }
}
```

Any tool, not a special name, may ask DotSIP to move the call. Put the command next to `result`. `ok` must be true. DotSIP removes `do`, `phone`, `phones`, `group`, `delay_seconds`, and `timeout_ms` before the model sees the body. Do not put the extension or the number inside `result`. The model would read it aloud.

`phone` is an extension or a digit string. It does not have to be a row in Phones. The SIP URI is the channel template with `{extension}`.

### Transfer this call

```json
{
  "ok": true,
  "result": { "message": "I am connecting you with the reception. Goodbye." },
  "do": "transfer",
  "phone": "200"
}
```

DotSIP checks the line first. `busy` or `unavailable` does not transfer. The model receives `result.line` set to that word and `result.message` replaced with a sentence that the line is busy or unavailable. `idle` and `unknown` transfer after the spoken sentence has gone quiet, so "I am connecting you…" can finish. The wait uses that agent's farewell cap (default 4 seconds) as the latest moment to stop waiting for more words. Audio already produced still plays out. If the model says nothing, the transfer goes ahead after about two seconds.

### Wait, then transfer

```json
{
  "ok": true,
  "result": { "message": "Please hold. I am connecting you with the first free line." },
  "do": "queue",
  "phone": "200",
  "phones": ["201", "202"],
  "group": "reception",
  "timeout_ms": 120000
}
```

`phone`, `phones`, or `group` names the extensions. At most 8. DotSIP transfers to the first one that is idle. The wait lasts about 60 seconds even when `timeout_ms` is longer. If none is idle by then, it tries the first extension anyway. There is no `on_fail` and no WAV. A route `queue` is the opposite: it can play a WAV and on timeout it runs `on_fail` instead of transferring. This tool command keeps the current caller on the line. It does not dial them back later.

### Call the caller back

```json
{
  "ok": true,
  "result": { "message": "I will call you back. You can hang up now." },
  "do": "callback",
  "delay_seconds": 5
}
```

`delay_seconds` is 0 to 1800. After this call ends, DotSIP dials the current caller. The tool does not send the caller's number. The call still has to end, usually with `end_call`. This is not `queue`. When the return leg is answered, DotSIP POSTs `dotsip.route` with `direction` `callback`. It does not call this tool URL. The route reply chooses the agent, the right, the prompt, and the recording for that leg. A reply with no known agent cancels the job.

There is no `originate` command yet. A tool cannot start a second call to someone else.

One reply may include `result`, `prompt`, `agent`, and one `do` together. `to` and `extension` are removed and are not the target. `on_busy`, `on_fail`, `callback_url`, `media`, and `mode` are route fields. On a tool reply they do nothing and the model can see them. `end_call` with `ok` true hangs up and ignores `do` when `agent` is absent or empty. A non-empty `agent` skips the hangup, and `do` may still run. The full matrix is in [combinations.md](combinations.md).

## 4. The agent

`live_model` is the integer `id` of an `openai_models` row with `role` `live`. The OpenAI name is that row's `model_alias`, for example `gpt-live-1`. A text model here does not open the voice session. The call reads the API key from that same row. `agents.token` is not the key. Only an OpenAI voice uses `live_model`; an ElevenLabs, Gemini or Grok agent is created without it.

`router_id` is `tool-router-builtin` unless you have a reason in the last section.

`prompt` says when work is handed over and when the call ends. Copy the prompt of the voice arrangement from [agent-prompt.md](agent-prompt.md) and change the business sentences. Keep it shorter than a catalog. Name the situations, not every argument.

`token` stays empty. Do not read it back. Put the OpenAI key on the model, not on the agent: `PATCH /v1/models/{id}` with `{"api_key": "sk-..."}` and the numeric `id` from `GET /v1/models`. Then `has_api_key` is `true` on the live model and on the text model of the tool router.

`tools` is the upper bound. The call still drops any tool whose rights do not include the call's right. `end_call` is not listed: every call has it.

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-desk",
  "live_model": "1",
  "router_id": "tool-router-builtin",
  "tools": ["search_slots"],
  "voice_provider": "openai",
  "voice_config": {"first_message": "Good morning, how can I help you?"},
  "prompt": "You are the desk. You find free times for callers. You never invent a time."
}
```

The builtin router ships with the prompt "Use a tool when the caller's request or a rule above needs one. When no tool fits, answer without a tool." It is edited in the admin page for `tool-router-builtin`. `PATCH /v1/routers/tool-router-builtin` returns 409. The admin page can save the prompt and the text model. The text model must have `role` `responses`. Empty model keeps the program default.

A useful builtin prompt:

```text
Pick one offered tool, or none.
Search before you book. Do not invent an id.
If nothing in the list matches, call no tool.
end_call only when the caller is finished. It is the last call of the conversation.
```

## 5. The route that starts the agent

Without an agent id in the route reply, the voice agent does not start and no tool is offered.

Create the route, then point the SIP channel or the extension at it. Inbound is `extras_json.inbound_route` on `sip_accounts`. Outbound is `phones.outbound_route`. Empty inbound falls through to `route-tools`.

```http
POST /v1/routes HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "route-desk",
  "scheme": "http",
  "url": "http://127.0.0.1:9098/route",
  "verify_ssl": false,
  "timeout_ms": 5000
}
```

Your `/route` handler reads `caller.number` and returns the right for that person. Unknown callers get the weak right, not every tool.

```json
{
  "format": "dotsip.route-result",
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "agent",
      "agent": "agent-desk",
      "rights": "right-1",
      "user": "Peter",
      "prompt": "The caller is Peter. Use the informal address he expects."
    }
  ]
}
```

`user` is the display name for this call. `prompt` is the per-call overlay. `rights` must be an id that exists and that you linked on the tools.

## 6. Check before a real call

The list with the exact requests is in [agent-handbook.md](agent-handbook.md), section Before the first call. In short:

- `has_api_key` is `true` on the live model and on the text model (OpenAI), or `has_voice_api_key` is `true` on the agent (ElevenLabs, Gemini, Grok).
- `POST /tool` with a sample `dotsip.tool-call` returns `ok` true and a `result` object in under 5000 ms.
- `POST /route` returns `answer` plus `agent` with an agent id that exists.
- That agent has `router_id` `tool-router-builtin` or another router id that exists.
- `agent_tools` contains the tool.
- `catalog_tool_rights` contains the same right the route returns.
- `parameters.required` lists every property key.
- A trial argument object has no arrays.
- The SIP channel or the extension points at this route id, the account is in `incoming_account_ids`, and `POST /v1/sip-accounts/{account_id}/test` answers `"registered": true`.
- The process that listens on the tool port is running, and the port in `endpoint` and in the route URL is the port it listens on.
- The agent prompt is the one of the voice arrangement and says when the call ends.

After the first call, `GET /v1/history/{call_id}` shows the tools that ran in `steps`. A call the agent ended has `end_call` as its last step and `result` `hangup`.

## When to add another router

Stay on `tool-router-builtin` when one text model and one picker prompt are enough for every agent. That is the normal case. A large desk is built that way: one built-in router, many tools, the right filtering the list.

Add another router row, and select it on one agent, when that agent needs a different picker prompt or a different text model. Those two fields are read for whatever router the agent points at, including an external row. Example: the desk agent uses a short prompt and a small model; a billing agent uses a stricter prompt and another responses model. Create the row, set `prompt` and `model_id`, set the agent's `router_id`. Leave `scheme` and `url` empty if you have nothing to call.

```http
POST /v1/routers HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "router-billing",
  "prompt": "Pick a billing tool only. If the caller is not asking about a bill, pick none.",
  "model_id": "gpt-4.1-mini"
}
```

`kind` will be `external` because you created it. On a live call that still means "use this prompt and this text model inside the voice session". It does not mean "POST the utterance to `url`".

### Why an external URL would be worth having

Use a server of your own as the picker only when the text model in the session is the wrong picker:

- The choice must be deterministic: a menu digit, a database flag, a regex. An LLM must not choose.
- The picker needs data the voice model must not see: stock, a customer record, a price list.
- The picker is not an OpenAI text model.
- You must store every choice on your side before the tool runs.

The body that chooser would receive, and the `{ "tool", "arguments" }` reply it would return, are in [tool-router.md](tool-router.md). The live call does not send that body. Building the server now will not show requests in the log. Wire the tool endpoints first. Point `router_id` at `tool-router-builtin`, or at a row whose prompt and model you actually want on the session.

`http` and `ws` on a router row are stored and would not be called even by the chooser. Only `https` and `wss` are. That rule does not affect tool endpoints. Tool endpoints are called for `http` and `https`.

## What not to do

- Do not put tool JSON schemas into the agent prompt and hope the voice model calls them. The voice model delegates. The text model calls.
- Do not treat right ids as levels. Insert each pair.
- Do not expect a tool result to originate a second call or to change the caller's right. Transfer, queue, and callback are the `do` fields in the section above.
- Do not compare the caller's sentence to the tool id in your own code and call that the builtin router. The builtin router is the text model in the voice session.
- Do not create a second row with `builtin` 1. `tool-router-builtin` already exists.
- Do not read `agents.token`, `secrets`, or `api_keys.token_hash`.
- Do not create a tool for hanging up, and do not point `end_call` at a server unless your application must be told about the end.
- Do not use the seeded placeholder tools `list_phones`, `get_phone`, `search_contacts` and `prepare_transfer`. They point at `http://127.0.0.1:9099/tool`, where nothing listens, and are linked only to `right-5`. Create your own tools.
