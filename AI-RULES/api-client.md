# The program that calls DotSIP

This is the other direction. Your program calls DotSIP. DotSIP does not call these paths. The server DotSIP calls for a live call is [api-server.md](api-server.md). Field tables stay in [integration-api.md](integration-api.md).

The operator creates an API key in the admin section API, turns it on, and copies the secret and the port. You store that copy. The address is `http://<host>:<port>`. The admin site does not accept this token.

Every request sends one of:

```http
Authorization: Bearer dsk_the-copied-secret
```

```http
X-Api-Key: dsk_the-copied-secret
```

`Content-Type` is `application/json` when there is a body. The body is one JSON object. GET and DELETE send no body.

| You receive | Meaning |
| --- | --- |
| `200` `{ "ok": true, "items": [ ... ] }` | A list |
| `200` `{ "ok": true, "item": { ... } }` | One row, or a patch, or the enabled switch |
| `201` `{ "ok": true, "item": { ... } }` | Created |
| `201` `{ "ok": true, "call_id": "<id>" }` | Originate |
| `200` `{ "ok": true }` | Deleted |
| `400` `{ "ok": false, "error": "<sentence>" }` | Validation. Show `error`. It is not a fixed code |
| `401` `{ "ok": false, "error": "unauthorized" }` | Missing token, wrong token, or wrong port |
| `403` `{ "ok": false, "error": "forbidden" }` | Token is valid and the peer is outside the firewall, or the key lacks the scope for this request |
| `404` `{ "ok": false, "error": "not found" }` | Unknown id |
| `409` `{ "ok": false, "error": "<sentence>" }` | Duplicate id, or a built-in row you cannot change |
| `503` `{ "ok": false, "error": "runtime" }` | Originate while the telephony runtime is not running |

Ids in the path are 1 to 64 characters from `A-Z`, `a-z`, `0-9`, `.`, `_`, `-`. A SIP channel id is lowercase letters, digits, and hyphens.

Catalog PATCH keeps any field you omit, including an agent `payload`, `prompt`, `live_model`, `router_id`, `tool_delivery`, and `end_call_seconds`. Extension PATCH keeps an omitted `acl`. GET returns the effective `acl` and the agent `payload`. Send a field only when you want to change it. An empty `acl` list clears the rules.

## Order for a desk that can take a call

Create in this order. Each step is one request. This API cannot create API keys, admin users, or the license; the operator does that in the admin UI. The same order with every answer, as one worked example, is [first-line.md](first-line.md).

1. A new right, if you need one that is not `right-1` through `right-5`. Those five already exist. A right id that does not exist is skipped on the tool, not rejected.
2. Route, whose URL is your [api-server.md](api-server.md).
3. Tool, whose endpoint is that same server, linked to a right that exists.
4. The key of the voice provider. OpenAI: on the models, section Model key below. ElevenLabs and Google: on the agent, in the next step.
5. Agent, with that tool in `tools` and the prompt of its voice arrangement.
6. SIP channel, with `inbound_route` pointing at the route.
7. SIP settings: the channel in `incoming_account_ids`.
8. Extensions and groups, when phones should register or ring. A line answered by an agent needs none.

Then your server answers `dotsip.route` with `answer` and `agent`. Before the first call run the checklist in [agent-handbook.md](agent-handbook.md).

## Extension

`POST /v1/extensions`

```json
{
  "user": "101",
  "display_name": "Reception",
  "password": "the-handset-password",
  "enabled": true,
  "outbound_route": "route-out",
  "acl": [
    { "cidr": "10.0.0.0/8", "action": "allow", "enabled": true }
  ]
}
```

`201` item: `user`, `display_name`, `enabled`, `outbound_route`, `has_password`, and `acl`. The password is never returned. On create, send `password` whenever `enabled` is true or omitted. The default is enabled, so a create without `password` is `400`. If you omit `acl` on create, the allow list becomes `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`. A later PATCH that omits `acl` keeps the stored rules. `POST /v1/extensions/101/enabled` with `{ "enabled": false }` changes only `enabled`.

`GET /v1/extensions` returns `{ "ok": true, "items": [ ... ] }`. `GET /v1/extensions/101` returns one `item`.

`PATCH /v1/extensions/101` changes only the fields you send. An omitted `acl` keeps the current rules. An empty `acl` list clears them. An empty `outbound_route` clears it. An omitted `password` keeps the stored one. An enabled extension with no password is `400`.

`DELETE /v1/extensions/101` removes the extension and its group membership.

## SIP channel

`POST /v1/sip-accounts`

