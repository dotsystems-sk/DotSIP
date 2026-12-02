# Ending a call

This chapter is everything about how an AI agent hangs up: the steps, who decides in each voice arrangement, what carries the ending, the longer prompts for writing the ending yourself, the wordings that failed, the description of the tool, what was verified on real calls, and how to check the result from outside. Follow it and the agent ends its first call correctly. Nothing here needs a trial call to find out.

The short answer: an agent whose prompt says nothing about the end of the call ends its calls by itself, with every voice provider. That was verified on real phone calls with DotSIP 0.2.0 on all five voice arrangements (section What carries the ending). You create nothing, tick nothing, and your tool endpoint has no branch for it.

One rule comes first: **speaking a goodbye never ends a call.** A call ends when the tool `end_call` is called and confirmed. An agent that only says goodbye leaves the line open until the caller hangs up. DotSIP never ends a call because of what was said, by the caller or by the agent, in any language: it holds no list of farewell words.

## How a call ends, step by step

1. **The caller is finished.** They say goodbye in any words, say that is all or that they need nothing else, or ask to end the call.
2. **The model calls the tool `end_call`.** Which model does it depends on the voice arrangement; see the next section. The log gets `tool.call name=end_call call_id=...`, and the call history gets a step with `kind` `end_call`.
3. **DotSIP confirms the tool call.** `end_call` is offered on every call, whatever tools the agent lists and whatever right the route gave. DotSIP answers it itself with `ok` true. Nothing is created for it and nothing is sent to your server (the one exception is your own endpoint, at the end of this chapter). The log gets `call.supervisor.armed state=farewell_armed:end_call call_id=...`.
4. **The agent's farewell is played** to the caller.
5. **DotSIP hangs up** and logs `call.end_by_supervisor trigger=... call_id=...`. When, is in the next section.

A caller who hangs up ends the call too. That needs no tool and no set-up.

## When DotSIP hangs up after `end_call`

All times count from the moment `end_call` was confirmed (step 3).

| Rule | Value |
| --- | --- |
| The line stays up at least this long, because the farewell usually comes right after the confirmation | 3 seconds |
| A farewell that has begun plays to its end. DotSIP hangs up when nothing was played to the caller for this long | 1.2 seconds of quiet |
| When no farewell sound has begun by then, DotSIP hangs up without one | `end_call_seconds` of the agent: default `4` |
| The hard limit: DotSIP hangs up even when sound is still playing | 30 seconds |

`end_call_seconds` is a field of the agent, in the admin **Farewell cap (s)**. A value below `1` is stored as `1`, a value above `30` as `30`; it is not refused. Because of the 3-second minimum, a value below 3 does not make the hang-up earlier than 3 seconds. Raise it only when the farewell begins late, not because it is long: a farewell that has begun is never cut before the hard limit.

The trigger in the log line says which rule ended the call:

| `call.end_by_supervisor trigger=` | Meaning |
| --- | --- |
| `agent_farewell` | The farewell was played and the line went quiet. The normal case |
| `no_agent_farewell` | No farewell sound began within `end_call_seconds` |
| `agent_farewell_timeout` | 30 seconds after the confirmation the line had still not gone quiet |

Measured on real calls with DotSIP 0.2.0 on 1 December 2026, in `dotsip.log` from `tool.call name=end_call` to `call.end_by_supervisor trigger=agent_farewell`: 3.0 and 3.1 seconds with Grok (English, Slovak), 3.1 seconds with Gemini, 3.1 seconds with ElevenLabs direct, 3.7 seconds with ElevenLabs delegate, 4.1 seconds with OpenAI and the short prompt, 5.8 seconds with OpenAI and Prompt A. The call history shows whole seconds only: `started_at`, `ended_at` and the `ts` of each step are cut to the second, so `ended_at` minus the `ts` of `end_call` can read 3 or 4 for a hang-up 3.1 seconds after it.

## Who calls `end_call`, in each voice arrangement

