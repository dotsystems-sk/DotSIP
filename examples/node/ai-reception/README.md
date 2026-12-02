# AI reception in Node.js: a real phone number answered by a live AI voice agent

The smallest working example of the thing people ask for most: a real phone number answered by a
live AI voice agent that calls your own code through a tool, and hangs up when the caller is finished.
A GSM gateway works the same way: to DotSIP it is one more SIP account.

Two small Node.js files, no dependencies. DotSIP does the telephony and runs the agent; your code
decides what happens to the call and answers the agent's tool calls.

How it was checked: the [PHP example](../../php/ai-reception/) was verified on real phone calls, with
DotSIP 0.2.0 and each of the agents below. This Node.js port returns the same answers as the PHP example
for the requests in the documentation, which a contract test checks. The port itself has not been
verified by a phone call.

```
caller ──▶ your SIP number / GSM gateway ──▶ DotSIP ──▶ route endpoint   "answer, give it to agent-desk"
                                                  │
                                        the voice agent talks
                                                  │
                             the agent needs a fact ──▶ tool endpoint    "open from 8:00 to 18:00"
```

## Files

- `route.mjs`: DotSIP asks it what to do with each call. It answers "answer the call and hand it to
  the agent `agent-desk`" with the right `right-1`. The constant `AGENT` picks the agent, and with it
  the voice provider.
- `tool.mjs`: the tool `check_opening_hours`. It answers one question; the agent says the answer.

Hanging up needs nothing in either file. Every agent has the tool `end_call`, DotSIP confirms it
itself, plays the agent's farewell and drops the line.

## Run the endpoints

Requires Node.js 18 or newer. Each file is its own small HTTP server built on `node:http`. Start them in
two terminals:

```bash
node route.mjs    # route endpoint: http://127.0.0.1:8099/
node tool.mjs     # tool endpoint:  http://127.0.0.1:8098/
```

They answer on any path, so the route URL you enter in DotSIP is `http://127.0.0.1:8099/` and the tool
Endpoint is `http://127.0.0.1:8098/`. The environment variables `HOST` and `PORT` change the address.

In bash:

```bash
HOST=0.0.0.0 PORT=9001 node route.mjs
```

In PowerShell:

```powershell
$env:HOST = "0.0.0.0"; $env:PORT = "9001"; node route.mjs
```

## What you set up in DotSIP (once)

The same in the admin or through the integration API. The requests, in order, with every answer, are in
the DotSIP rules, [first-line.md](../../../AI-RULES/first-line.md).

1. **Route**: Routes, New: id `route-main`, URL `http://127.0.0.1:8099/` (scheme `http` for a test on
   the same computer, `https` in production), timeout 5000.
2. **Tool**: Tools, New: id `check_opening_hours`, Endpoint = `http://127.0.0.1:8098/`, Rights
   `right-1`, Description:

   ```text
   Tells the opening hours for one day of the week, Monday to Sunday. Use it whenever the caller asks when we are open or closed.
   ```

   and this Parameters JSON:

   ```json
   {
     "type": "object",
     "properties": {
       "day": {
         "type": "string",
         "description": "The day of the week the caller asks about, in English, lower case: monday, tuesday, wednesday, thursday, friday, saturday or sunday."
       }
     },
     "required": ["day"]
   }
   ```

   Do not create a tool for hanging up: `end_call` exists and every agent has it.
3. **The voice provider's key and the agent**: one agent per provider. Every agent gets the tool
   `check_opening_hours` ticked and this prompt:

   ```text
   You are the receptionist of our office. You tell callers when we are open. You never invent opening hours.
   ```

   The prompt says nothing about ending the call; the built-in prompts of DotSIP carry that.

   | Agent id | Voice provider | Where the key goes | Voice settings |
   | --- | --- | --- | --- |
   | `agent-desk` | OpenAI | Models: the live model (`gpt-live-1`) and the text model of the tool router, each with the OpenAI key | Live model `gpt-live-1`, first sentence |
   | `agent-eleven` | ElevenLabs remote agent, Who runs the tools: Direct | On the agent | Voice, language English, first sentence. DotSIP creates the agent in your ElevenLabs account when you save |
   | `agent-gemini` | Google Gemini Live | On the agent | Voice `Kore`, language English, first sentence |
   | `agent-grok` | xAI Grok Voice | On the agent | Voice `eve`, language English, first sentence |

4. **SIP account**: SIP accounts, Add account: your provider's number or your GSM gateway, Inbound
   route `route-main`. Tick it under SIP settings, Incoming calls. Then run **Test**: it must say
   that the registration succeeded.

## Try it

Call your number and ask "When are you open on Wednesday?", then "And on Saturday?", then say
"Thank you, bye." The agent answers both through the tool and hangs up after its farewell.

Then read **Call history** in the admin, or `GET /v1/history?limit=1` and `GET /v1/history/{call_id}`:
`result` is `hangup`, the steps are `check_opening_hours`, `check_opening_hours`, `end_call`, and the
transcript is there.

To hear another voice on the same number, change one line in `route.mjs`:

```js
const AGENT = 'agent-grok';
```

The phone number, the tool, the tool endpoint and the route stay as they are.

## The contract in one minute

- DotSIP POSTs the route endpoint a JSON body. The field `event` is `incoming` for a new call and
  `ended` when it is over. You answer `{"format_version": 2, "commands": [...]}` with `answer` and
  `agent`; the answer to `ended` is discarded.
- DotSIP POSTs the tool endpoint a `dotsip.tool-call` with `tool` and `arguments`. You answer
  `{"ok": true, "result": {...}, "message": "..."}`; the agent says it. Answer `ok: false` with a
  message when you cannot.
- Answer within the route's timeout, with status 200 and `Content-Type: application/json`.
- Never trust the arguments: the model fills them from what a stranger said on the phone.

The agent, its prompt and its voice live in DotSIP, so you change how it talks without touching this
code. Full reference: the DotSIP documentation, pages
[Writing a route endpoint](https://dotsip.eu/en/docs/route-endpoint) and
[Writing a tool endpoint](https://dotsip.eu/en/docs/tool-endpoint), and in this repository
[first-line.md](../../../AI-RULES/first-line.md).
