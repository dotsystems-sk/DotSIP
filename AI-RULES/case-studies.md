# Common pitfalls

Problems that happened when a route endpoint, an agent or an installation was set up. Each entry gives the symptom, the log lines or the call history that identify it, the cause and the fix, and ends with the rule. Read this page before you write a route endpoint or an agent prompt.

| Symptom | Entry |
| --- | --- |
| An extension dials out, the softphone rings, the number does not | 1 |
| Every call from an extension ends within two seconds | 2 |
| The administration works, telephony does not start | 3 |
| Transcription is switched on and no text arrives | 4 |
| The call rings and drops, the agent never speaks | 5 |
| The agent says goodbye and stays on the line | 6 |
| The agent ends the call right after its first answer | 7 |
| An agent is refused with `400` because of `voice_config` | 8 |
| The setup is reported as working and no call arrives | 9 |
| A Grok agent ends the call right after its first answer | 10 |
| The agent answers a question its tool covers with the out-of-scope sentence | 11 |
| The first call to a phone works, every later one is refused with `already_calling` | 12 |

## 1. An extension dials out: the softphone rings, the number does not

**Symptom.** An extension dials an outside number. The softphone shows the call ringing. The called number never rings, and the call ends after a while.

**Log.** The route request has `sip_phone` set, so the caller is one of DotSIP's own extensions:

```json
{ "event": "incoming", "sip_phone": { "user": "101" }, "dialed": "+421901234567", "caller": { "number": "101" } }
```

The endpoint answered `dial` with `number`:

```json
{ "format_version": 2, "commands": [ { "do": "dial", "number": "+421901234567" } ] }
```

and `dotsip.log` has `refer.sent ... accepted=true sip_status=202`.

**Cause.** `dial` with `number` does not place a call. It sends a SIP REFER to the other side of the call and asks that side to call the number. On a call from a trunk, a provider that accepts REFER places the call. On a call from an extension, the other side is the softphone. The softphone tries to call the number itself, at a provider where it has no account, and the call goes nowhere.

**Fix.** When `sip_phone` is set and the destination is outside, answer `forward`. DotSIP dials the number through the named SIP account and bridges the audio to the extension:

```json
{ "format_version": 2, "commands": [ { "do": "forward", "account": "trunk-main", "number": "+421901234567", "timeout_ms": 60000 } ] }
```

| Caller | Destination | Answer |
| --- | --- | --- |
| An extension (`sip_phone` set) | Another extension | `dial` with `phones` |
| An extension (`sip_phone` set) | An outside number | `forward` with `account` and `number` |
| A caller from a trunk (`sip_phone` null) | An extension | `dial` with `phones`, or `transfer` |
| A caller from a trunk (`sip_phone` null) | An outside number | `forward`. `dial` with `number` only when the provider is known to accept REFER |

**Quick check.** `refer.sent` in `dotsip.log` on a call from an extension to an outside number means the wrong command was returned.

## 2. Every call from an extension ends within two seconds

**Symptom.** Any number dialed from an extension ends at once. `dotsip.log` has `dotsip.route call_id=... action=hangup`.

**Cause.** The route URL cannot be reached. DotSIP has no dial plan of its own: every call, also between two extensions, is decided by the route endpoint. When the endpoint does not answer, the call ends.

**Fix.** Start the route endpoint before calls are placed, and check that it answers:

```bash
curl -s -X POST http://127.0.0.1:9099/route -d '{"event":"incoming","sip_phone":{"user":"101"},"dialed":"102"}'
```

When calls must reach someone while the endpoint is down, set `failover_action` `answer` with a `failover_agent` on the route. That opens the agent; it does not ring extensions.

## 3. The administration works, telephony does not start

**Symptom.** The administration answers. Nothing listens on the SIP port, phones cannot register, and `dotsip.log` has no `runtime.composed` line.

**Cause.** The SIP account has no password stored. A database moved from another installation, or an account saved without a password, has nothing to register with.

