# Tool router JSON

An agent has one tool router. Two kinds exist.

## Built-in

The built-in router `tool-router-builtin` does not receive its own HTTP request and it is not given a transcript as a separate field. It does not compare a tool name with the caller's words.

The agent's live model stays a voice model. It does not receive the tool schemas. When the voice session starts, the router's saved prompt is appended to the text model's instructions, and the full function schemas (name, description, parameters) are attached to that same text model. If the router has a saved text model, that model is the text model for this call. The list is the tools checked on the agent whose rights include the right on this call. The text model picks a tool inside that session and fills the arguments from the schema. The voice model keeps the conversation. Who sees which text is in [call-flow.md](call-flow.md).

## External

An external router is a row the operator created. It is always `kind` `external`. The chooser calls it only when `scheme` is `https` or `wss` and `url` is set. `http` and `ws` are not called. `verify_ssl` is sent as stored.

A live call does not run that chooser. The call keeps the voice session described above. The prompt and the text model saved on the router row, built-in or external, are what that session uses. The URL is not requested while the caller is speaking. Do not stand up a router server and wait for `dotsip.tool-router` on a call. The body below is the contract of the chooser. Tool endpoints in [tool-call.md](tool-call.md) are what a call actually POSTs.

The tool list is already filtered: tools checked on the agent whose rights include the right stored on this call. Endpoint URLs are not included.

UTF-8 JSON. `Content-Type: application/json` for HTTPS. For WSS, one message out and one message back, then the connection closes.

## Request

| Field | Meaning |
| --- | --- |
| `format` | `dotsip.tool-router`. |
| `format_version` | `1`. |
| `call_id` | Call id. |
| `router` | Router id. |
| `prompt` | Prompt saved on the router. |
| `utterance` | Latest caller text. Empty string when there is none. |
| `caller.number` | Caller number, or `null`. |
| `caller.name` | Display name, or `null`. |
| `caller.rights` | Right id stored on this call, or `null`. |
| `tools` | Array of `{ "name", "description", "parameters" }`. `parameters` is the argument schema, including `x-dotsip-wait` when the tool set it. |

```json
{
  "format": "dotsip.tool-router",
  "format_version": 1,
  "call_id": "c-7f3a",
  "router": "router-billing",
  "prompt": "Pick one tool that matches what the caller just asked. If none fits, pick none.",
  "utterance": "What is the member price?",
  "caller": {
    "number": "+421901234567",
    "name": "Peter",
    "rights": "right-3"
  },
  "tools": [
    {
      "name": "lookup_price",
      "description": "Returns a price for an item.",
      "parameters": {
        "type": "object",
        "properties": { "item": { "type": "string" } },
        "required": ["item"]
      }
    }
  ]
}
```

## Response

The parser does not require `format`. It reads `tool` and `arguments`.

| Field | Required | Meaning |
| --- | --- | --- |
| `tool` | yes, to call something | String name that is in `tools`. `null`, `""`, a non-string, or a name that was not offered means no tool is called. |
| `arguments` | no | Object. Omitted becomes `{}`. A non-object means no tool is called. |

```json
{ "tool": "lookup_price", "arguments": { "item": "member" } }
```

```json
{ "tool": null }
```

A timeout, a non-object body, or a transport error means no tool is called. DotSIP does not pick a different one.