Read `voice_provider` and, for ElevenLabs, `voice_config.mode` with `GET /v1/agents/{id}`.

| `voice_provider`, `mode` | Who speaks | Who decides to call `end_call` | Order on the call | Longer prompt, if you write the ending yourself |
| --- | --- | --- | --- | --- |
| `openai` | The OpenAI voice model | The OpenAI text model, after the voice model hands the end over | The voice model hands the end over, the text model calls `end_call`, the voice model says the farewell | Prompt A |
| `elevenlabs`, `delegate` | ElevenLabs | The OpenAI text model inside DotSIP. The speaking side hands every sentence of the caller over to it | The text model calls `end_call` and writes the farewell that ElevenLabs speaks | Prompt A |
| `elevenlabs`, `direct` | The model at ElevenLabs | The same model | `end_call` first. The farewell after the tool is confirmed | Prompt B |
| `gemini` | The Google model | The same model | `end_call` first. The farewell after the tool is confirmed | Prompt B |
| `grok` | The xAI Grok model | The same model | `end_call` first. DotSIP holds it until what Grok said with it was heard. The farewell after the tool is confirmed | Prompt B |

Every arrangement takes the short prompt of [agent-prompt.md](agent-prompt.md), which says nothing about the end. The arrangement matters when you write the ending yourself. Then the question that decides the wording is: which model calls the tools? Where a text model inside DotSIP calls them (OpenAI, ElevenLabs delegate), the prompt talks about handing work over. Where the speaking model calls them itself (ElevenLabs direct, Gemini, Grok), the prompt names the tool and puts it before the farewell. The two longer prompts are not interchangeable.

## What carries the ending

Three texts make the model call `end_call` at the right moment: the built-in prompts, the description of the tool `end_call`, and, if you wrote them, the ending lines of the agent prompt.

The built-in prompts (admin page **Built-in prompts**, `GET /v1/builtin-prompts`) are sent on every agent call before the agent prompt, and in this version they carry the ending rule for every arrangement. The text for the model that calls the tools (field `backend`; the text model of OpenAI and of ElevenLabs delegate, and the one model of ElevenLabs direct, Gemini and Grok) says:

```text
# ENDING THE CALL
Saying goodbye does not end the call. Only the tool end_call hangs up; without it the line stays open.
The caller is finished when they say goodbye in any words or any language, say that this is all or that they need nothing else, or ask to end the call. Then call end_call at once, in that same turn. Say one short farewell only after end_call is confirmed. Do the same when you must end the call yourself.
An answer is never the end. Do not say goodbye and do not call end_call in the same turn in which you answer a question or report what a tool returned. A thank-you after an answer is not the end either: wait for what the caller says next.
end_call is the last tool of a call. If the caller asked for something else in the same sentence, do that first.
If the caller says the call is still open, call end_call at once.
```

The text for the OpenAI voice model (field `voice`) says the same in the form of handing over:

```text
# ENDING THE CALL
Saying goodbye does not end the call. Only the text model can hang up; without it the line stays open.
The caller is finished when they say goodbye in any words or any language, say that this is all or that they need nothing else, or ask to end the call. Then hand over the request "end the call" at once, in that same turn, and say only the one short farewell that comes back. Do the same when you must end the call yourself.
An answer is never the end. Do not say goodbye and do not hand over "end the call" in the same turn in which you answer a question. A thank-you after an answer is not the end either: wait for what the caller says next.
If the caller asked for something else in the same sentence, hand that over first.
If the caller says the call is still open, hand over "end the call" again at once.
```

ElevenLabs in delegate mode gets its own fixed text in the ElevenLabs agent, which says: "Saying goodbye does not end the call: only the backend can hang up. When the caller says goodbye in any words or any language, says that this is all, or asks to end the call, do not say goodbye yourself: call delegate_to_backend with the caller's words at once and say only the short farewell it returns."

