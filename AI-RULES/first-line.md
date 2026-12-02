# First working line: a real number answered by a live agent with one tool

This page is one complete, working setup. A caller dials a real number. A live voice agent answers, uses one tool on your server (`check_opening_hours`), answers a second question, and hangs up when the caller is finished. Every request is here in the order that works, with the answer DotSIP gives. Copy it, change the business parts, and run the two checks at the end.

A number from a SIP provider and a GSM gateway are the same thing to DotSIP: each is a SIP account. Everything below is the same for both. Only the login data of the SIP account differ.

The ids used on this page:

| Thing | Id |
| --- | --- |
| Route | `route-main` |
| Tool | `check_opening_hours` |
| Agent | `agent-desk` |
| SIP account | `main` |
| Right the route gives every caller | `right-1` |

## What you need before you start

| You need | Where it comes from |
| --- | --- |
| The address of the integration API and an API key | A person creates the key in the admin, page **API**, and gives you the address (here `http://127.0.0.1:19555`) and the secret (here `dsk_the-copied-secret`). |
| The scopes `config:read`, `config:write`, `tools:write`, `credentials:write`, `system:write`, `recordings:read` on that key, or `*` | The same person ticks them. A request that answers `403` lacks its scope. |
| The login data of the SIP account: server, user name, password, the phone number | The provider, or the settings of the GSM gateway. |
| The key of the voice provider | OpenAI for this page. ElevenLabs, Google or xAI: see the last section. |
| A web server DotSIP can reach, for two small endpoints | The same computer is fine. This page uses `http://127.0.0.1:8099`. |

Every request below carries `Authorization: Bearer dsk_the-copied-secret` and, when it has a body, `Content-Type: application/json`.

## 1. The route endpoint

DotSIP asks this endpoint what to do with each call. It answers every call and hands it to `agent-desk` with `right-1`. PHP is used here; any language that answers one JSON object works. This file and `tool.php` below are the files of the DotSIP example `EXAMPLES/ai-reception`, byte for byte.

```php
<?php
// route.php: DotSIP asks this endpoint what to do with each call.
// Every incoming call is answered and handed to one agent, with the right "right-1".

// Who answers. This one line is the whole choice of the voice:
//   'agent-desk'    OpenAI
//   'agent-eleven'  ElevenLabs
//   'agent-gemini'  Google Gemini
//   'agent-grok'    xAI Grok
const AGENT = 'agent-desk';

header('Content-Type: application/json');

$ask = json_decode(file_get_contents('php://input'), true) ?: [];

// The call is over. DotSIP only reports it; the answer is discarded.
if (($ask['event'] ?? '') === 'ended') {
    echo json_encode(['format_version' => 1, 'action' => 'reject']);
    exit;
}

// A new call: answer it and hand it to the agent.
echo json_encode([
    'format_version' => 2,
    'commands' => [
        ['do' => 'answer'],
        ['do' => 'agent', 'agent' => AGENT, 'rights' => 'right-1'],
    ],
]);
```

The two values that must match what you create later: `AGENT` is the id of the agent, `rights` is a right that the tool lists. Every field of the request and every command are in [route-decision.md](route-decision.md).

## 2. The tool endpoint

DotSIP POSTs here each time the agent uses the tool. The field `tool` says which tool, `arguments` holds what the model filled in. One endpoint can serve several tools: read `tool` and branch. There is no branch for hanging up: DotSIP confirms `end_call` itself and does not send it here.

```php
<?php
// tool.php: DotSIP POSTs here each time the agent uses a tool.
// "tool" says which tool, "arguments" holds what the model filled in.
// Hanging up needs nothing here: DotSIP confirms end_call itself.

header('Content-Type: application/json');

$call = json_decode(file_get_contents('php://input'), true) ?: [];
$tool = (string)($call['tool'] ?? '');
$args = is_array($call['arguments'] ?? null) ? $call['arguments'] : [];

if ($tool === 'check_opening_hours') {
    // In a real system these come from your database.
    $hours = [
        'monday' => '8:00 to 16:00', 'tuesday' => '8:00 to 16:00', 'wednesday' => '8:00 to 18:00',
        'thursday' => '8:00 to 16:00', 'friday' => '8:00 to 14:00',
        'saturday' => 'closed', 'sunday' => 'closed',
    ];
    $day = strtolower(trim((string)($args['day'] ?? '')));

    // Never trust the arguments: the model filled them from what a stranger said.
    if (!isset($hours[$day])) {
        echo json_encode([
            'ok' => false,
            'message' => 'I can tell you the opening hours for any day of the week, Monday to Sunday. Which day do you mean?',
        ]);
        exit;
    }

    $open = $hours[$day];
    echo json_encode([
        'ok' => true,
        'result' => ['day' => $day, 'hours' => $open],
        'message' => $open === 'closed' ? "On $day we are closed." : "On $day we are open from $open.",
    ]);
    exit;
}

// A tool this endpoint does not know.
echo json_encode(['ok' => false, 'error' => 'unknown tool']);
```