**Fix.** Set the password in the admin (**SIP accounts**, the account, **Password**) or with `PATCH /v1/sip-accounts/{account_id}` and a non-empty `password`. Then restart telephony.

## 4. Transcription is switched on for a room and no text arrives

**Symptom.** `POST /v1/rooms/agent-17/transcribe` answers `200` and the room shows `"transcribe": { "language": "sk" }`. Neither `transcript.started` nor `call.transcript` follows.

**Log.** The event log has `room.joined` for one call only:

```json
{ "type": "room.joined", "call_id": "a1f0", "room": "agent-17", "call": { "mode": "talk", "transcribe": null } }
```

**Cause.** A room is transcribed while two or more calls talk in it. An agent who waits alone is not sent to the provider. Calls in the mode `listen` or `hold` do not count as talking.

**Fix.** None is needed: when the customer's call joins the room, `transcript.started` arrives for both calls. To transcribe one call whatever room it is in, send `POST /v1/calls/{call_id}/transcribe`.

When `transcript.started` did arrive and text does not:

| Event | Cause | Fix |
| --- | --- | --- |
| `transcript.ended`, `"reason": "failed", "error": "key_refused"` | The API key saved on the transcription model is not valid. | Save a valid key on the model in **Models**. |
| `transcript.ended`, `"reason": "failed", "error": "refused"` | The provider refused the settings; `message` carries its sentence. Usually a language code the model does not know. | Send a code the model takes, or leave the language empty. |
| `call.transcript` with `"text": null, "redacted": true` | The API key of the reader has no `recordings:read`. | Add the scope to the key. |

See [call-transcription.md](call-transcription.md).

## 5. The call rings and drops: the OpenAI key is not on the model

**Symptom.** A line was set up through the API: route, tool, agent, SIP account. Every request answered `201`. A caller dials the number, hears ringing, and the call drops. The agent never speaks.

**Log.** `dotsip.log` has, for that call:

```text
model.account agent=agent-desk missing_key
call.reject call_id=... reason=voice_unavailable error=...
```

`GET /v1/history?limit=1` shows the call with `"result": "failed"` and `started_at` equal to `ended_at`. `GET /v1/models` shows `"has_api_key": false` on the model the agent uses.

**Cause.** The OpenAI key was put in the wrong place, or nowhere. It is not a field of the agent: the agent field `token` is not the key, and `voice_api_key` is the key of ElevenLabs, Google or xAI only. Nothing refuses an agent whose model has no key, so the mistake shows only on the first call.

**Fix.** Store the key on the model, with the numeric `id` from `GET /v1/models` in the path:

```http
PATCH /v1/models/1 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"api_key": "sk-your-openai-key"}
```

Then check `"has_api_key": true` on the `live` model the agent uses (`live_model`) and on the text model of its tool router (`GET /v1/routers/{router_id}`, field `model_id`, a model with `role` `responses`). The next call uses the key. For an ElevenLabs, Gemini or Grok agent the key is `voice_api_key` on the agent, and the check is `"has_voice_api_key": true`; such a call that rings and drops also shows `"result": "failed"`, but not the line `model.account ... missing_key`. Rule: after you create an agent, read `has_api_key` or `has_voice_api_key` before the first call.

`model.account agent=... missing_key` means that the OpenAI live model of the agent has no key. From version 0.2.1 DotSIP writes it only for an agent with `voice_provider` `openai`. Version 0.2.0 also wrote it on every call of a Grok agent, which has no live model; on such a call the line means nothing, and a Grok call that is answered and talks has its key.

## 6. The agent says goodbye and stays on the line

**Symptom.** The caller says goodbye. The agent says goodbye too. The call stays open, in silence, until the caller hangs up.

**Log.** `GET /v1/history/{call_id}` shows `"result": "ended"`: the caller ended the call. No step in `steps` has `kind` `end_call`, and `dotsip.log` has no `tool.call name=end_call` line for the call. The transcript ends with the agent's farewell:

```text
Caller: Okay. Thank you. Bye.
Agent:  You're welcome! Have a great day!
```

**Cause.** The model said goodbye and never called the tool `end_call`. A spoken goodbye does not end a call. Three things produced this on real calls:

| What was written | Voice | What the model did |
| --- | --- | --- |
| A prompt with no word about the end of the call | OpenAI, the version before 0.2.0 | The voice model said goodbye by itself. Ending the call is work it must hand over, and nothing told it to. One call. On that version the built-in prompts did not carry the ending rule. Since 0.2.0 they do: the same kind of prompt, with no word about the end, ended real calls on every voice arrangement |
| "Say one short farewell and end the call." Then "say one short farewell and call the end_call tool in the same turn" | ElevenLabs, direct mode | The model spoke the farewell first, its turn was over, and no tool call followed. Three calls in a row |
| The tool `end_call` with the description "End the call." | ElevenLabs, direct mode | The description said what the tool does and not when to call it. The model had no reason to call it |

**Fix.** Remove the sentence that tells the model to say goodbye. Then either of these works:

- The short prompt of [agent-prompt.md](agent-prompt.md), with no sentence about the end. The factory built-in prompts carry the ending; with DotSIP 0.2.0 such a prompt ended real calls with OpenAI, ElevenLabs delegate and direct, Gemini and Grok. If the built-in prompts of the installation were rewritten, restore the factory text (`GET /v1/builtin-prompts` must show the section `# ENDING THE CALL`).
- The longer prompt of the arrangement, when you want the ending in your own words. OpenAI, and ElevenLabs in delegate mode, Prompt A: "Delegate to end the call only when the caller is finished: says goodbye in any words, says that is all, or asks to end the call." ElevenLabs in direct mode, Gemini and Grok, Prompt B: "call the end_call tool at once. Say your one short farewell only after the tool is confirmed. Never just say goodbye: that leaves the line open."

The description of `end_call` says when to call it; the text is in [ending-a-call.md](ending-a-call.md). After a changed description, an ElevenLabs agent needs `POST /v1/agents/{id}/voice-setup`; the answer lists `"updated": ["end_call"]`.

With Prompt B the same ElevenLabs line ended its calls on the previous version: caller "No, that's all. Thank you. Bye.", then `end_call`, then the agent's "You're welcome! Have a great day!", then the hang-up 4.3 seconds after `end_call`. With the short prompt on 0.2.0 it ended at "No, no, no. Thank you. Bye.", 3.1 seconds after `end_call`. Each time the history showed `"result": "hangup"` and `end_call` as the last step.

When `end_call` was pointed at an endpoint of your own (an option not called on 0.2.0), there is one more cause: the endpoint is not running, answers late, or does not know the tool name `end_call` and answers `{"ok": false, "error": "unknown tool"}`. The tool is then called and not confirmed. Make the endpoint answer `{"ok": true, "result": {"reason": "goodbye"}}` for `end_call`.

Rule: after the first call of an agent, the history must show `"result": "hangup"` and a last step with `kind` `end_call`.

## 7. The agent ends the call right after its first answer

**Symptom.** The caller asks one question. The agent answers it, says goodbye in the same breath, and the call ends. The caller had more to ask.

**Log.** The transcript in `GET /v1/history/{call_id}` is one question long, with the answer and the goodbye in one turn of the agent:

```text
Caller: When are you open on Wednesdays?
Agent:  On Wednesday we are open from 8:00 to 18:00. Goodbye.
```

`steps` is `check_opening_hours` and then `end_call` a few seconds later; `end_call` ran 1.4 seconds after the tool result. `result` is `hangup`.

**Cause.** The agent prompt of an OpenAI agent ended with:

```text
After a tool returns, say only what it returned. One short farewell, then the call ends.
```

The author meant the end of the conversation. The model read it as one instruction: answer, say goodbye, end. Any sentence that puts a goodbye next to an answer does this.