Verified on real phone calls with DotSIP 0.2.0 on 1 December 2026, with the factory built-in prompts, the factory description of `end_call`, `end_call` not listed in the agent's `tools`, and an agent prompt with no sentence about the end ("You are the receptionist of our office. You tell callers when we are open. You never invent opening hours."):

| Arrangement | The end of the call | From `end_call` to the hang-up |
| --- | --- | --- |
| OpenAI | Caller: "No, I am satisfied, thank you". `end_call`, then the agent's farewell | 4.1 seconds |
| ElevenLabs, delegate | "Okay. Thank you." after an answer did not end the call. Caller: "No, that's all. Thank you. Bye." `end_call`, then "Goodbye." | 3.7 seconds |
| ElevenLabs, direct | "Okay. Thank you." after an answer did not end the call; the agent asked "Is there anything else you need?". Caller: "No, no, no. Thank you. Bye." `end_call`, then "Goodbye!" | 3.1 seconds |
| Google Gemini | Caller: "Okay, thank you. Bye." `end_call`, then "Goodbye." | 3.1 seconds |
| xAI Grok, English | Caller: "No, no, no. Thank you. Bye." `end_call`, then "Goodbye!" | 3.0 seconds |
| xAI Grok, Slovak | Caller: "Nie, nie, vďaka, to je všetko." `end_call`, then "Dovidenia." | 3.1 seconds |

Each call had two questions answered through the tool, `end_call` as the last step and `result` `hangup`. Not tested: a lone "Okay, thank you" after an answer on an OpenAI agent with this prompt.

So the short prompt is enough. An installation whose built-in prompts were rewritten without the ending rule needs the ending in the agent prompt: restore the factory text with **Restore the factory prompt**, or use the longer prompt of the arrangement below.

## Longer prompts: writing the ending yourself (optional)

Use these when you want to state the end of the call in your own words, or when the call history shows an agent ending too early or too late. The published DotSIP videos use them. Both forms work: the short prompt, and the longer prompt of the arrangement. The whole agent prompt, with what each part does, is in [agent-prompt.md](agent-prompt.md).

### Prompt A: OpenAI, and ElevenLabs in delegate mode

```text
You are the receptionist of our office. You tell callers when we are open. You do not invent opening hours.

Delegate when the caller asks when we are open.
Delegate to end the call only when the caller is finished: says goodbye in any words, says that is all, or asks to end the call. A thank-you after an answer is not the end.
Do not delegate the greeting or small talk.

After a tool returns, say only what it returned and then wait for the caller. Never say goodbye or end the call in the same turn as an answer.
```

The lines that carry the ending, and what each one prevents when you write the ending yourself:

| Line | Without it |
| --- | --- |
| "Delegate to end the call only when the caller is finished: says goodbye in any words, says that is all, or asks to end the call." | The voice model says goodbye and hands nothing over. Nobody calls `end_call`. The caller has to hang up. |
| "A thank-you after an answer is not the end." | "Thank you" after an answer ends the call while the caller still has a question. |
| "then wait for the caller. Never say goodbye or end the call in the same turn as an answer." | The agent answers, says goodbye and hangs up in one turn. |

Verified with this prompt, word for word: an OpenAI agent on DotSIP 0.2.0 (1 December 2026): two questions, two tool calls, `end_call` after "No, thank you, bye", the hang-up 5.8 seconds after `end_call`; and an OpenAI agent on the previous version (27 November 2026): the steps `check_opening_hours`, `check_opening_hours`, `end_call`, the result `hangup`, the hang-up 4 seconds after `end_call`. ElevenLabs in delegate mode has not been called with this prompt.

As JSON, for `prompt` on `POST /v1/agents` or `PATCH /v1/agents/{id}`:

```json
{"prompt": "You are the receptionist of our office. You tell callers when we are open. You do not invent opening hours.\n\nDelegate when the caller asks when we are open.\nDelegate to end the call only when the caller is finished: says goodbye in any words, says that is all, or asks to end the call. A thank-you after an answer is not the end.\nDo not delegate the greeting or small talk.\n\nAfter a tool returns, say only what it returned and then wait for the caller. Never say goodbye or end the call in the same turn as an answer."}
```

