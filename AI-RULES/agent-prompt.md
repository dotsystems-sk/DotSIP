# Agent prompt

The **Prompt** field on an agent is the agent's job description: who it is, what it does for callers, and what it must never invent. It is stored in `agents.prompt` and set with `prompt` on `POST /v1/agents` or `PATCH /v1/agents/{id}`. A changed prompt applies to the next call. Nothing is restarted.

Start with the short prompt of the next section. It describes the job and says nothing about tools or about the end of the call: DotSIP's built-in prompts carry how work is handed over, how a tool result is spoken, and how a call ends. That was verified on real phone calls with every voice arrangement.

Three failures come from this field. None of them is reported as an error, and each one comes from a sentence somebody added:

| The prompt | What the caller gets |
| --- | --- |
| Tells the agent to answer from itself ("just tell them the times") | The agent keeps talking and no tool is called. |
| Joins the answer and the goodbye in one sentence | The agent ends the call right after its first answer. |
| Tells a model that calls the tools itself to say goodbye first and end the call after it | The agent says goodbye, calls nothing, and stays on the line. |

## The prompt to start with

```text
You are the receptionist of our office. You tell callers when we are open. You never invent opening hours.
```

As JSON, for `prompt` on `POST /v1/agents` or `PATCH /v1/agents/{id}`:

```json
{"prompt": "You are the receptionist of our office. You tell callers when we are open. You never invent opening hours."}
```

Three sentences: who the agent is, what it does for the caller, and what it must never invent. It does not name the tool: the tool's description says when to use it ([tool-parameters.md](tool-parameters.md), [ending-a-call.md](ending-a-call.md) section The description of the tool `end_call`). It does not say how to hang up: the built-in prompts do. The same prompt, word for word, serves every voice arrangement.

Verified on real phone calls with DotSIP 0.2.0 on 1 December 2026. Every agent had this prompt word for word (the Slovak Grok agent had the same three sentences in Slovak), the tool `check_opening_hours` of [first-line.md](first-line.md), and `end_call` not listed in its `tools`:

| Arrangement | `voice_provider`, `mode` | What happened on the call |
| --- | --- | --- |
| OpenAI | `openai` | Two questions, two tool calls. At "No, I am satisfied, thank you" the model called `end_call`, the agent said its farewell, and DotSIP hung up 4.1 seconds after `end_call` |
| ElevenLabs, delegate | `elevenlabs`, `delegate` | "Okay. Thank you." after an answer did not end the call. At "No, that's all. Thank you. Bye." `end_call` ran, and DotSIP hung up 3.7 seconds later. The first tool call came 4.1 seconds after the caller's question; the caller asked again before the answer came |
| ElevenLabs, direct | `elevenlabs`, `direct` | "Okay. Thank you." after an answer did not end the call: the agent asked whether the caller needed anything else. At "No, no, no. Thank you. Bye." `end_call` ran, and DotSIP hung up 3.1 seconds later |
| Google Gemini | `gemini` | At "Okay, thank you. Bye." `end_call` ran, the agent said "Goodbye.", and DotSIP hung up 3.1 seconds later |
| xAI Grok, English and Slovak | `grok` | At the caller's goodbye `end_call` ran, and DotSIP hung up 3.0 and 3.1 seconds later. The caller could interrupt the agent |

In every one of these calls the history showed one `check_opening_hours` step for each question, `end_call` as the last step, and `result` `hangup`. Not tested: a lone "Okay, thank you" after an answer on an OpenAI agent with this prompt.