```json
{
  "account_id": "trunk-main",
  "display_name": "Main trunk",
  "registrar_uri": "sip:pbx.example",
  "account_uri": "sip:trunk@pbx.example",
  "username": "trunk",
  "password": "the-trunk-password",
  "realm": "pbx.example",
  "transfer_uri_template": "sip:{extension}@pbx.example",
  "transport": "udp",
  "local_port": 5060,
  "inbound_route": "route-desk",
  "incoming": true,
  "outgoing": true,
  "enabled": true
}
```

Required: `account_id`, `display_name`, `registrar_uri`, `account_uri`, `username`, `realm`, `transfer_uri_template`. URIs start with `sip:` or `sips:`. The template contains only the placeholder `{extension}`.

`201` item includes those fields plus `has_password`, `srtp` and `tls`. The password is not returned. Omitted optionals default to enabled, incoming, outgoing, `udp`, port `5060`, empty inbound route, `srtp` `optional`, TLS certificate checked. For TLS send `"transport": "tls"` with the provider's TLS port (usually 5061) in `registrar_uri`, and `"srtp": "required"` to demand encrypted audio. Codecs default to `PCMA/8000` and `PCMU/8000`. RTP defaults to 40000–40100.

`PATCH /v1/sip-accounts/trunk-main` keeps omitted fields. A non-empty `password` replaces the secret. An empty `password` keeps it. `account_id` in the body does not rename the row.

`POST /v1/sip-accounts/trunk-main/enabled` with `{ "enabled": true }` does not reset other fields.

`DELETE /v1/sip-accounts/trunk-main` removes the channel.

Creating, changing, enabling, or deleting a channel through this API reloads registration. Your program does not restart DotSIP for that.

A provider's number and a GSM gateway are both SIP channels; the body is the same.

The answer to the create does not prove the login. `registration` in it is `registering`. Test it:

`POST /v1/sip-accounts/trunk-main/test` with the body `{}` answers `200` and `{ "ok": true, "item": { "account_id": "trunk-main", "registered": true, "result": "registered", "summary": "Registration succeeded.", "lines": ["..."] } }`. Read `registered`. With `false`, `result` says why ([system-api.md](system-api.md)).

## SIP settings

`PATCH /v1/sip-settings`

```json
{ "incoming_account_ids": ["trunk-main"] }
```

A channel takes incoming calls only when its id is in this list. The field replaces the stored list: read `GET /v1/sip-settings` first and send the ids that should stay. Needs the scope `system:write`. The other fields are in [system-api.md](system-api.md).

## Group

`POST /v1/groups`

```json
{ "id": "reception", "label": "Reception", "members": ["101", "102"] }
```

`members` may be a comma-separated string. The same key on PATCH replaces the whole membership. Omit it to keep the current members. `id` `all` cannot be changed or deleted. A built-in group cannot be deleted.

The item is `{ "id", "label", "builtin", "members" }`.

## Route

`POST /v1/routes`

```json
{
  "id": "route-desk",
  "scheme": "http",
  "url": "http://127.0.0.1:9098/route",
  "verify_ssl": false,
  "timeout_ms": 5000
}
```

`url` is required. `scheme` is `https`, `http`, `wss`, or `ws`. Anything else is stored as `https`. Omitted `verify_ssl` on create means true. A non-numeric `timeout_ms` becomes 5000.

The item is `{ "id", "scheme", "url", "verify_ssl", "timeout_ms" }`. `verify_ssl` is a boolean.

This URL is where DotSIP posts `dotsip.route`. Implement it as in [api-server.md](api-server.md).

## Right

`POST /v1/rights`

```json
{ "id": "right-staff", "label": "Staff", "value": "staff" }
```

The item adds `is_default`. This API does not change which right is the default. Seeded rights `right-1` through `right-5` already exist. `right-1` is the default. Rights are labels, not ranks: `right-5` does not include `right-1`. A tool is offered on a call only when it lists the exact right the route gave that call.

## Tool

`POST /v1/tools`

```json
{
  "id": "search_slots",
  "description": "Find free times on a day the caller named. Do not invent a time.",
  "endpoint": "http://127.0.0.1:9098/tool",
  "parameters": {
    "type": "object",
    "properties": {
      "day": {
        "type": "string",
        "description": "The day they asked for, YYYY-MM-DD, for example 2026-09-28."
      }
    },
    "required": ["day"],
    "additionalProperties": false
  },
  "rights": ["right-1"]
}
```

`endpoint` is required. The item returns `parameters` as a JSON string, not an object. `rights` is an array. On PATCH, omit `rights` to keep them. Send `rights` to replace the whole set. Deleting a tool removes it from agents.