### Prompt B: ElevenLabs in direct mode, Google Gemini, xAI Grok

```text
You are the receptionist of our office. You tell callers when we are open. Use the check_opening_hours tool for that and never invent opening hours.

After you answer, wait for the caller. Never end the call in the same turn as an answer.

When the caller is finished (says goodbye in any words, says that is all or that they need nothing else, or asks to end the call), call the end_call tool at once. Say your one short farewell only after the tool is confirmed. Never just say goodbye: that leaves the line open.
```

The lines that carry the ending, and what each one prevents when you write the ending yourself:

| Line | Without it |
| --- | --- |
| "call the end_call tool at once" | The model does not know that a tool ends the call. |
| "Say your one short farewell only after the tool is confirmed." | The model says the farewell first, considers the call finished, and calls nothing. |
| "Never just say goodbye: that leaves the line open." | The same: a goodbye and an open line. |
| "After you answer, wait for the caller. Never end the call in the same turn as an answer." | The agent hangs up after its first answer. |

Verified with this prompt, word for word, and the same description of `end_call`, on the previous version (27 November 2026). On DotSIP 0.2.0 ElevenLabs direct, Gemini and Grok were called with the short prompt, not with this one; Grok has run this prompt only against the live xAI API.

| Agent | The end of the call | History |
| --- | --- | --- |
| ElevenLabs, direct mode, conversation model `gpt-4o-mini` | Caller: "No, that's all. Thank you. Bye." The model called `end_call`, the tool was confirmed, the agent said "You're welcome! Have a great day!" The call ended 4.3 seconds after `end_call` | Steps `check_opening_hours`, `end_call`; result `hangup` |
| Google Gemini, voice `Kore`, the default model | Caller: "Thank you for your help. Bye." The model called `end_call`, the tool was confirmed, the agent said "Goodbye." The call ended 3.5 seconds after `end_call`. It was the first call of the agent | Steps `check_opening_hours`, `end_call`; result `hangup` |

As JSON:

```json
{"prompt": "You are the receptionist of our office. You tell callers when we are open. Use the check_opening_hours tool for that and never invent opening hours.\n\nAfter you answer, wait for the caller. Never end the call in the same turn as an answer.\n\nWhen the caller is finished (says goodbye in any words, says that is all or that they need nothing else, or asks to end the call), call the end_call tool at once. Say your one short farewell only after the tool is confirmed. Never just say goodbye: that leaves the line open."}
```

For your own business, change the first paragraph: who the agent is, which tools it uses for what, what it must not invent. Keep the other paragraphs as they are.

## xAI Grok: what DotSIP adds to the ending

> Verified on real phone calls with DotSIP 0.2.0 in English and in Slovak, with the short prompt: Grok called `end_call` at the caller's goodbye, and DotSIP hung up 3.0 and 3.1 seconds after it.

A Grok agent takes the short prompt; Prompt B is the optional longer form. One Grok model hears, speaks and calls the tools, as with Gemini. DotSIP's Grok connection adds four things by itself, whatever the agent prompt says. You set nothing for them, and none of them is shown on the **Built-in prompts** page.

