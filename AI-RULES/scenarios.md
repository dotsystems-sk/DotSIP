# Scenarios

This is the map from a real desk to the rows and JSON you create. Field rules stay in the other documents. Limits on what may share one reply are in [combinations.md](combinations.md).

DotSIP has no dialplan and no opening-hours table. Your HTTP server is the dialplan. It receives `dotsip.route` and returns the plan for that call. The same process can answer `dotsip.tool-call`.

## Before the first call

A person does these in the admin. You cannot do them through the tables or the integration API.

1. Create an API key, turn it on, and copy the secret and the port. After the secret is hidden, it cannot be read back. Send it as `Authorization: Bearer` or `X-Api-Key` to `http://<host>:<port>`.
2. Put WAV files in `data/media/` next to the database yourself. There is no upload call. A missing file skips that `play` and the next command still runs. A `url` on `play` fetches the WAV instead.
3. The telephony runtime must be running before `POST /v1/calls/originate`. Otherwise the answer is `503` with `"error": "runtime"`.

Everything else goes through the integration API, in this order: check the rights, create the route, the tools, store the key of the voice provider, create the agent, the SIP account, and put the account into the incoming accounts. The order with every request and its answer is [first-line.md](first-line.md). The bodies are in [api-client.md](api-client.md). The same rows as SQL are in [sqlite-for-agents.md](sqlite-for-agents.md). Passwords go through the integration API. A SIP channel created or changed through that API reloads registration. A SIP channel written only as SQL needs a restart.

The OpenAI key is stored on the model: `PATCH /v1/models/{id}` with `{"api_key": "sk-..."}` and the numeric `id` from `GET /v1/models`. A call whose live model has no key never opens the voice session. `live_model` `"1"` in the examples is only an example. Use the `id` of a model with `role` `live` from that list.

`right-1` is the default and means an unknown caller. `right-5` is the strongest seeded right. They are not ranks. A tool is offered only when the agent lists it and the tool lists the exact right this call sends. Link the tools you create to every right that should see them. The seeded placeholder tools (`list_phones`, `get_phone`, `search_contacts`, `prepare_transfer`) are linked only to `right-5` and point at `http://127.0.0.1:9099/tool`, where nothing listens. They are not part of your desk: create your own tools.

`end_call` is offered on every call, whatever the agent lists and whatever right the call has. DotSIP confirms it itself; no endpoint of yours is involved. Keep the row and do not create another tool for hanging up. A spoken goodbye does not end a call: the agent prompt must make the model call `end_call`. See [ending-a-call.md](ending-a-call.md).

Before anyone dials, run the checklist in [agent-handbook.md](agent-handbook.md), section Before the first call.

## Which pieces a situation uses

| Situation | Your server decides | Plan you return |
| --- | --- | --- |
| Someone calls the number and should talk to the desk | Match nothing, or match the open hours | `answer`, then `agent` |
| A known person should hear a different tone or see more tools | Match `caller.number` | Same agent, different `rights`, `user`, and `prompt` |
| Closed, message, hang up | Your clock says closed | `answer`, `play`, `hangup` |
| Press 1 for reception, 2 for a queue | Open, and you want a menu before any agent | `answer`, `play`, `gather`. Put `agent` inside a digit branch |
| Ring a group, and if all are busy play a message | The menu digit or the tool result | `queue` with `on_fail`, or a tool `do` of `queue` |
| The caller is on the line with the agent and then asks for a person | The tool endpoint | Tool reply with `do` `transfer`, `queue`, or `callback` |
| An extension dials out | `phones.outbound_route`. `direction` stays `inbound`. `caller.number` is the extension. `dialed` is the destination | Another extension: `dial` with `phones`. An outside number: `forward` with `account` and `number`, never `dial` with `number`. DotSIP does not connect the destination by itself. See [case-studies.md](case-studies.md) |
| You place the call yourself | `POST /v1/calls/originate` | After answer, the route you selected runs |