Read `rights` in the answer: an id that does not exist was skipped, and a tool without the right of the call is never offered. `description` is what makes the model call the tool at the right moment: say when to call it, what it does, and what the model must not invent. Do not create a tool for hanging up; `end_call` exists and every call has it ([ending-a-call.md](ending-a-call.md)).

How to write `parameters` is in [tool-parameters.md](tool-parameters.md).

## Model key

The OpenAI key is stored on the model, not on the agent. `GET /v1/models` lists the models; note the numeric `id` of the `live` model the agent will use and of the `responses` model of its tool router (`GET /v1/routers/tool-router-builtin`, field `model_id`).

`PATCH /v1/models/1`

```json
{ "api_key": "sk-your-openai-key" }
```

`200` with the item; `has_api_key` is `true`. The key is write-only and needs the scope `credentials:write`. Send the same request for the `responses` model. A call whose model has no key rings and drops; nothing refuses the agent before that. ElevenLabs, Google and xAI keys are not here: they are `voice_api_key` on the agent.

## Agent

`POST /v1/agents`

```json
{
  "id": "agent-desk",
  "live_model": "1",
  "router_id": "tool-router-builtin",
  "tools": ["search_slots"],
  "voice_provider": "openai",
  "voice_config": { "first_message": "Good morning, how can I help you?" },
  "prompt": "You are the desk. You find free times for callers. You never invent a time."
}
```

The prompt is the short form of [agent-prompt.md](agent-prompt.md), section The prompt to start with: who the agent is, what it does, what it must never invent. It says nothing about the end of the call and serves every voice provider; the built-in prompts carry the ending. The optional longer prompts of that page spell the ending out and differ by voice arrangement. `tools` lists your own tools; `end_call` is offered on every call without being listed. `voice_config` takes only the keys of the agent's provider: for OpenAI that is `first_message` and `language`. Another key is `400` and names the unknown keys. `voice_provider` is fixed when the agent is created.

`live_model` is the integer id of a live model, or that model's name. Only an OpenAI voice uses it. The item returns `live_model`, `router_id`, `prompt`, `tools`, `payload`, `tool_delivery`, and `end_call_seconds`. The token is never returned. `tool_delivery` is `all` or `open`. `end_call_seconds` is the farewell cap, 1 to 30, default `4`. On PATCH, omit `tools` to keep them. Send `tools`, even as `[]`, to replace them. Omit `payload`, `prompt`, `live_model`, `router_id`, `tool_delivery`, or `end_call_seconds` to keep the stored value.

`router_id` defaults to `tool-router-builtin`. Create another router only when this agent needs a different picker prompt or a different text model:

```json
{
  "id": "router-billing",
  "prompt": "Pick a billing tool only. If the caller is not asking about a bill, pick none.",
  "model_id": "1"
}
```

`PATCH /v1/routers/tool-router-builtin` returns 409. The builtin prompt is edited in the admin. A router created here is external. On a live call DotSIP still uses its prompt and text model inside the voice session. It does not POST the router URL.

## Place a call

`POST /v1/calls/originate`

```json
{
  "to": "+421901234567",
  "extension": "101",
  "sip_account": "trunk-main",
  "caller_id": "Front desk",
  "behavior": "incoming",
  "route": "route-desk"
}
```

`201` is `{ "ok": true, "call_id": "<id>" }`. Optional `idempotency_key` (alias `invocation_id`) is a JSON field on this body. The same key and the same body returns the first result. The same key with a different body returns `409`. That field is not the `Idempotency-Key` header DotSIP sends when it calls a tool endpoint. After the far end answers, DotSIP posts `dotsip.route` to the selected route unless `behavior` is `none` and `route` is omitted. The three behaviors are in [integration-api.md](integration-api.md). A tool on your server cannot place this call. Only this request can.

## Read before you write

`GET /v1/extensions`, `/v1/sip-accounts`, `/v1/routes`, `/v1/groups`, `/v1/rights`, `/v1/tools`, `/v1/routers`, `/v1/models`, and `/v1/agents` each return `{ "ok": true, "items": [ ... ] }`. Add `/{id}` for one item. Use the list to find ids before you patch. A second create of the same id is `409`.

## Check after a call

`GET /v1/history?limit=1` returns the newest finished call with its `call_id` and `result`. `GET /v1/history/{call_id}` adds `steps`, the tools that ran in order (each with `ts` and `kind`), and `transcript`. A call the agent ended has `result` `hangup` and a last step with `kind` `end_call`. A call with `result` `ended` and no `end_call` step was ended by the caller. Both need the scope `recordings:read`. The table of what each picture means is in [agent-handbook.md](agent-handbook.md), section After the first call.