Never trust the arguments: validate them as you would a web form. The whole answer is given to the model, so put there only what the caller may hear. The contract is in [tool-call.md](tool-call.md).

Start the endpoints. For a test on the same computer:

```bash
php -S 127.0.0.1:8099 -t .
```

## 3. Check that the rights exist

```http
GET /v1/rights HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```json
{"ok": true, "items": [
  {"id": "right-1", "label": "Unknown", "value": "1", "is_default": true},
  {"id": "right-2", "label": "Recognized", "value": "2", "is_default": false},
  {"id": "right-3", "label": "Member", "value": "3", "is_default": false},
  {"id": "right-4", "label": "Staff", "value": "4", "is_default": false},
  {"id": "right-5", "label": "Administrator", "value": "5", "is_default": false}]}
```

A new installation has these five. They are labels, not ranks: `right-5` does not include `right-1`. This page uses `right-1` in the route endpoint and on the tool.

## 4. Create the route

```http
POST /v1/routes HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"id": "route-main", "scheme": "http", "url": "http://127.0.0.1:8099/route.php", "verify_ssl": false, "timeout_ms": 5000}
```

`201`:

```json
{"ok": true, "item": {"id": "route-main", "scheme": "http", "url": "http://127.0.0.1:8099/route.php", "verify_ssl": false, "timeout_ms": 5000, "failover_action": "", "failover_agent": ""}}
```

Use `https` and leave `verify_ssl` out when the endpoint is on another computer.

## 5. Create the tool

```http
POST /v1/tools HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "check_opening_hours",
  "endpoint": "http://127.0.0.1:8099/tool.php",
  "description": "Tells the opening hours for one day of the week, Monday to Sunday. Use it whenever the caller asks when we are open or closed.",
  "parameters": {
    "type": "object",
    "properties": {
      "day": {"type": "string", "description": "The day of the week the caller asks about, in English, lower case: monday, tuesday, wednesday, thursday, friday, saturday or sunday."}
    },
    "required": ["day"]
  },
  "rights": ["right-1"]
}
```

`201`. `parameters` comes back as a JSON string, written the way DotSIP stores it:

```json
{"ok": true, "item": {"id": "check_opening_hours", "endpoint": "http://127.0.0.1:8099/tool.php", "description": "Tells the opening hours for one day of the week, Monday to Sunday. Use it whenever the caller asks when we are open or closed.", "parameters": "{\"type\": \"object\", \"properties\": {\"day\": {\"type\": \"string\", \"description\": \"The day of the week the caller asks about, in English, lower case: monday, tuesday, wednesday, thursday, friday, saturday or sunday.\"}}, \"required\": [\"day\"]}", "rights": ["right-1"]}}
```

Read `rights` in the answer. A right id that does not exist is skipped without an error, and a tool with no right is never offered. Do not create a tool for hanging up: `end_call` exists and is offered on every call.

These are the parameters of the verified calls. `"additionalProperties": false` may be added; what it changes is in [tool-parameters.md](tool-parameters.md).

The description says what the tool does and when to use it, for the whole range of values ("one day of the week, Monday to Sunday"). The model calls a tool at the right moment only when the description says when, and it reads every word: the word "weekday" in an earlier description made an agent refuse Saturday ([case-studies.md](case-studies.md), entry 11). The rule for every description is in [ending-a-call.md](ending-a-call.md), section The description of the tool `end_call`.

## 6. Put the OpenAI key on the models

The OpenAI key belongs on the model, not on the agent. List the models and note two ids: the `live` model the agent will speak with, and the `responses` model, the text model that calls the tools.

```http
GET /v1/models?provider=openai HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```json
{"ok": true, "items": [
  {"id": 1, "model_alias": "gpt-live-1", "display_name": "Live", "provider": "openai", "role": "live", "enabled": true, "has_api_key": false, "builtin": true},
  {"id": 2, "model_alias": "gpt-4.1-mini", "display_name": "Text", "provider": "openai", "role": "responses", "enabled": true, "supports_tools": true, "has_api_key": false, "builtin": true}]}
```