Anything you want to happen after the agent is already speaking belongs in a tool reply. Commands written after `agent` in the route list do not run.

## 1. A desk

One agent, one SIP account, one tool for a lookup. Strangers get `right-1`. Hanging up needs no tool of yours. The complete version of this setup, with the key, the SIP account and the checks, is [first-line.md](first-line.md).

Create the tool and the agent:

```http
POST /v1/tools
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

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

```http
POST /v1/agents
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

`live_model` is the id of a live model row, or that row's name. The router stays `tool-router-builtin` unless this agent needs a different picker prompt. The prompt is the short form of [agent-prompt.md](agent-prompt.md): the job, and what must never be invented. It serves every voice provider; the end of the call is carried by the built-in prompts.

```http
POST /v1/routes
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

Point the trunk at it with `inbound_route` `route-desk` on the SIP channel. Your `/route` answers:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "agent", "agent": "agent-desk", "rights": "right-1" }
  ]
}
```

Your `/tool` for `search_slots` returns `{ "ok": true, "result": { "day": "2026-09-28", "slots": ["09:00"] } }`. Your server is not asked about `end_call`: DotSIP confirms it itself.

How to write the prompt, the tool description, and the parameters is in [agent-prompt.md](agent-prompt.md) and [tool-parameters.md](tool-parameters.md).

## 2. A known caller on that same desk

Keep one agent. Change the route reply, not the saved prompt.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "agent",
      "agent": "agent-desk",
      "rights": "right-5",
      "user": "Peter",
      "prompt": "The caller is Peter. Address him by name and use the informal form."
    }
  ]
}
```

Tools linked only to `right-5` appear for Peter and stay hidden for `right-1`. The tone in `prompt` lasts this call only. See [call-personalization.md](call-personalization.md).

## 3. An office line with a menu

Trunk `trunk-main`, extensions `101` and `102`, group `reception`, inbound route on the trunk. Extension `101` also has an outbound route for when that phone dials out. Passwords and the channel fields are in [integration-api.md](integration-api.md) and [sqlite-for-agents.md](sqlite-for-agents.md).

```http
POST /v1/groups
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{ "id": "reception", "label": "Reception", "members": ["101", "102"] }
```

Group `all` starts empty. Insert members yourself. A group id used in `queue` or `dial` rings only those members, at most 8.

One route URL serves every inbound call. Your code branches:

| Your decision | JSON |
| --- | --- |
| Closed | `answer`, `play` `closed.wav`, `hangup` |
| Open, menu | `answer`, `play` `menu.wav` with `barge_in` true, then `gather` |
| Digit `1` | `transfer` to `101`, and if that line is busy, `agent` |
| Digit `2` | `queue` the group, and if nobody is free, `play` then `hangup` |
| Timeout | `agent` |

`closed.wav` and `menu.wav` are files in `data/media/` next to the database. Mono PCM16, 8000, 16000, or 24000 Hz.

Closed:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "play", "media": "closed.wav" },
    { "do": "hangup" }
  ]
}
```