1. **A note after all instructions.** DotSIP adds: "When the caller only thanks you or says okay after your answer, answer briefly and wait for them; that is not the end of the call. When the caller says goodbye, your turn is only the end_call call, with no words before it. After end_call is confirmed, say one short farewell in the language of the call." In tests against the live xAI API, without its first sentence Grok called `end_call` after a bare "Okay, thank you." 2 times in 9; with it never, in 16 tries. Without the other two sentences Grok announced the hang-up before `end_call` and said the farewell after it, 6 times in 6 ("Wrapping up now.", then "Goodbye!"; in Slovak "Idem zavrieť hovor.", then "Dovidenia."); on real calls the same showed as "I'll hang up for you." followed by "Goodbye!". With them Grok called `end_call` without a word 20 times in 20, 12 in English and 8 in Slovak, and said one farewell after the confirmation. A short line before another tool ("Let me check Wednesday for you.") stays and is played.
2. **A sentence nobody heard yet is dropped.** If Grok still says something in the same turn as `end_call`, and none of its sound has been played to the caller when `end_call` arrives, DotSIP drops that sentence: it is not played and not written to the call history, xAI is told that none of it was heard, and `end_call` is passed on at once. The log gets `grok.end_call_speech_dropped call_id=... dropped_ms=...`. xAI usually sends `end_call` 0.1 to 0.2 seconds after the first sound of the sentence, and by then that sound has normally been played, so this catches the sentence only when `end_call` comes before its sound went out; then point 3 applies. DotSIP adds no delay to the start of an answer for this. An `end_call` with no words is passed on at once.
3. **A sentence partly heard is finished.** When part of that sentence was already played, it is played to its end: a cut word sounds worse than a sentence. DotSIP passes `end_call` on only after the sentence was played, and 0.8 seconds more. Both the sentence and the farewell after the confirmation are then in the history.
4. **A caller who speaks meanwhile is not finished.** If the caller starts to speak during those 0.8 seconds or over that sentence, DotSIP refuses the `end_call`. Grok receives `{"ok": false, "error": "The call was not ended: the caller started speaking. Listen and answer them. Call end_call again when they are finished."}`, the log gets `grok.end_call_refused call_id=... reason=caller_spoke`, and the call goes on. A refused `end_call` is not a step in the call history and has no `tool.call` line.

After `end_call` is confirmed, DotSIP asks Grok for the farewell with the instruction "The call is being disconnected. Do not talk about it. If you have not said goodbye yet, say one short farewell in the language of the call; otherwise say nothing." Anything Grok says after that farewell is neither played nor written to the history. Then the rules of When DotSIP hangs up apply.

Seen in a test against the live xAI API with Prompt B and the description of `end_call` below: the caller asked about Wednesday, the agent said "Let me check that for you.", used the tool and answered "On Wednesday, we're open from 8:00 AM to 6:00 PM. Is there anything else I can help you with?". At "Great, thank you. That's all. Bye." it called `end_call` and, after the confirmation, said "Goodbye! Have a great day!".

## Wordings that failed

Each of these was written, called, and seen to fail. Do not repeat them.

| Wording in the agent prompt | Arrangement | What happened |
| --- | --- | --- |
| The farewell before the tool: "say one short farewell and end the call", "say one short farewell and call the end_call tool in the same turn". The same trap: "when the caller is finished, say one short goodbye", "say goodbye and then end the call" | A model that calls the tools itself (ElevenLabs direct) | The agent said "Have a great day!" and "Goodbye!", called nothing, and the line stayed open. Three calls, the same result. The caller had to hang up. |
| "After a tool returns, say only what it returned. One short farewell, then the call ends." | OpenAI | The agent hung up right after its first answer: "On Wednesday we are open from 8:00 to 18:00. Goodbye." `end_call` ran 1.4 seconds after the tool result. |
| No sentence that says when the end is handed over | OpenAI, the version before 0.2.0 | The agent said goodbye, nobody called `end_call`, and the caller had to hang up. On that version the built-in texts did not carry the ending rule. Since 0.2.0 they do, and an agent prompt with no sentence about the end ended the call on every arrangement (section What carries the ending). |
| "When the caller is finished, call the end_call tool, then say one short goodbye", together with the description "End the phone call." | Grok, test against the live xAI API | Grok called `end_call` right after its first answer, twice in one test. |
| A narrow trigger: "when the caller says goodbye" | Any | Callers end in many ways and in many languages: "that is all", "nothing else, thanks", "you can hang up". Describe the situation: the caller is finished, needs nothing else, or asks to end. Never one word, never one language. |
| A tool description that only names the action: "End the call." | Any | The model did not call `end_call`. The description must say when to call the tool and what happens when it is not called. See the next section. |