The ids, names and number of models differ between installations. Read them; do not assume `1` and `2`. Each item has more fields than shown here. The text model in use is the one on the agent's tool router: `GET /v1/routers/tool-router-builtin` returns it in `model_id`.

Store the key on both, with the numeric `id` in the path:

```http
PATCH /v1/models/1 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"api_key": "sk-your-openai-key"}
```

```http
PATCH /v1/models/2 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"api_key": "sk-your-openai-key"}
```

Each answers `200` with the model, and `"has_api_key": true` in it. The key is write-only and is never returned. The request needs the scope `credentials:write`.

## 7. Create the agent

The prompt is the short prompt of [agent-prompt.md](agent-prompt.md): three sentences that describe the job. It names no tool and says nothing about the end of the call; DotSIP's built-in prompts carry both. With this prompt, word for word, real calls with DotSIP 0.2.0 ended correctly on every voice arrangement: OpenAI, ElevenLabs delegate and direct, Gemini and Grok.

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-desk",
  "live_model": "1",
  "router_id": "tool-router-builtin",
  "tools": ["check_opening_hours"],
  "voice_provider": "openai",
  "voice_config": {"first_message": "Good morning, this is the DotSIP assistant. How can I help you?"},
  "prompt": "You are the receptionist of our office. You tell callers when we are open. You never invent opening hours."
}
```

`201`:

```json
{"ok": true, "item": {"id": "agent-desk", "live_model": "1", "router_id": "tool-router-builtin", "prompt": "You are the receptionist of our office. You tell callers when we are open. You never invent opening hours.", "tools": ["check_opening_hours"], "tool_delivery": "all", "end_call_seconds": 4.0, "payload": "{}", "voice_provider": "openai", "voice_config": {"first_message": "Good morning, this is the DotSIP assistant. How can I help you?"}, "has_voice_api_key": false, "transfer_phones": []}}
```

- `live_model` is the id of the `live` model from step 6.
- `tools` lists your own tools. `end_call` is not listed: every agent has it.
- An OpenAI agent's `voice_config` takes only `first_message` and `language` (a code such as `en-US`). Any other key, for example `voice`, is refused with `400` and the answer names the unknown keys. Without `language` the agent speaks the installation's `voice_language` (`GET /v1/languages`).
- `has_voice_api_key` false is correct for OpenAI: its key is on the models.

## 8. Create the SIP account

```http
POST /v1/sip-accounts HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "account_id": "main",
  "display_name": "Main number",
  "registrar_uri": "sip:sip.provider.example:5060",
  "account_uri": "sip:0212345678@sip.provider.example",
  "username": "0212345678",
  "password": "provider-password",
  "realm": "sip.provider.example",
  "transfer_uri_template": "sip:{extension}@sip.provider.example",
  "inbound_route": "route-main"
}
```

`201`:

```json
{"ok": true, "sip_apply": "applied", "item": {"account_id": "main", "display_name": "Main number", "enabled": true, "incoming": true, "outgoing": true, "registrar_uri": "sip:sip.provider.example:5060", "account_uri": "sip:0212345678@sip.provider.example", "username": "0212345678", "realm": "sip.provider.example", "transport": "udp", "srtp": "optional", "tls": {"verify_hostname": true, "server_name": null, "ca_file": null}, "local_port": 5060, "transfer_uri_template": "sip:{extension}@sip.provider.example", "inbound_route": "route-main", "has_password": true, "registration": "registering"}}
```

`inbound_route` is what sends the calls of this account to your route endpoint. `registration` is `registering` right after the create. It is not the proof that the login works; the test in the checklist is.

When you do not know the transport, the port or the realm the provider wants, ask DotSIP first: `POST /v1/sip-accounts/detect` with `host`, `username` and `password` answers `suggested` settings. See [integration-api.md](integration-api.md).

## 9. Let the account take incoming calls

`incoming_account_ids` is the list of accounts that take incoming calls. A `PATCH` replaces the list, so read it first and send the old ids together with the new one.

```http
GET /v1/sip-settings HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```http
PATCH /v1/sip-settings HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"incoming_account_ids": ["main"]}
```

`200`:

```json
{"ok": true, "sip_apply": "applied", "item": {"incoming_account_ids": ["main"], "exchange_enabled": true, "accounts": [{"id": "main", "name": "Main number", "incoming": true, "outgoing": true, "enabled": true}]}}
```

The item has more fields than shown. The request needs the scope `system:write`.

## Before the first call

Run every item. Each one failed on a real installation or can fail without an error. The same list, for any ids, is in [agent-handbook.md](agent-handbook.md).

1. **The key is on the models.** `GET /v1/models/1` and `GET /v1/models/2`: `has_api_key` is `true` on the `live` model of the agent and on the `responses` model of its tool router.
2. **The route endpoint answers and names the agent.**

   ```bash
   curl -s -X POST http://127.0.0.1:8099/route.php -H "Content-Type: application/json" \
     -d '{"format":"dotsip.route","format_version":1,"event":"incoming","direction":"inbound","call_id":"test-1","sip_account":{"id":"main","name":"main"},"sip_phone":null,"dialed":"0212345678","route":"route-main","caller":{"number":"+421905123456","name":null,"rights":null,"groups":[]}}'
   ```

   The answer is one JSON object with `answer` and then `agent`. `agent` is `agent-desk` and `GET /v1/agents/agent-desk` answers `200`. `rights` is `right-1`.
3. **The tool lists the right the route sends.** `GET /v1/tools/check_opening_hours`: `rights` contains `right-1`.
4. **The agent has the tool.** `GET /v1/agents/agent-desk`: `tools` contains `check_opening_hours`.
5. **The tool endpoint answers.**

   ```bash
   curl -s -X POST http://127.0.0.1:8099/tool.php -H "Content-Type: application/json" \
     -d '{"format":"dotsip.tool-call","format_version":1,"call_id":"test-1","tool":"check_opening_hours","arguments":{"day":"wednesday"},"caller":{"number":"+421905123456","name":null,"rights":"right-1"}}'
   ```

   The answer is `{"ok":true,"result":{"day":"wednesday","hours":"8:00 to 18:00"},"message":"On wednesday we are open from 8:00 to 18:00."}` in well under 5 seconds.
6. **The account points at the route, takes incoming calls, and registers.** `GET /v1/sip-accounts/main`: `inbound_route` is `route-main`, `enabled` and `incoming` are `true`. `GET /v1/sip-settings`: `incoming_account_ids` contains `main`. Then test the login:

   ```http
   POST /v1/sip-accounts/main/test HTTP/1.1
   Authorization: Bearer dsk_the-copied-secret
   Content-Type: application/json

   {}
   ```

   ```json
   {"ok": true, "item": {"account_id": "main", "registered": true, "result": "registered", "summary": "Registration succeeded.", "lines": ["..."]}}
   ```

   The test always answers `200`. Read `registered`. With `false`, `result` says why: `wrong_password`, `dns_failed`, `no_answer` and the others in [system-api.md](system-api.md).
7. **The prompt has no sentence that breaks the ending.** `GET /v1/agents/agent-desk`: `prompt` is the short prompt of step 7. If you added sentences, none of them puts a goodbye next to an answer or tells the agent to say goodbye before it ends the call ([agent-prompt.md](agent-prompt.md), section When the call ends wrongly).

## The first call, and the check after it

Call the number. Ask "When are you open on Wednesday?", then "And on Saturday?", then say "Thank you, that is all. Goodbye." Then read what happened:

```http
GET /v1/history?limit=1 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```json
{"ok": true, "items": [{"call_id": "ca48672c307e27d2", "started_at": "2026-12-01T18:38:46+00:00", "ended_at": "2026-12-01T18:39:25+00:00", "direction": "inbound", "caller": "+421905123456", "target": null, "extension": null, "sip_account": "main", "result": "hangup", "has_transcript": true}]}
```

```http
GET /v1/history/ca48672c307e27d2 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```json
{"ok": true, "item": {"call_id": "ca48672c307e27d2", "direction": "inbound", "caller": "+421905123456", "sip_account": "main", "result": "hangup", "has_transcript": true,
  "transcript": "Agent: Good morning, this is the DotSIP assistant. How can I help you?\nCaller: When you are open on a Wednesday\nAgent: Let me check that for you. On Wednesday, we're open from 8:00 in the morning until 6:00 in the evening. Anything else you'd like to know?\nCaller: And Thursday\nAgent: I'll check Thursday for you. On Thursday, we're open from 8:00 in the morning until 4:00 in the afternoon. Would you like to ask about another day?\nCaller: No, I am satisfied, thank you\nAgent: Okay, you're welcome. Thank you for calling. Have a great day!",
  "steps": [
    {"ts": "2026-12-01T18:38:57+00:00", "kind": "check_opening_hours", "payload": ""},
    {"ts": "2026-12-01T18:39:08+00:00", "kind": "check_opening_hours", "payload": ""},
    {"ts": "2026-12-01T18:39:21+00:00", "kind": "end_call", "payload": ""}]}}
```