Open:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "play", "media": "menu.wav", "barge_in": true },
    {
      "do": "gather",
      "max_digits": 1,
      "timeout_ms": 8000,
      "digits": {
        "1": [
          {
            "do": "transfer",
            "phone": "101",
            "on_busy": [
              { "do": "agent", "agent": "agent-desk", "rights": "right-1" }
            ]
          }
        ],
        "2": [
          {
            "do": "queue",
            "group": "reception",
            "timeout_ms": 60000,
            "on_fail": [
              { "do": "play", "media": "busy.wav" },
              { "do": "hangup" }
            ]
          }
        ],
        "timeout": [
          { "do": "agent", "agent": "agent-desk", "rights": "right-1" }
        ]
      }
    }
  ]
}
```

Put the agent inside the branch that should start it. A gather with no matching digit and no callback never reaches a command written after the gather.

When the caller is already talking to `agent-desk` and asks for a person, the tool returns the move. Do not put that transfer in the route list after `agent`.

```json
{
  "ok": true,
  "result": { "message": "I am connecting you with the reception. Goodbye." },
  "do": "transfer",
  "phone": "101"
}
```

A queue from a tool uses `do` `queue` and has no `on_fail`. After the wait it transfers to the first extension anyway. A route `queue` does the opposite: it runs `on_fail` and does not transfer. Both stop after about a minute even when `timeout_ms` is larger, unless the route queue plays a WAV during the wait.

A callback is not a queue:

```json
{
  "ok": true,
  "result": { "message": "I will call you back. You can hang up now." },
  "do": "callback",
  "delay_seconds": 30
}
```

The call still has to end, usually with `end_call`. DotSIP then dials that same caller. The tool does not send the number.

## 4. A second desk

A billing desk is another agent and other tools. The same route URL can return it. How the right stays fixed when a tool switches agents is in section 9.

## 5. An extension dials

Set `outbound_route` on the extension to a route id. When `101` dials `102` or an outside number, DotSIP asks that route. `direction` stays `inbound`. `caller.number` is `101`. `dialed` is what they dialed. `caller.groups` lists groups that contain `101`.

DotSIP does not connect the destination by itself. Another extension: reply `dial` with `phones` (or `transfer`). An outside number: reply `forward` with the outgoing SIP account and the number. Do not use `dial` with `number` here: it hands the number back to the softphone in a SIP REFER, the softphone tries to call it itself, it rings in the softphone and the number is never called. See [case-studies.md](case-studies.md).

```json
{
  "format": "dotsip.route",
  "format_version": 1,
  "direction": "inbound",
  "call_id": "c-7f3a",
  "sip_account": { "id": "trunk-main", "name": "trunk-main" },
  "sip_phone": null,
  "dialed": "102",
  "route": "route-out",
  "caller": { "number": "101", "name": null, "rights": null, "groups": [] }
}
```

Ring the other extension. If it is busy, start the desk. If nobody answers, hang up.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "transfer",
      "phone": "102",
      "timeout_ms": 20000,
      "on_busy": [
        { "do": "agent", "agent": "agent-desk", "rights": "right-1" }
      ],
      "on_fail": [
        { "do": "hangup" }
      ]
    }
  ]
}
```

Call an outside number instead. `account` is the id of an outgoing SIP account. DotSIP dials the number through it and bridges the audio to the extension:

```json
{
  "format_version": 2,
  "commands": [
    {
      "do": "forward",
      "account": "trunk-main",
      "number": "+421901234567",
      "timeout_ms": 30000
    }
  ]
}
```

Nobody answering asks the route again with `transfer_failed`; reply `hangup` there.

Ring a group together. The first idle extension that answers wins. At most 8 members. If they cannot be rung together, they are tried one after another.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "dial",
      "group": "reception",
      "mode": "parallel",
      "timeout_ms": 25000,
      "on_fail": [
        { "do": "play", "media": "nobody.wav" },
        { "do": "hangup" }
      ]
    }
  ]
}
```

Hold for the group, then give up:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "queue",
      "group": "reception",
      "timeout_ms": 60000,
      "media": "hold.wav",
      "on_fail": [
        { "do": "play", "media": "busy.wav" },
        { "do": "hangup" }
      ]
    }
  ]
}
```

An extension with an empty outbound route does not use this. The call then follows the trunk inbound route when that channel is the one in use, otherwise `route-tools`.

A tool `transfer` cannot carry `on_busy`. The line check happens inside DotSIP, and the model hears `result.line` when the line is busy or unavailable.

## 6. You place the call

`POST /v1/calls/originate`. Pick one behavior. Bodies are in [api-client.md](api-client.md).