Do not write a list of farewell words anywhere. The prompt and the tool description carry the ending.

## The description of the tool `end_call`

The model that calls the tools reads the description of each tool. The description is what makes it call the tool at the right moment. On the same line, with the same prompt, `end_call` with the description "End the call." was not called, and with this description it was:

```text
Ends the phone call. Call it as soon as the caller is finished: they say goodbye in any words, say that is all or that they need nothing else, or ask to end the call. Call it instead of only saying goodbye: without this tool the line stays open. You say one short farewell after it is confirmed.
```

This is the text the tool `end_call` has on a new installation, word for word. On an installation updated from an older version, a row that still had the old factory text "End the call." gets this text when the new program starts; a description you changed stays as you wrote it. Its parameter is `reason`, a string: "Why the call ends, in a word or two, for example goodbye."

Read it with `GET /v1/tools/end_call`. When `description` is not the text above, set it:

```http
PATCH /v1/tools/end_call HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"description": "Ends the phone call. Call it as soon as the caller is finished: they say goodbye in any words, say that is all or that they need nothing else, or ask to end the call. Call it instead of only saying goodbye: without this tool the line stays open. You say one short farewell after it is confirmed."}
```

The request needs the scope `tools:write`. Omitted fields of the tool stay as stored. The model of every call and the ElevenLabs agent are given the description stored on this row; only an empty description falls back to the text above.

The same rule holds for every tool you create. A description has three parts:

| Part | In the description above |
| --- | --- |
| When to call it | "Call it as soon as the caller is finished: they say goodbye in any words, say that is all or that they need nothing else, or ask to end the call." |
| What it does, and what happens without it | "Ends the phone call." "without this tool the line stays open." |
| What the model says afterwards | "You say one short farewell after it is confirmed." |

## ElevenLabs: when the agent at ElevenLabs must be updated

An ElevenLabs agent has a copy of its tools in the ElevenLabs account. DotSIP keeps the copy equal to the tools in DotSIP.

| You changed | What to do |
| --- | --- |
| The description or the parameters of a tool, `end_call` included | `POST /v1/agents/{id}/voice-setup`. The answer lists what was changed, for example `"updated": ["end_call"]`. |
| The `tools`, `voice_config` or `voice_api_key` of the agent | Nothing. The `PATCH` runs the set-up and returns `voice_setup`. |
| The `prompt` of the agent | Nothing. The changed prompt is used on the next call. |

```http
POST /v1/agents/agent-eleven/voice-setup HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

`200` with `voice_setup.ok` true when ElevenLabs is ready, `502` with `voice_setup.error` when it is not. In direct mode `voice_setup.tools` must list `end_call`. Every field is in [voice-providers.md](voice-providers.md).

OpenAI, Gemini and Grok keep nothing at the provider: DotSIP sends the prompt and the tools with every call, so a changed description is used on the next call.

## Check the ending from outside

Do not judge the ending by ear. After one test call read the call history. Both requests need the scope `recordings:read`.

```http
GET /v1/history?limit=1 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

The answer is `{"ok": true, "items": [...]}`. Each item has `call_id`, `started_at`, `ended_at` and `result`. The list does not carry the steps. Take `call_id` and ask for the call:

```http
GET /v1/history/0bc0acc2c46a0f91 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```json
{"ok": true, "item": {"call_id": "0bc0acc2c46a0f91", "started_at": "2026-11-16T11:45:40+00:00", "ended_at": "2026-11-16T11:46:17+00:00", "direction": "inbound", "caller": "+421905123456", "target": null, "extension": null, "sip_account": "main", "result": "hangup", "has_transcript": true,
  "steps": [
    {"ts": "2026-11-16T11:46:01+00:00", "kind": "check_opening_hours", "payload": ""},
    {"ts": "2026-11-16T11:46:13+00:00", "kind": "end_call", "payload": ""}],
  "transcript": "Caller: When are you open on Wednesday?\nAgent: On Wednesday we are open from 8:00 to 18:00.\nCaller: Thank you, that is all. Goodbye.\nAgent: Goodbye, have a nice day."}}
