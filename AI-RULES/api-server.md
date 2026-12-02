# The server DotSIP calls

This is the application you write. DotSIP calls it. You do not call these paths on DotSIP. The other direction, where your program creates extensions and places calls, is [api-client.md](api-client.md).

One process is enough. It listens on the URL you stored on the route row and on each tool row. UTF-8 JSON. Answer with `Content-Type: application/json`. Read the `format` field and branch. A body that is not a JSON object ends the route attempt. A tool timeout is 5000 ms. The route timeout is `timeout_ms` on the route row. Callbacks from a running plan also wait 5000 ms.

| `format` DotSIP posts | When | What you return |
| --- | --- | --- |
| `dotsip.route` | Before answer, and after an originate when a route is selected | A plan. See [route-decision.md](route-decision.md). |
| `dotsip.tool-call` | The voice agent called one tool | `{ "ok": true, "result": { ... } }` plus an optional `do`. See [tool-call.md](tool-call.md). |
| `dotsip.dtmf` | Gather finished and no digit key matched | A plan, or `{}` to continue |
| `dotsip.hook` | A `hook` command ran | A plan, or `{}` to continue |
| `dotsip.line` | Before a transfer that has a callback URL | A plan takes over and the refer is not sent. `{}` lets the transfer proceed |
| `dotsip.transfer-result` | The refer failed | A plan, or `{}` so `on_fail` can run |
| `dotsip.dial` | A parallel dial connected | Same keys as `dotsip.line`, `status` is `answered` |
| `dotsip.recording` | A `record` command finished | A plan, or `{}` |

`dotsip.tool-router` is not posted on a live call. Do not wait for it. The voice model does not pick the tool. The text model in that session does, from the full schemas it was given at start. Your server only runs the tool the text model already named. See [call-flow.md](call-flow.md) and [tool-router.md](tool-router.md).

## Route

DotSIP posts `dotsip.route` to the route URL. Your handler is the whole dialplan. There is no hours table and no caller directory in DotSIP. Match `caller.number`, `dialed`, `direction`, and `caller.groups` yourself.

When an extension dials, `direction` stays `inbound`, `caller.number` is the extension, and `dialed` is the destination. DotSIP does not connect that destination by itself. For another extension return `dial` with `phones`. For an outside number return `forward` with `account` and `number`, never `dial` with `number` (see [case-studies.md](case-studies.md)). `direction` `outbound` appears only after `POST /v1/calls/originate` with `behavior` `outbound`. Worked examples are in [scenarios.md](scenarios.md).

A tool `callback` dials the same caller after the first call ends. When that leg is answered, DotSIP POSTs `dotsip.route` with `direction` `callback`, `parent_call_id`, and `reason` `callback`. It does not call your tool URL. Return `answer` with an agent to open that agent, including the right, the prompt, and recording. `hangup` with `error` is retried. `hangup` without `error`, or a plan with no known agent, cancels the job.

```json
{
  "format": "dotsip.route",
  "format_version": 1,
  "direction": "inbound",
  "call_id": "c-7f3a",
  "sip_account": { "id": "trunk-main", "name": "trunk-main" },
  "sip_phone": null,
  "dialed": "101",
  "route": "route-desk",
  "caller": {
    "number": "+421901234567",
    "name": null,
    "rights": null,
    "groups": []
  }
}
```

`caller.rights` on this request is always empty. You assign the right in the reply. `caller.name` on a real inbound call may already be a display name. After `POST /v1/calls/originate` it is always empty.