| `behavior` | After the far end answers |
| --- | --- |
| `incoming` | `dotsip.route` with `direction` `inbound`. `caller.number` is `to`. `dialed` is the extension or `caller`. |
| `outbound` | `dotsip.route` with `direction` `outbound`. `caller.number` is the extension. `dialed` is `to`. Without `route`, that extension must have an outbound route or the call is not placed. |
| `none`, no `route` | No route POST. The answered call stays up with no agent and no plan. |
| `none`, with `route` | That route, shaped like `incoming`. |

Outbound request your server receives:

```json
{
  "format": "dotsip.route",
  "format_version": 1,
  "direction": "outbound",
  "call_id": "c-7f3a",
  "sip_account": { "id": "trunk-main", "name": "trunk-main" },
  "sip_phone": null,
  "dialed": "+421901234567",
  "route": "route-out",
  "caller": { "number": "101", "name": null, "rights": null, "groups": [] }
}
```

A confirm-by-digit plan for that call. On `dotsip.dtmf`, `dotsip.line`, and the other command callbacks, `caller.number` is the number that was rung (`to`), not the extension from the route request. A matching digit key runs its command list. A waited callback that returns a plan runs that plan instead.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "play", "media": "confirm.wav" },
    {
      "do": "gather",
      "max_digits": 1,
      "callback_url": "http://127.0.0.1:9098/route",
      "digits": {
        "1": [{ "do": "hangup" }],
        "timeout": [{ "do": "hangup" }]
      }
    }
  ]
}
```

A tool cannot place a second call. Originate is this HTTP call, made by your program, not by a tool result.

## 7. Callback return

The tool returns `do` `callback`, the model speaks `result.message`, then `end_call` hangs up. After `delay_seconds` from the end of that call, DotSIP dials the same caller.

When that return leg is answered, DotSIP POSTs `dotsip.route` with `direction` `callback`, `parent_call_id`, and `reason` `callback`. Your reply chooses the agent, the right, the prompt, and the recording. Your tool URL is not asked on that leg. A reply with no known agent cancels the job. `hangup` with `error` is tried again.

## 8. Recording one call

Global recording is the settings `recording.enabled` and `recording.folder`. To drop or rename a single call, put `recording` on the route reply or on the originate body. Turning a global recording off for one call requires `overwriteglobal` true and `record` false. See [recording.md](recording.md).

```json
{ "recording": { "record": false, "overwriteglobal": true } }
```

```json
{
  "format_version": 2,
  "recording": { "record": true, "overwriteglobal": true, "path": "D:/recordings", "name": "peter.wav" },
  "commands": [
    { "do": "answer" },
    { "do": "agent", "agent": "agent-desk", "rights": "right-5", "user": "Peter" }
  ]
}
```

The command `record` inside `commands` is a different thing. It captures one slice of caller audio and posts `dotsip.recording`. It does not replace the whole-call file.

## 9. Two agents

Create `agent-desk` with the desk tools and `agent-billing` with the billing tools. Link each tool to the right that may see it. The same route URL returns one or the other:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "agent", "agent": "agent-billing", "rights": "right-3" }
  ]
}
```

A tool on the desk can switch later with `"agent": "agent-billing"`. The right stays the one the call started with. The tool list is rebuilt for the new agent: only tools checked on that agent and on that same right are offered. A billing tool linked only to `right-3` is absent on a call that started with `right-1`. Create `router-billing` only when the picker prompt or the text model must differ. The router URL is not called on a live call.

The seeded placeholder tools such as `list_phones` are linked only to `right-5` and point at `http://127.0.0.1:9099/tool`. They belong to neither agent. Create your own tools.

## What you do not add

- A schedule table, a caller directory inside DotSIP, or a second dialplan. Hours and people live in your route server.
- A tool result that changes `rights`, places a new outbound call, or carries `on_busy`. Those route fields belong in the route plan.
- The parameters JSON inside the agent prompt. The model already receives the schema.
- Secrets or the API token hash.