```

`steps` is the list of tools the call used, in order, each tool call once: `ts` is the time in UTC, cut to the whole second, `kind` is the tool id. `transcript` is plain text, one line for each turn, each line starting with `Caller:` or `Agent:`. It is empty when transcripts are switched off (`history_transcripts` in `/v1/settings`).

`result` says who ended the call. `hangup`: DotSIP ended it (the admin's **Call history** shows "DotSIP hung up"). `ended`: the other side hung up. `hangup` also covers other endings by DotSIP, so read it together with the last step: an agent ended the call when `result` is `hangup` and the last step is `end_call`.

| What you see | What is wrong | What to change |
| --- | --- | --- |
| `result` is `hangup` and the last step has `kind` `end_call` | Nothing. The agent ended the call. `ended_at` is 3 to 6 seconds after the `ts` of `end_call` (both are whole seconds) | Nothing |
| `result` is `ended` and no step has `kind` `end_call`. The transcript ends with the agent's farewell | The caller had to hang up. The model never called the tool | A sentence of the agent prompt that puts the farewell before the tool or tells the model to say goodbye: remove it, or use Prompt A (delegate) or Prompt B (one model) whole. Built-in prompts rewritten without the ending rule: restore the factory text. The description of `end_call`. For ElevenLabs, run the voice set-up |
| `result` is `ended`, the last step is `end_call` | One of two things. The log tells which. With a `call.supervisor.armed` line the tool was confirmed and the caller simply hung up during the farewell, before DotSIP did: nothing is wrong. Without it `end_call` was not confirmed: your own endpoint for `end_call` is down, late or answered without `ok` true | Without the `armed` line: the section Your own endpoint for `end_call` |
| `result` is `hangup`, a tool step and then `end_call` a few seconds later. The transcript is one question long | The agent hung up too early. The prompt allows ending in the same turn as an answer | Remove the sentence that puts a goodbye next to an answer. Add "wait for the caller. Never end the call in the same turn as an answer." |
| `result` is `failed` and `started_at` equals `ended_at` | The agent never started: the key of the voice provider is missing | [agent-handbook.md](agent-handbook.md), Before the first call, item 1 |
| `result` is `ringing` and there is no `ended_at` | The call was cut when SIP was reloaded | Do not change a SIP account or the SIP settings while a test call is up. Call again |

The log `dotsip.log` shows the ending in three lines, in this order:

```text
tool.call name=end_call call_id=0bc0acc2c46a0f91
call.supervisor.armed state=farewell_armed:end_call call_id=0bc0acc2c46a0f91
call.end_by_supervisor trigger=agent_farewell call_id=0bc0acc2c46a0f91
```

A call the caller had to end has no `tool.call name=end_call` line. A `tool.call` line without `call.supervisor.armed` means the tool was called and not confirmed. On a Grok call, `grok.end_call_refused` means the caller spoke while the sentence Grok said with `end_call` was being played or right after it, and the call went on; `grok.end_call_speech_dropped` means a sentence Grok said with `end_call` was dropped before the caller heard any of it.

## Checklist for the first call

Run it before the first call of every new agent. It is the part of [agent-handbook.md](agent-handbook.md), Before the first call, that concerns the ending.

1. **The tool is there.** `GET /v1/tools/end_call` answers `200`. You do not create it and you do not have to list it in the agent's `tools`.
2. **Its description says when to call it.** `description` in that answer is the text of this chapter, or at least has its three parts. If it is only "End the call.", set the text of this chapter.
3. **The right does not matter for it.** `end_call` is offered whatever right the route gives. Your own tools still need the right: `rights` of each tool must contain the right the route sends.
4. **The prompt has none of the wordings that failed.** `GET /v1/agents/{id}`. The short prompt of [agent-prompt.md](agent-prompt.md) needs no line about the end. If the prompt has ending lines, they are those of the arrangement: Prompt A for `openai` and for `elevenlabs` with `mode` `delegate`, Prompt B for `elevenlabs` with `mode` `direct`, for `gemini` and for `grok`. No sentence puts a goodbye next to an answer.
5. **The built-in prompts carry the ending.** `GET /v1/builtin-prompts`: the texts have the section `# ENDING THE CALL` quoted above. If they were rewritten without it, restore the factory text or give the agent the longer prompt of its arrangement.
6. **ElevenLabs: the set-up was run.** `POST /v1/agents/{id}/voice-setup` answers `200` with `voice_setup.ok` true. In direct mode `voice_setup.tools` lists `end_call`.
7. **The farewell cap is the default.** `end_call_seconds` is `4`. Raise it with `PATCH /v1/agents/{id}` only when the log of a test call shows `call.end_by_supervisor trigger=no_agent_farewell` and the farewell was not heard.
8. **Only when `end_call` points at an endpoint of your own and is in the agent's `tools`:** the endpoint answers the tool name `end_call` with `{"ok": true, "result": {"reason": "goodbye"}}` in under 5 seconds. See the next section.