This is a real call of this setup with DotSIP 0.2.0 (the caller's number and the account id replaced; this caller asked about Thursday). It is the correct picture: one step for each question, the last step with `kind` `end_call`, `result` `hangup` (DotSIP hung up), and `ended_at` a few seconds after the `ts` of `end_call`. The times are UTC, cut to the whole second. The list of the first request does not carry `steps`. `transcript` holds what was said, one line for each turn, each starting with `Caller:` or `Agent:`; the caller's lines are what the speech recognition heard. The log `dotsip.log` shows the same end as `tool.call name=end_call`, `call.supervisor.armed state=farewell_armed:end_call` and `call.end_by_supervisor trigger=agent_farewell`, the last one 4.1 seconds after the first.

| History shows | Meaning | Fix |
| --- | --- | --- |
| `result` is `failed` and `started_at` equals `ended_at` | The agent never started: the key of the voice provider is missing | Item 1 of the checklist. For an OpenAI agent the log has `model.account agent=agent-desk missing_key` and `call.reject ... reason=voice_unavailable`. For ElevenLabs, Gemini and Grok `GET /v1/agents/{id}` shows `"has_voice_api_key": false` |
| No new item at all | The call did not reach DotSIP or the route | Items 2 and 6 |
| The caller asked and no step has `kind` `check_opening_hours` | The tool was not offered, or its description does not cover the question | Items 3 and 4, and the description of step 5 |
| `result` is `ended` and no step has `kind` `end_call` | The caller had to hang up. The model never called the tool | A sentence you added to the prompt, or rewritten built-in prompts: [ending-a-call.md](ending-a-call.md) |
| `result` is `hangup`, and `end_call` comes a few seconds after the first tool step | The agent hung up too early. The prompt allows ending in the same turn as an answer | Remove the sentence that puts a goodbye next to an answer |

The cases with their log lines are in [case-studies.md](case-studies.md).

## 10. Optional: your own endpoint for `end_call`

Nothing is needed for hanging up: DotSIP confirms `end_call` itself, and the verified calls of this page ran that way. Point the tool at your server only when your application must be told, at that moment, that the agent ends the call. This option was last used on real calls with the previous version (27 November 2026); it was not called on DotSIP 0.2.0. The `tool.php` of this page has no branch for it; the branch for this option is in [ending-a-call.md](ending-a-call.md), section Your own endpoint for `end_call`.

```http
PATCH /v1/tools/end_call HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"endpoint": "http://127.0.0.1:8099/tool.php"}
```

Then add `end_call` to the `tools` of the agent. Both are needed: with only one of them DotSIP still confirms `end_call` itself. From then on DotSIP POSTs a `dotsip.tool-call` with `tool` `end_call` to that endpoint, and hangs up only when the endpoint answers:

```json
{"ok": true, "result": {"reason": "goodbye"}}
```

An endpoint that is down, late, or answers without `ok` true leaves the caller on the line. Test it the way item 5 of the checklist tests the other tool, with `"tool":"end_call"` and `"arguments":{"reason":"goodbye"}`. The rules are in [ending-a-call.md](ending-a-call.md).

## The same line with another voice

The route endpoint, the tool endpoint, the tool, the route and the SIP account stay as they are. The same `tool.php`, unchanged, served every agent below on the same number, and every agent had the same short prompt. Two things change: the agent, and where its key is.

| Voice | The agent | The key | The prompt |
| --- | --- | --- | --- |
| OpenAI | `"voice_provider": "openai"` | On the `live` and the `responses` model, step 6 | The short prompt |
| ElevenLabs, delegate mode | `"voice_provider": "elevenlabs"`, `"voice_config": {"mode": "delegate", ...}` | `voice_api_key` on the agent, and the OpenAI key on the `responses` model of the tool router as in step 6 | The short prompt |
| ElevenLabs, direct mode | `"voice_provider": "elevenlabs"`, `"voice_config": {"mode": "direct", ...}` | `voice_api_key` on the agent | The short prompt |
| Google Gemini | `"voice_provider": "gemini"` | `voice_api_key` on the agent | The short prompt |
| xAI Grok | `"voice_provider": "grok"` | `voice_api_key` on the agent | The short prompt |

All five were called on DotSIP 0.2.0 on 1 December 2026 with this setup and ended their calls by themselves; what each call did is in [agent-prompt.md](agent-prompt.md), section The prompt to start with. The longer Prompt A and Prompt B of that page are optional.

The provider of an agent cannot be changed later. Another provider on the same number is another agent and one changed value in the route endpoint. An ElevenLabs agent in direct mode for this line:

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-eleven",
  "tools": ["check_opening_hours"],
  "voice_provider": "elevenlabs",
  "voice_api_key": "sk_your-elevenlabs-key",
  "voice_config": {"mode": "direct", "voice_id": "your-voice-id", "language": "en", "conversation_llm": "gpt-4o-mini", "first_message": "Good morning, this is the DotSIP assistant on ElevenLabs. How can I help you?"},
  "prompt": "You are the receptionist of our office. You tell callers when we are open. You never invent opening hours."
}
```

The answer is `201` with the item and `voice_setup`. `voice_setup.ok` must be `true`, and `voice_setup.tools` lists `check_opening_hours` and `end_call`. With `voice_setup.ok` false the agent is stored but ElevenLabs is not set up; `voice_setup.error` says why. Every field of `voice_config` is in [voice-providers.md](voice-providers.md).

`conversation_llm` is the model at ElevenLabs that converses and, in direct mode, calls the tools. When DotSIP creates the agent in your ElevenLabs account, it gives it `gpt-4o-mini` unless `conversation_llm` names another model; a stored `conversation_llm` is also sent with every call. The ElevenLabs agent of the verified calls had no `conversation_llm` stored and was created by DotSIP, so it conversed with `gpt-4o-mini`.

For ElevenLabs in delegate mode send `"mode": "delegate"` instead of `"direct"`. Then an OpenAI text model inside DotSIP runs the tools: the OpenAI key must be on the `responses` model of the agent's tool router (step 6). On the verified call in delegate mode the first tool call came 4.1 seconds after the caller's question, and the caller asked again before the answer was heard; the next two tool calls came 1.3 and 1.0 seconds after the question.

A Google Gemini agent for the same line. Nothing is set up at Google:

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-gemini",
  "tools": ["check_opening_hours"],
  "voice_provider": "gemini",
  "voice_api_key": "your-google-api-key",
  "voice_config": {"voice": "Kore", "language": "en-US", "first_message": "Good morning, this is the DotSIP assistant on Google Gemini. How can I help you?"},
  "prompt": "You are the receptionist of our office. You tell callers when we are open. You never invent opening hours."
}
```

