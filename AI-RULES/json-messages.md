# JSON messages on a call

Every JSON object DotSIP posts during a call, and the object you send back. UTF-8. `Content-Type: application/json; charset=utf-8`. `Accept: application/json`. `User-Agent: DotSIP-Route/1`. HTTP is one POST. WebSocket is one message out and one message back, then the connection closes.

Field lists that are longer than these examples stay in the linked documents.

## 1. Incoming call, before answer

DotSIP has not picked up. It POSTs this to the route URL.

```json
{
  "format": "dotsip.route",
  "format_version": 1,
  "direction": "inbound",
  "call_id": "c-7f3a",
  "sip_account": { "id": "trunk", "name": "trunk" },
  "sip_phone": null,
  "dialed": "101",
  "route": "route-desk",
  "caller": {
    "number": "+421905123456",
    "name": null,
    "rights": null,
    "groups": []
  }
}
```

| Field | What it is |
| --- | --- |
| `direction` | `inbound` on a call that arrived. `outbound` after originate with `behavior` `outbound`. `callback` after a scheduled return call is answered. |
| `call_id` | Id of this call. Send it back only if you want. DotSIP does not require it on the reply. |
| `sip_account` | `{ "id", "name" }`. Both strings are the SIP channel id. `null` when there is no channel. |
| `sip_phone` | `null` for a caller from a SIP account. An object with `user` when the caller is one of DotSIP's own phones. See [route-decision.md](route-decision.md). |
| `dialed` | User part of what was dialed, or `null`. |
| `route` | Id of the route row being asked. |
| `caller.number` | Caller number, or `null`. |
| `caller.name` | Known display name, or `null`. The number is not copied into the name. |
| `caller.rights` | Always `null` on this request. You assign the right in the reply. |
| `caller.groups` | Groups that contain this number. Each item is `{ "id", "label", "phones" }`. `phones` is the list of extension users in that group. Empty array when the number is in no group. |