## Your own endpoint for `end_call`

You need none. Point `end_call` at your server only when your application must be told, at that moment, that the agent ends the call. This option was last used on real phone calls with the previous version (27 November 2026); it was not called on DotSIP 0.2.0, where every verified call had DotSIP confirm `end_call` itself.

DotSIP asks your endpoint only when **both** hold:

- the tool `end_call` has an endpoint of yours (on a new installation it is `builtin://end_call`, which DotSIP answers itself), and
- `end_call` is in the `tools` of the agent.

When only one of them holds, DotSIP confirms `end_call` itself, as on every other call. The right of the call plays no part.

```http
PATCH /v1/tools/end_call HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"endpoint": "https://app.example.com/dotsip/tool"}
```

Then list `end_call` in the `tools` of the agent. DotSIP POSTs the `dotsip.tool-call` with `"tool": "end_call"` and `"arguments": {"reason": "..."}` to that endpoint and hangs up only when the endpoint answers:

```json
{"ok": true, "result": {"reason": "goodbye"}}
```

`ok` true is what counts. `reason` is optional; it is one of `goodbye`, `caller_requested`, `out_of_scope`, `no_target`, `busy_no_alternative`, `tool_limit`. Any other text still hangs up, with the reason `goodbye`. One endpoint can serve several tools: read the field `tool` of the request and branch. In PHP:

```php
$call = json_decode(file_get_contents('php://input'), true) ?: [];
$tool = (string)($call['tool'] ?? '');
if ($tool === 'end_call') {
    echo json_encode(['ok' => true, 'result' => ['reason' => 'goodbye']]);
    exit;
}
```

An endpoint that is down, late, or that answers without `ok` true does not confirm the tool, and the line stays open. An endpoint that does not know the name `end_call` and answers `{"ok": false, "error": "unknown tool"}` is the usual case. To go back to DotSIP's own confirmation, remove `end_call` from the agent's `tools`.

## Where the rest is

| You want | Read |
| --- | --- |
| The whole agent prompt, not only its ending | [agent-prompt.md](agent-prompt.md) |
| The providers, the two ElevenLabs modes, `voice_config` | [voice-providers.md](voice-providers.md) |
| Tools, rights, and what a tool answer can do | [tools-for-agents.md](tools-for-agents.md) |
| The built-in prompts and how to change them | [call-flow.md](call-flow.md), [system-api.md](system-api.md) |
| The complete first setup with every request | [first-line.md](first-line.md) |
| The failures as cases, with their log lines | [case-studies.md](case-studies.md) |