For your own business, write the same three things for your agent: who it is, what it does for the caller (the jobs your tools do, in the caller's words), and which facts it must never invent. Keep it short. Add a sentence only for something the built-in prompts cannot know, for example the language and the tone, or an order a speaking model can follow ("find a free time before you book"). Never add a sentence that puts a goodbye next to an answer.

## Who calls the tools, in each voice arrangement

Who reads the prompt and who calls the tools depends on `voice_provider` of the agent and, for ElevenLabs, on `voice_config.mode`. Read both with `GET /v1/agents/{id}`. The providers are in [voice-providers.md](voice-providers.md). The short prompt is the same for all of them; the arrangement matters only when you write the end of the call yourself (next section).

| Arrangement | `voice_provider`, `mode` | Who speaks | Who calls the tools, `end_call` included | Short prompt | Longer prompt, if you want one |
| --- | --- | --- | --- | --- | --- |
| Delegate | `openai` | The OpenAI voice model | The OpenAI text model of the same session, when the voice model hands work over | Yes | Prompt A |
| Delegate | `elevenlabs`, `delegate` | ElevenLabs | The OpenAI text model inside DotSIP. Every sentence of the caller is handed to it | Yes | Prompt A |
| One model | `elevenlabs`, `direct` | The model at ElevenLabs | The same model | Yes | Prompt B |
| One model | `gemini` | The Google model | The same model | Yes | Prompt B |
| One model | `grok` | The xAI Grok model | The same model | Yes | Prompt B |

## Longer prompts that spell the ending out (optional)

Use one of these two prompts when you want to state the end of the call in your own words, or when the call history shows an agent of yours ending too early or too late. They are also the form that keeps the ending in the agent itself on an installation whose built-in prompts were rewritten without the ending rule. The published DotSIP videos use these longer prompts. Both forms work: the short prompt above and the longer prompt of the arrangement.

The two are not interchangeable: Prompt A is for the delegate arrangement, Prompt B for the one-model arrangement. When you move an agent to another arrangement (a new agent with another `voice_provider`, or another `voice_config.mode`), give it the longer prompt of the new arrangement in the same request, or the short prompt.

### Prompt A: delegate (OpenAI, ElevenLabs delegate)

```text
You are the receptionist of our office. You tell callers when we are open. You do not invent opening hours.

Delegate when the caller asks when we are open.
Delegate to end the call only when the caller is finished: says goodbye in any words, says that is all, or asks to end the call. A thank-you after an answer is not the end.
Do not delegate the greeting or small talk.

After a tool returns, say only what it returned and then wait for the caller. Never say goodbye or end the call in the same turn as an answer.
```

This prompt describes situations and names no tool. The voice model has no tools and does not choose one: it only decides that work must be handed over. Ending the call is work like any other. The voice model hands it over, the text model calls `end_call`, and DotSIP hangs up after the goodbye was played. The text model reads the same prompt and picks the tool from the tool descriptions.

What was verified with this prompt, word for word:

| Agent | Version | What happened |
| --- | --- | --- |
| OpenAI | DotSIP 0.2.0, 1 December 2026 | Two questions, two tool calls. At "No, thank you, bye" `end_call` ran, and DotSIP hung up 5.8 seconds after `end_call` |
| OpenAI | Previous version, 27 November 2026 | Two questions, two answers, a goodbye. The call ended 4 seconds after `end_call`; steps `check_opening_hours`, `check_opening_hours`, `end_call`, result `hangup` |
| ElevenLabs, delegate | Not called on any version | |

With ElevenLabs in delegate mode the tools are run by the same kind of model: an OpenAI text model inside DotSIP, with the same built-in text-model prompt and the same list of functions. One thing differs: no voice model decides to hand over. ElevenLabs passes every sentence of the caller to the text model, and the text model reads each line that begins with `Delegate` as "use a tool here".

### Prompt B: one model (ElevenLabs direct, Google Gemini, xAI Grok)

```text
You are the receptionist of our office. You tell callers when we are open. Use the check_opening_hours tool for that and never invent opening hours.

After you answer, wait for the caller. Never end the call in the same turn as an answer.

When the caller is finished (says goodbye in any words, says that is all or that they need nothing else, or asks to end the call), call the end_call tool at once. Say your one short farewell only after the tool is confirmed. Never just say goodbye: that leaves the line open.
```

This prompt names the tools, `end_call` among them, and it fixes an order: the tool first, the farewell after the tool is confirmed. One model hears the caller, speaks, and calls the tools itself. For such a model, saying goodbye feels like ending the call. Once it has said goodbye it calls nothing and waits. So for a model that calls the tools itself, never put the farewell before the tool.

What was verified with this prompt, word for word, together with the description of `end_call` in [ending-a-call.md](ending-a-call.md):

| Agent | Version | What happened |
| --- | --- | --- |
| ElevenLabs, direct mode, conversation model `gpt-4o-mini` | Previous version, 27 November 2026 | The caller said "No, that's all. Thank you. Bye." The model called `end_call`, the agent said "You're welcome! Have a great day!", and the call ended 4.3 seconds after `end_call` |
| Google Gemini, voice `Kore`, the default model | Previous version, 27 November 2026 | The caller said "Thank you for your help. Bye." The model called `end_call`, the agent said "Goodbye.", and the call ended 3.5 seconds after `end_call`. It was the first call of that agent |
| ElevenLabs direct, Gemini, Grok | DotSIP 0.2.0 | Not called with this prompt. These three were called on 0.2.0 with the short prompt (table above) |
| xAI Grok | Against the live xAI API, not on a phone call | Grok answered the question with the tool, waited, and called `end_call` only when the caller said "Great, thank you. That's all. Bye."; the farewell came after the confirmation |

Two wordings failed on an ElevenLabs agent in direct mode, three times: "say one short farewell and end the call" and "say one short farewell and call the end_call tool in the same turn". Each time the agent said its farewell ("Have a great day!", "Goodbye!") and called nothing. The caller had to hang up. The call history showed one step, the opening-hours tool, and the result `ended`.

DotSIP's Grok connection adds four things to the ending by itself, whichever prompt the agent has: a note after all instructions ("When the caller only thanks you or says okay after your answer, answer briefly and wait for them; that is not the end of the call. When the caller says goodbye, your turn is only the end_call call, with no words before it. After end_call is confirmed, say one short farewell in the language of the call."), the dropping of a sentence Grok says with `end_call` when none of it has been played yet, a hold of `end_call` until a sentence partly played was heard to its end and 0.8 seconds more, and a refusal of `end_call` when the caller speaks during that time. The details and the log lines are in [ending-a-call.md](ending-a-call.md), section xAI Grok. A weaker ending sentence failed with Grok in a test against the live xAI API: "When the caller is finished, call the end_call tool, then say one short goodbye", with the description "End the phone call.", made Grok call `end_call` right after its first answer.

### Why the two longer prompts differ

In the delegate arrangement the model that speaks cannot act. A tool name in its prompt is a word it may say aloud, and it cannot call it. It needs situations: when to hand over, and that the end of the call is handed over too. In the one-model arrangement the model that speaks is the model that acts. It has the functions, so the prompt can name them, and it must call `end_call` before it says goodbye, because after the goodbye it considers the call finished. Prompt A on a one-model agent leaves the line open after the goodbye. Prompt B on an OpenAI agent puts tool names into the mouth of a voice model that has no tools.

## What the built-in prompts already carry

Two built-in prompts are sent on every agent call before the agent prompt. They hold the mechanics that are the same for every business: how work is handed over, how a tool result is spoken, and how a call ends, in the form of each arrangement. The exact ending sections are quoted in [ending-a-call.md](ending-a-call.md), section What carries the ending. This is why the short prompt needs no sentence about the end: the calls in the table of the first section ran with the factory built-in prompts.

The agent prompt adds what the built-in prompts cannot know: your business, what the agent must never invent, and, if you wish, your own words for the end of the call. The built-in prompts can be rewritten for the whole installation on the admin page **Built-in prompts** or with `PATCH /v1/builtin-prompts`. An installation whose built-in prompts no longer carry the ending rule needs the ending in the agent prompt: use the longer prompt of the arrangement, or restore the factory text. They are described in [call-flow.md](call-flow.md), section Built-in prompts.

## Who reads which text

| Text | Reader | Job |
| --- | --- | --- |
| Agent prompt | Delegate: the voice model and the text model. One model: that model | Who the agent is, what it does, what must not be invented. Optionally when work is handed over and when the call ends. |
| Router prompt | The model that calls the tools | Which of the offered tools to call, in what order, and when to call none. |
| Tool description | The model that calls the tools, on that function | When this one tool is the right one. |
| Parameters JSON | The model that calls the tools, as the schema | How to fill each argument. See [tool-parameters.md](tool-parameters.md). |
| Route `prompt` | The same readers as the agent prompt, this call only | Who is calling and the tone for this call. Do not repeat the whole agent prompt here. The flow is in [call-personalization.md](call-personalization.md). |
| Built-in prompts | Voice prompt: the voice model. Text-model prompt: the model that calls the tools | The mechanics every agent shares, the end of the call included. See [call-flow.md](call-flow.md). |

In the delegate arrangement the voice model does not choose the tool name. It decides that the text model should work. With tool delivery `all` (the default), the text model then sees each allowed tool as a full function: name, the whole `description`, and the parameters. With `open`, it sees an index and calls `open_tools` before it sees up to 8 full schemas. That list is not sent to the voice model. The call, with an example, is in [call-flow.md](call-flow.md).

The text model does not receive every word of an OpenAI call. It runs when the voice model hands work over, and again after a tool result. With ElevenLabs in delegate mode it runs for every sentence of the caller.

Tool schemas are not copied into the prompt. If the prompt contains the parameters JSON, a voice model treats the schema as something to say.

## What to write

1. **Role.** Who the agent is. One sentence.
2. **The job.** What the agent does for callers, in the caller's words: the things your tools do. The tool descriptions say when each tool is used; the prompt does not have to name them.
3. **Never invent.** Every fact that comes from a tool: "You never invent opening hours."

That is the short prompt. Add only what the built-in prompts cannot know:

4. **Language and tone**, when callers speak another language than the agent's `language` or the installation's voice language ([voice-providers.md](voice-providers.md), section The language of the call).
5. **A required order**, as a sentence a speaking model can follow ("find a free time before you book"). The matching order for the model that calls the tools belongs in the router prompt ("call search_slots before book_slot").
6. **The end of the call in your own words**, only in the form of Prompt A or Prompt B, with the rules of the next section.

## Ending the call

Nothing has to be written for the end of the call: the short prompt ends calls on every arrangement (first section). When you write the end yourself, write these four things. Each one is a line of Prompt A or Prompt B.

| Write | Wording |
| --- | --- |
| When the call ends | The caller is finished: says goodbye in any words, says that is all or that they need nothing else, or asks to end the call. |
| What is not the end | A thank-you after an answer. A pause. The end of the agent's own answer. |
| That an answer and the end are two turns | Prompt A: "After a tool returns, say only what it returned and then wait for the caller. Never say goodbye or end the call in the same turn as an answer." Prompt B: "After you answer, wait for the caller. Never end the call in the same turn as an answer." |
| How the end is carried out | Prompt A: "Delegate to end the call only when the caller is finished". Prompt B: "call the end_call tool at once. Say your one short farewell only after the tool is confirmed. Never just say goodbye: that leaves the line open." |

Never write a sentence that puts the goodbye next to the answer. This sentence was in an agent prompt:

```text
After a tool returns, say only what it returned. One short farewell, then the call ends.
```

The model read it as: answer, say goodbye, end. On the call the caller asked "When are you open on Wednesdays". The agent said "On Wednesday we are open from 8:00 to 18:00. Goodbye." and `end_call` ran 1.4 seconds after the tool result. The same happens with "Find a time before you book. One short farewell, then the call ends." and with any "then say goodbye" that follows an instruction about answering.

What happens when the model decides to end:

1. `end_call` is called. In the delegate arrangement the voice model hands the end over, the text model calls `end_call`, and the voice model says the farewell. In the one-model arrangement the model calls `end_call` itself, before it says goodbye.
2. `end_call` is offered on every call, whatever tools the agent lists and whatever right the route gave. DotSIP confirms it itself. Nothing is sent to your server, unless the tool `end_call` has an endpoint of your own **and** is in the agent's `tools`. See [tools-for-agents.md](tools-for-agents.md), section Hanging up.
3. DotSIP lets the farewell play and then hangs up: at least 3 seconds after the confirmation, as soon as the farewell has been played, and without a farewell when none has begun within the agent's farewell cap (`end_call_seconds`, default 4). The rules are in [ending-a-call.md](ending-a-call.md), section When DotSIP hangs up after `end_call`.

The description of the tool `end_call` is what makes the model call it at the right moment, together with the built-in prompts and any ending lines of the agent prompt. The description is in [tools-for-agents.md](tools-for-agents.md), section Hanging up. Leave it as it is.

The end of a call does not depend on a particular word or on a language. Do not add a list of farewell words to the prompt, and do not ask the caller to say a fixed phrase. Describe the situation: the caller is finished. The same prompt then ends a call in any language the caller speaks.

The complete chapter is [ending-a-call.md](ending-a-call.md): the steps of an ending, what each line of the two longer prompts prevents, every wording that failed, the description of the tool, and how to check an ending in the call history. Check the end on the first test call: [agent-handbook.md](agent-handbook.md), section After the first call.

## Tokens

Three tokens are filled in this field, and only if you type them. Nothing else is. `{{AGENT_NAME}}` stays as the characters you wrote. The same three are filled in the route `prompt`. They are not filled in the tool-router prompt.

### Where each token is filled

| Token | Agent prompt and route `prompt` | Greeting on the Prompt page | Built-in voice prompt | Tool-router prompt, tool description, Parameters JSON, operator prompt |
| --- | --- | --- | --- | --- |
| `{{ENABLED_TOOLS}}` | Yes, if you type it | Yes, per call | Yes, per call | No |
| `{{CALLER_NAME}}` | Yes, if you type it | Yes, per call | Yes, per call | No |
| `{{GREETING}}` | Yes, if you type it. Inner tokens inside that greeting are not filled again | Do not write this inside the greeting | The greeting text is inserted here | No |
| `{{AGENT_NAME}}` | No | Yes | Yes, from the Voice page | No |
| `{{ORGANIZATION_NAME}}` | No | Yes | Yes, from the Voice page | No |
| `{{AGENT_LANGUAGE}}` | No | Yes | Yes, from the Voice page | No |
| `{{AGENT_LOCALE}}` | No | Yes | Yes | No |
| `{{OUT_OF_SCOPE_MESSAGE}}` | No | Yes | Yes, from program config, not an admin field | No |

Outbound calls also fill `{{CALLEE_NAME}}`, `{{FROM_NAME}}`, `{{MESSAGE}}`, and `{{BRIEFING}}` in the built-in outbound prompt. Those are not fields you edit.

| Token | Becomes |
| --- | --- |
| `{{ENABLED_TOOLS}}` | Comma-separated names that remain after the agent's tool list and the call right. `end_call` is always included. |
| `{{CALLER_NAME}}` | `user` from the route reply. If the route sent no name, a general word for the caller. |
| `{{GREETING}}` | The greeting stored in the program settings. |

The tool schemas are not inserted here. The model that calls the tools receives them as functions. You do not have to paste `{{ENABLED_TOOLS}}` for that to happen.

## The router prompt for the same agent

The router prompt is only the tie-break and the order. The built-in router `tool-router-builtin` ships with this prompt, word for word:

```text
Use a tool when the caller's request or a rule above needs one. When no tool fits, answer without a tool.
```

An installation updated from an older version whose router still had the old factory prompt ("Pick one tool that matches what the caller just asked. If none fits, pick none.") gets this text when the new program starts; a prompt you changed stays. For the agent above, the built-in router prompt needs no change. A desk that books times adds the order:

```text
Pick one offered tool, or none.
search_slots before book_slot.
If nothing in the list matches, call no tool.
end_call only when the caller is finished. It is the last call of the conversation.
```

The tool description for `search_slots` says to call it before offering a time. The parameters `description` for `day` says the format is `YYYY-MM-DD`. Those sentences do not go in the agent prompt again.

## What does not belong here

- The parameters object, property names as a schema, or `required`.
- The endpoint URL, a token, or a SIP URI.
- The extension to transfer to. The tool result sends `do` and `phone`. See [tool-call.md](tool-call.md).
- A test that the caller must say the tool id. The model matches the situation to the tool description.
- A list of words that end the call, or a fixed farewell phrase the caller must say.
- Instructions for a different agent. One prompt is this agent only.

## When tools still do not run

- The route reply did not name this agent, so the voice session never started.
- The tool is not in the agent's `tools`, or the tool does not list the right of the call. The model never sees it. The agent prompt cannot override that. `end_call` is the one exception: it is always offered.
- The prompt tells the model to answer from itself ("just tell them the times"). It will not hand the work over.
- The tool's description does not cover the question: the model reads it word by word ([case-studies.md](case-studies.md), entry 11).
- The parameters JSON is invalid, so the call is dropped before the endpoint is reached. See [tool-parameters.md](tool-parameters.md).

## When the call ends wrongly

| The call history shows | Cause | Fix |
| --- | --- | --- |
| `result` is `ended` and no step has `kind` `end_call` | The caller had to hang up. A sentence in the agent prompt puts the farewell before the tool or tells the model to say goodbye by itself; or the built-in prompts were rewritten without the ending rule; or the description of `end_call` was shortened | Remove that sentence, or use Prompt A or Prompt B whole. Restore the factory built-in prompts and the description of `end_call` ([ending-a-call.md](ending-a-call.md)). For ElevenLabs run the voice set-up |
| `result` is `hangup`, `end_call` a few seconds after the first tool step, the transcript one question long | The prompt joins the answer and the goodbye | Remove that sentence. The short prompt has none; a longer prompt says "then wait for the caller. Never say goodbye or end the call in the same turn as an answer." |
| `result` is `hangup` and the last step has `kind` `end_call` | Nothing. This is a call the agent ended | |

Both failures, with the log lines, are in [case-studies.md](case-studies.md).