Your reply starts the call. Minimum that answers with an agent:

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
      "prompt": "The caller is Peter. Use the informal address."
    }
  ]
}
```

`prompt` is appended to the agent prompt for this call only. `rights` filters tools. An unknown rights id does not fall back to the default, so no catalog tool is offered. `user` is the display name. Without `agent`, the voice agent does not start. `agent` ends the command list: anything after it does not run. Every command is in [route-decision.md](route-decision.md). What may be combined is in [combinations.md](combinations.md). Personalization is in [call-personalization.md](call-personalization.md).

A route POST that fails, times out, or is not an object becomes an internal hangup. You never receive that object.

After `POST /v1/calls/originate`, DotSIP can POST the same `dotsip.route` shape again. `caller.name` is then always `null`. `direction` is `inbound` or `outbound` as in [integration-api.md](integration-api.md). A callback leg uses `direction` `callback` and adds `parent_call_id` and `reason` `callback`. The reply must name a known agent. See [route-decision.md](route-decision.md).

## 2. Tool call, after the agent is speaking

The text model picked one tool. DotSIP POSTs this to that tool's endpoint. Not to the route URL.

```json
{
  "format": "dotsip.tool-call",
  "format_version": 1,
  "call_id": "c-7f3a",
  "tool": "search_slots",
  "arguments": { "day": "2026-09-28" },
  "caller": {
    "number": "+421905123456",
    "name": "Peter",
    "rights": "right-5"
  }
}
```

`arguments` is the object the model sent. `caller.groups` is not included. Timeout is 5000 ms. `https` and `wss` verify the certificate. `http` and `ws` do not.

You answer:

```json
{
  "ok": true,
  "result": {
    "day": "2026-09-28",
    "slots": ["09:00", "09:20"]
  }
}
```

`ok` true is success. Missing `ok` or `ok` false is an error the model can say. `result` is for the model. `prompt`, when non-empty, is appended to the live instructions. `agent`, when non-empty, switches agent. `rights` on this body is ignored.

To move the phone, add a command beside `result`. DotSIP removes it before the model sees the body. Do not put the extension inside `result`.

```json
{
  "ok": true,
  "result": { "message": "I am connecting you with the reception. Goodbye." },
  "do": "transfer",
  "phone": "200"
}
```

| `do` | Needs | Effect |
| --- | --- | --- |
| `transfer` | `phone` | Refer this call. Not sent when the line is `busy` or `unavailable`. `idle` and `unknown` transfer. |
| `queue` | `phone`, `phones`, or `group` | Wait, then transfer to the first idle extension. `timeout_ms` default 120000. |
| `callback` | `delay_seconds` | After this call ends, dial the current caller. 0 to 1800. Omitted or not an integer means 5. |

`action` is accepted as another name for `do`. `to` and `extension` are removed and are not the target. DotSIP confirms `end_call` itself; your endpoint receives it only when you pointed the tool `end_call` there ([ending-a-call.md](ending-a-call.md)). The tool name `end_call` with `ok` true hangs up and does not run `do` when `agent` is absent or empty. A non-empty `agent` skips the hangup, and `do` may still run. Put `result.reason` as `goodbye`, `caller_requested`, `out_of_scope`, `no_target`, `busy_no_alternative`, or `tool_limit`. One reply may also carry `prompt` and `agent` with that `do`. Details are in [tool-call.md](tool-call.md) and [combinations.md](combinations.md).

## 3. Tool router HTTP

A live call does not POST this. The text model inside the voice session picks the tool. The body exists for an external chooser that the call path does not run. Shape and reply are in [tool-router.md](tool-router.md).

```json
{
  "format": "dotsip.tool-router",
  "format_version": 1,
  "call_id": "c-7f3a",
  "router": "router-billing",
  "prompt": "Pick one tool or none.",
  "utterance": "What is the member price?",
  "caller": { "number": "+421901234567", "name": null, "rights": "right-3" },
  "tools": [
    { "name": "lookup_price", "description": "Returns a price.", "parameters": { "type": "object" } }
  ]
}
```

Reply, if that chooser is ever called: `{ "tool": "lookup_price", "arguments": { "item": "member" } }` or `{ "tool": null }`.

## 4. Callbacks while a route plan is running

These go to the `callback_url` or `url` on a command, not to the tool endpoint. `caller` here is only `{ "number" }`. On a real call that number is the caller. After `POST /v1/calls/originate` it is the number that was rung (`to`), even when the route request used the extension as `caller.number`.

### `dotsip.hook`

```json
{
  "format": "dotsip.hook",
  "format_version": 1,
  "call_id": "c-7f3a",
  "event": "hook",
  "caller": { "number": "+421901234567" }
}
```

### `dotsip.dtmf`

Gather finished and no digit key matched.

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

### `dotsip.line`

Before a transfer, when that command has a callback URL. `status` is `idle`, `busy`, `unavailable`, or `unknown`. Ringing counts as `busy`.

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

### `dotsip.transfer-result`

The refer failed, a parallel dial found nobody free, or a route queue wait ended. `status` is `no_answer`, `failed`, `busy`, or `timeout`. Same keys as `dotsip.line`.

### `dotsip.dial`

A parallel dial connected. Same keys as `dotsip.line`, `status` is `answered`, and `phone` is the winning leg id, not the extension.

### `dotsip.recording`

A timed capture inside a plan finished. This is not the whole-call recording.

```json
{
  "format": "dotsip.recording",
  "format_version": 1,
  "call_id": "c-7f3a",
  "file": "c-7f3a.wav",
  "digits": "12",
  "caller": { "number": "+421901234567" }
}
```

If `wait` is true, a JSON object you return that contains `commands`, `action`, or `do` is run as the next plan. Missing `wait` means true. `digits` are the keys pressed before the finish key or the timeout. The finish key is not included, so finish alone is `""`.

## What is not one of these messages

`dotsip.tool-result` is the object given back to the voice model. DotSIP does not POST it. Admin HTTP is [integration-api.md](integration-api.md), with `Authorization: Bearer` on the API-key port, and it does not use these `format` strings.
