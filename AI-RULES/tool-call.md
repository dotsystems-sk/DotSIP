# Tool call JSON

With an OpenAI voice the live voice model does not choose the catalog tool. The text model of the agent's tool router does, as in [tool-router.md](tool-router.md). With ElevenLabs in direct mode, with Gemini and with Grok the speaking model chooses it itself. The request below is the same in every case. DotSIP then POSTs the chosen call to that tool's endpoint. The endpoint URL is taken from the tool row. `https` and `wss` verify TLS. `http` and `ws` do not.

The whole JSON object returned by the endpoint is given back to the live model as the tool result. Two fields are also applied to the call, as listed below.

UTF-8 JSON. `Content-Type: application/json`.

## Request

| Field | Meaning |
| --- | --- |
| `format` | `dotsip.tool-call`. |
| `format_version` | `1`. |
| `call_id` | Call id. |
| `tool` | Tool id. |
| `arguments` | Object. Empty when the router sent none. |
| `invocation_id` | Id of this use of the tool. Also sent as the HTTP header `Idempotency-Key`. A repeat after a network error carries the same id: return the same result and do not do the work twice. |
| `tool_call_id` | The same id, under the name the voice model uses. |
| `caller.number` | Caller number, or `null`. |
| `caller.name` | Display name, or `null`. |
| `caller.rights` | Right id stored on this call, or `null`. |

```json
{
  "format": "dotsip.tool-call",
  "format_version": 1,
  "call_id": "c-7f3a",
  "tool": "lookup_price",
  "arguments": { "item": "member" },
  "caller": {
    "number": "+421901234567",
    "name": "Peter",
    "rights": "right-3"
  }
}
```

## Response

No field is required for the body to be returned to the model. `ok` false marks the dispatch as an error the model can say. A timeout, a non-object, or a transport error becomes `{ "ok": false, "error": "..." }` inside DotSIP. The call's right and prompt stay as they were in that case.

| Field | Applied to the call |
| --- | --- |
| `ok` | `true` is success. `false` is an error result. Missing `ok` is treated as not ok. |
| `result` | Not interpreted. The model reads it inside the JSON. |
| `error` | Not interpreted beyond being part of the JSON. |
| `prompt` | When non-empty, appended to the live instructions for this call through `session.update`. The model still sees `prompt` in the result. |
| `rights` | Ignored. One right stays on the call for its whole life. A tool result cannot replace it. |
| `agent` | When non-empty, switches to that agent. Rights stay. `prompt` on the same object is the new agent's extra instruction. The new tool list is bound for the next dispatch. The already open live session is not pushed a replacement tool schema. |
| `call` | Optional object with the same shape as one route action: `transfer`, `forward`, `hangup`, or `announce`. `place` is the same bridge as `forward`. DotSIP runs it after the agent has been given this result and the spoken sentence has gone quiet. The whole object is removed before the model sees the body, so an extension or a dialed number inside it is not read aloud. |
| `do` | `transfer`, `queue`, or `callback`. Runs on this call when `ok` is true and `call` is absent. Stripped before the model sees the body. |
| `phone` | Extension or number for `transfer`. For `queue`, one extension. Stripped before the model sees the body. `transfer` is not sent when that extension is `busy` or `unavailable`. The model then receives `result.line` and a message that the line is busy or unavailable. `idle` and `unknown` still transfer. |
| `phones` | List or comma-separated extensions for `queue`. |
| `group` | Group id for `queue`. Members are added, at most 8. |
| `delay_seconds` | For `callback`. 0 to 1800. Omitted, or not an integer, means 5. The caller is dialled back after this call ends. |
| `timeout_ms` | For `queue`. 1000 to 300000. Default 120000. The wait still ends after about 60 seconds, and then the first extension is used. |

```json
{
  "ok": true,
  "result": { "price": "12 EUR" },
  "prompt": "Offer the member price."
}
```

```json
{
  "ok": true,
  "agent": "agent-warehouse",
  "prompt": "The caller asked for the warehouse."
}
```

`result`, `prompt`, `agent`, and one `do` may all be on this object. An unknown `agent` id does not switch. `end_call` with `ok` true hangs up and does not run `do` only when `agent` is absent or empty. A non-empty `agent` skips the hangup, and `do` may still run. `to` and `extension` are stripped and are not used as `phone`. Route fields `on_busy`, `on_fail`, `callback_url`, `media`, `url`, `mode`, and `digits` are not executed here.

The model does not receive a result that contains the keys `extension`, `klapka`, `sip_uri`, `target_uri`, `refer_uri`, `uri`, `extension_status_resource`, `phone_e164`, `e164`, or `dest_uri`, or a string that starts with `sip:`, `sips:`, or `tel:`. That refusal also skips `do` on the same reply. A result over 32768 bytes is truncated. How this combines with a route plan is in [combinations.md](combinations.md).

## `x-dotsip-wait`

On the tool's parameter schema, not on this request.

| Value | Behaviour |
| --- | --- |
| Omitted, or true | The model waits. The endpoint JSON is the tool result. |
| false, `0`, `no`, `off` | The model is given `{ "ok": true, "pending": true, "tool": "<id>" }` immediately. When the endpoint returns, the outcome is given as a fact. A separate policy sentence asks the model to speak one short sentence if the caller should hear it. The endpoint JSON is not an instruction. |

## `x-dotsip-effects`

On the same parameter schema. Omitted means the result cannot carry `agent`, `prompt`, or `do`. Present means only the named effects run: `read`, `business-write`, `transfer`, `queue`, `callback`, `switch-agent`, `prompt`. See [tool-parameters.md](tool-parameters.md).

The same `tool_call_id` is reserved in SQLite before the endpoint runs. A repeat with the same arguments returns the stored result and does not run `do` again, including after a process restart. A repeat with different arguments is `tool_call_conflict` and has no effect. This is idempotent delivery, not a promise that the customer endpoint ran exactly once.