An xAI Grok agent for the same line. Nothing is set up at xAI:

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-grok",
  "tools": ["check_opening_hours"],
  "voice_provider": "grok",
  "voice_api_key": "your-xai-api-key",
  "voice_config": {"voice": "eve", "language": "en", "first_message": "Good morning, this is the DotSIP assistant on Grok. How can I help you?"},
  "prompt": "You are the receptionist of our office. You tell callers when we are open. You never invent opening hours."
}
```

The answer is `201` with the item, `"voice_provider": "grok"` and `"has_voice_api_key": true`. Every field of a Grok `voice_config` is in [voice-providers.md](voice-providers.md), section xAI Grok Voice.

`live_model` is the OpenAI live model. DotSIP reads it only for an OpenAI voice: an ElevenLabs, Gemini or Grok call does not use it and needs no OpenAI live key. So these agents are created without it. The Grok agents of the verified calls had none; the ElevenLabs and Gemini agents of those calls still had one stored from an earlier set-up, which their calls did not use.

To move the number to another agent, change one value in the route endpoint: `const AGENT = 'agent-eleven';`, `'agent-gemini'` or `'agent-grok'`. The choice is made for every call, so the endpoint may also pick the agent by the caller's number or by the hour.

Then run the checklist again. Item 1 becomes: `GET /v1/agents/agent-eleven` (or `agent-gemini`, `agent-grok`) shows `"has_voice_api_key": true`; for ElevenLabs in delegate mode also `has_api_key` on the `responses` model. After a later change of a tool's description or parameters, run `POST /v1/agents/agent-eleven/voice-setup` for the ElevenLabs agent; Gemini and Grok need nothing, and a change of the prompt needs nothing for any of them.