**Fix.** Remove that sentence. The short prompt of [agent-prompt.md](agent-prompt.md) has nothing about the end, and the built-in prompts already say that an answer is not the end. If you want the end in your own words, say that the agent waits after an answer, and what the end is (Prompt A):

```text
Delegate to end the call only when the caller is finished: says goodbye in any words, says that is all, or asks to end the call. A thank-you after an answer is not the end.

After a tool returns, say only what it returned and then wait for the caller. Never say goodbye or end the call in the same turn as an answer.
```

With Prompt A the same line answered two questions, the caller said goodbye, and the history showed `check_opening_hours`, `check_opening_hours`, `end_call`, `result` `hangup`. With the short prompt on 0.2.0 it did the same. A changed prompt applies to the next call. Rule: an answer and the end of the call are two turns.

## 8. An OpenAI agent is refused: `voice_config` has a key it does not take

**Symptom.** `POST /v1/agents` or `PATCH /v1/agents/{id}` for an agent with `"voice_provider": "openai"` answers `400`. The agent is not created, or not changed.

**Log.** The request:

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"id": "agent-desk", "live_model": "1", "voice_provider": "openai",
 "voice_config": {"voice": "alloy", "first_message": "Good morning, how can I help you?"}}
```

The answer is `400`. `error` names the unknown key, `voice`, and the keys an OpenAI agent accepts. Nothing is stored:

```json
{"ok": false, "error": "voice_config has keys the openai voice does not accept: voice. Accepted keys: first_message, language."}
```

**Cause.** `voice` is a field of a Gemini or a Grok agent. Each provider has its own `voice_config` and accepts only its own keys. An OpenAI agent's `voice_config` takes `first_message` and `language`.

**Fix.** Send only the keys of the agent's provider:

```json
{"voice_config": {"first_message": "Good morning, how can I help you?"}}
```

The fields of every provider are in [voice-providers.md](voice-providers.md). Rule: a refused request stored nothing; read `error`, fix the body, send it again, and read `voice_config` in the answer.

## 9. The SIP account is reported as working and no call arrives

**Symptom.** The setup is reported as finished. Nobody can reach the number: the caller hears the provider's message that the number is not available, and DotSIP shows no call at all.

**Log.** No `dotsip.route` request reaches the route endpoint and `GET /v1/history?limit=1` shows no new call. The test tells why:

```http
POST /v1/sip-accounts/main/test HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{}
```

```json
{"ok": true, "item": {"account_id": "main", "registered": false, "result": "wrong_password", "summary": "The server refused the password.", "lines": ["..."]}}
```

**Cause.** The registration was assumed from a field that does not prove it. `201` on `POST /v1/sip-accounts` and `"sip_apply": "applied"` say that the settings were stored and handed to telephony. `registration` in the answer to the create is `registering`: the login has only started. `enabled` true says the account is switched on. None of them says that the provider accepted the login.

**Fix.** After every create or change of a SIP account, run `POST /v1/sip-accounts/{account_id}/test` with the body `{}` and read `registered`. The test always answers `200`; with `"registered": false`, `result` says why (`wrong_password`, `no_password`, `no_server`, `dns_failed`, `connect_failed`, `no_answer`, `unsupported_auth`, `refused`, `failed`). When the settings themselves are unknown, `POST /v1/sip-accounts/detect` finds the transport, the port and the realm the provider wants. Then check that the account is in `incoming_account_ids` of `GET /v1/sip-settings` and has its `inbound_route`. Rule: a registration is tested, not assumed.

## 10. Grok ends the call right after its first answer: the ending is worded too weakly

Seen in a test against the live xAI API, before the first phone call of a Grok agent. It is the same failure as case 7, reached by another wording.

**Symptom.** The caller asks one question. The Grok agent answers it and ends the call in the same turn. In the test it happened twice: after an English question and after a Slovak one.

**Log.** On a call, `GET /v1/history/{call_id}` would show `result` `hangup`, a tool step or none, and `end_call` right after the first answer; `dotsip.log` has `tool.call name=end_call` a few seconds after the `grok.session` line.

**Cause.** The instructions said only "When the caller is finished, call the `end_call` tool, then say one short goodbye", and `end_call` had the description "End the phone call." Nothing said that an answer is never the end, and the description did not say when the caller is finished. Grok, which calls the tools itself, read its own answer as the end.

**Fix.** Remove the weak sentence, and keep the factory description of `end_call` from [ending-a-call.md](ending-a-call.md). Then either the short prompt of [agent-prompt.md](agent-prompt.md), with no sentence about the end (on DotSIP 0.2.0 Grok agents with it ended real calls in English and in Slovak at the caller's goodbye), or Prompt B whole, with its line "After you answer, wait for the caller. Never end the call in the same turn as an answer." With Prompt B, in the same kind of test, Grok answered, waited, and called `end_call` only when the caller said "Great, thank you. That's all. Bye." Rule: a sentence about the end that you write yourself also says that an answer is not the end; with no such sentence the built-in prompts say it.

## 11. The agent answers with the out-of-scope sentence: the tool's parameter said "weekday"

Seen on a real phone call of the worked example in [first-line.md](first-line.md), with an ElevenLabs agent whose model was gpt-4o-mini.

**Symptom.** The caller asks whether the office is open on Saturday. The agent calls no tool and answers with the out-of-scope sentence, although `check_opening_hours` answers for every day of the week. Questions about Monday to Friday work.

**Log.** In `GET /v1/history/{call_id}` the question about Saturday has no `check_opening_hours` step after it, and the transcript has:

```text
Caller: (asks about Saturday)
Agent:  I am sorry, I cannot help with that on this line.
Agent:  I can only provide information about our opening hours for weekdays.
```

**Cause.** The tool was created with the description "Tells the opening hours. Use it when the caller asks when we are open." and the parameter `day` described as "The weekday the caller asks about, in English, lower case, e.g. monday." In everyday English "weekday" means Monday to Friday. The model read the tool as one for working days, decided that Saturday is outside it, and used the out-of-scope sentence of the built-in prompt. A Gemini agent and a Grok agent called the tool for Saturday with the same text, so the wording works with some models and fails with others.

**Fix.** Describe the tool and its parameter with the full range of values:

```json
{
  "description": "Tells the opening hours for one day of the week, Monday to Sunday. Use it whenever the caller asks when we are open or closed.",
  "parameters": {
    "type": "object",
    "properties": {
      "day": {"type": "string", "description": "The day of the week the caller asks about, in English, lower case: monday, tuesday, wednesday, thursday, friday, saturday or sunday."}
    },
    "required": ["day"]
  }
}
```

Send it with `PATCH /v1/tools/check_opening_hours`. An ElevenLabs agent keeps its tools at ElevenLabs, so then send `POST /v1/agents/{id}/voice-setup`; the answer lists `"updated": ["check_opening_hours"]`. OpenAI, Gemini and Grok use the changed tool on the next call. After the change the next call answered "On Saturday, we are closed." Rule: a parameter description lists the allowed values and avoids a word with a narrower everyday meaning ("weekday", "business day", "office hours"). When an agent answers with the out-of-scope sentence instead of using a tool, read the tool's description and parameters as the model reads them, word by word, and ask which questions they leave out.

## 12. The first call to a phone works, every later one is refused: the phone's call was never ended

Seen on real phone calls: a route endpoint rang a softphone for every caller, with live transcription of the room.

**Symptom.** The first call works: the caller is answered, the phone rings, the two talk. The caller hangs up. Every later call is refused at once, and the phone does not ring.

**Log.** The originate your route endpoint sends for the second caller is refused, and the answer names the call that is in the way:

```json
{ "ok": false, "error": "already_calling", "call_id": "e491564f98774aebbf3cecb3d0ca1e55" }
```

The status is `409`. `GET /v1/phones/7001` answers `"busy": true`. `GET /v1/calls` still lists the call DotSIP placed to the phone for the first caller, `"state": "up"`, alone in its room, minutes after the caller left.

**Cause.** For each caller the route endpoint placed a call to the phone into a new room (`POST /v1/calls/originate` with `extension` and `room`) and answered with `answer` and `room`. When the caller hung up, nothing ended the phone's call. DotSIP keeps an answered call in a room until somebody ends it: that is how an agent stays connected and waits for the next customer. `cancel_when_room_empty` did not help, because it ends a call only while it still rings. A softphone that is not hung up by hand stays in that call, and a phone that is in a call cannot be rung again.

**Fix.** Decide which of the two you are building.

- One call to the phone per caller: end the phone's call when the caller leaves. DotSIP asks the route endpoint again with `"event": "ended"` when the caller's call is over. On that ask (or on the event `call.ended`) read `GET /v1/calls`, find the call that is left alone in the caller's room and send `POST /v1/calls/{call_id}/hangup`. Do the same for the caller when the phone hangs up first. As a safety net, when an originate answers `409` `already_calling`, hang up the `call_id` it names, wait until `GET /v1/phones/{user}` says `"busy": false`, and send the originate once more.
- One standing call per agent: place the call to the phone once, at the start of the shift, and put each caller into that room. Then `already_calling` never comes, because nothing is originated per caller. This is the arrangement of [call-center-guide.md](call-center-guide.md).

After the first change three calls in a row rang the phone, twelve seconds apart. Rule: a call DotSIP placed into a room lives until your program or the phone ends it. A program that rings a phone for each caller also ends that call for each caller.

## 13. Phones cannot register on an installation with no SIP account: a made-up account is not the fix

**Symptom.** The softphone never registers: its REGISTER gets no answer, because nothing listens on the phones' port. The extension exists, it is enabled, and the registrar is switched on (`registrar_enabled` is `true`).

**Log.** `dotsip.log` of version 0.2.1 or older has, at the start and after every change of the settings:

```
runtime.compose_skipped reason=Režim local_sip vyžaduje aspoň jeden zapnutý SIP účet.
```

The reason is written in Slovak; it says that the telephony part needs at least one enabled SIP account.

**Cause.** Up to version 0.2.1 DotSIP started its telephony part only when one SIP account was enabled. On an installation with extensions alone nothing was started, so the registrar did not listen although it was switched on.

**Fix.** Use version 0.2.2 or newer. With the registrar on and no enabled SIP account DotSIP starts the phones' registrar alone: the phones register on the phones' port (`phones_port`), UDP `5060` when it is not set, and no SIP account is involved. Do not work around it with a made-up SIP account, one that registers to a softphone, to `127.0.0.1` or to an invented provider. Such an account registers nowhere real, shows as a failing account, and stays in the configuration of a production installation. If one was created for this reason, delete it after the update.

On 0.2.2 an installation with no SIP account and the registrar off writes `runtime.compose_skipped reason=Telefónna časť potrebuje zapnutý SIP účet alebo zapnutý registrar pre klapky.` (the telephony part needs an enabled SIP account or the registrar on). Then turn the registrar on.
Verified on 2 December 2026 with DotSIP 0.2.2 on an installation with no enabled SIP account: an extension registered on the phones' port (`401`, then `200 OK`), `GET /v1/phones/{user}` answered `"registered": true`, and `POST /v1/calls/originate` with `to` and `extension` set to that extension delivered the call to the phone. The same request with an outside number in `to` was refused with status `400` and `"error": "Nie je zapnutý odchádzajúci SIP kanál."` (no outgoing SIP account is on). A conversation between two phones on such an installation was not part of that test.
Rule: an internal exchange needs extensions and the registrar, nothing else. A SIP account is only for calls to and from the outside.

## Adding an entry

Use the same four parts: symptom, log, cause, fix, and end the fix with the rule. Name the log line or the field of the call history that identifies the problem, so it can be found by searching `dotsip.log` or by one request.