Return a plan. The smallest one that speaks:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "agent",
      "agent": "agent-desk",
      "rights": "right-1",
      "user": "Peter",
      "prompt": "The caller is Peter. Use the informal address."
    }
  ]
}
```

Branch inside this one handler:

| You decide | Reply |
| --- | --- |
| Closed | `answer`, `play`, `hangup` |
| Open, talk to the desk | `answer`, then `agent` |
| Known person | Same agent, a stronger `rights`, plus `user` and `prompt` |
| Menu first | `answer`, `play`, `gather`. Put `agent` inside the digit branch that should start it |
| Refuse | `{ "do": "reject" }` or `{ "do": "hangup" }` inside `commands` |

`agent` ends that list. Commands after it do not run. A later move of the call is a tool reply, not another route command. Combinations are in [combinations.md](combinations.md). Worked desks are in [scenarios.md](scenarios.md).

`rights` must be an id that exists. An unknown id does not fall back to the default, so the call gets none of your tools. Omit `rights` to use the right whose `is_default` is 1.

## Tool

DotSIP posts `dotsip.tool-call` to the `endpoint` stored on that tool. Not to the route URL. One path can serve every tool. Read `tool`.

```json
{
  "format": "dotsip.tool-call",
  "format_version": 1,
  "call_id": "c-7f3a",
  "tool": "search_slots",
  "arguments": { "day": "2026-09-28" },
  "caller": {
    "number": "+421901234567",
    "name": "Peter",
    "rights": "right-1"
  }
}
```

`caller.groups` is not included. `arguments` is the object the text model sent.

Facts the caller may hear:

```json
{
  "ok": true,
  "result": { "day": "2026-09-28", "slots": ["09:00", "09:20"] }
}
```

`ok` false, or a missing `ok`, is an error the model can say. Put the sentence in `error` or in `result`.

Move the current call. `ok` must be true. The target is `phone`, never `to` or `extension`.

```json
{
  "ok": true,
  "result": { "message": "I am connecting you with the reception. Goodbye." },
  "do": "transfer",
  "phone": "101"
}
```

| `do` | Fields | Effect |
| --- | --- | --- |
| `transfer` | `phone` | Refer this call. `busy` and `unavailable` do not transfer. `idle` and `unknown` do. |
| `queue` | `phone`, `phones`, or `group` | Wait, then transfer to the first idle extension. After about 60 seconds the first extension is used anyway. |
| `callback` | `delay_seconds` 0 to 1800. Omitted or not an integer means 5. | After this call ends, dial the current caller. Do not send the number. |

`prompt` on the same object is extra instruction for the rest of this call. `agent` switches to that agent when the id exists. Rights stay. `end_call` with `ok` true hangs up and does not run `do` when `agent` is absent or empty. A non-empty `agent` skips the hangup, and `do` may still run.

Do not put an extension, a SIP URI, or a secret in `result`. The model reads it. These keys are refused, the model does not get the result, and `do` on that reply does not run: `extension`, `klapka`, `sip_uri`, `target_uri`, `refer_uri`, `uri`, `extension_status_resource`, `phone_e164`, `e164`, `dest_uri`. A string that starts with `sip:`, `sips:`, or `tel:` is refused too.

DotSIP confirms `end_call` itself, so your server is normally not asked about it, and needs no branch for it. Only when you pointed the tool `end_call` at your endpoint (an option not called on DotSIP 0.2.0): for the tool name `end_call` return `{ "ok": true, "result": { "reason": "goodbye" } }`. Other accepted reasons: `caller_requested`, `out_of_scope`, `no_target`, `busy_no_alternative`, `tool_limit`. Any other text still hangs up, with reason `goodbye`. An endpoint that answers `ok` false for `end_call` leaves the caller on the line. See [ending-a-call.md](ending-a-call.md).

## Callbacks

These go to `callback_url` or `url` on a command, not to the tool endpoint. `caller` here is only `{ "number" }`. When `wait` is true (the default), a JSON object you return that contains `commands`, `action`, or `do` becomes the next plan. `{}` or a body without those keys is ignored and the plan continues. `wait` false posts and drops your body.

Digit gather posts `dotsip.dtmf` only when no digit key matched:

```json
{
  "format": "dotsip.dtmf",
  "format_version": 1,
  "call_id": "c-7f3a",
  "digits": "12",
  "timeout": false,
  "caller": { "number": "+421901234567" }
}
```

A transfer callback receives `dotsip.line` first. `status` is `idle`, `busy`, `unavailable`, or `unknown`. If you return a plan, the refer is not sent.

```json
{
  "format": "dotsip.line",
  "format_version": 1,
  "call_id": "c-7f3a",
  "phone": "102",
  "status": "idle",
  "caller": { "number": "+421901234567" }
}
```

`dotsip.transfer-result` uses the same keys. `status` is `no_answer` or `failed`.

`dotsip.hook` carries `event` from the command. `dotsip.recording` carries `file` and `digits`. `dotsip.dial` uses the line keys with `status` `answered`. `phone` on that callback is the winning leg id, not the extension.

## What this server does not do

It does not create extensions, SIP channels, or agents. That is [api-client.md](api-client.md). It does not choose the tool on a live call. It does not change the caller's right after the route reply.
