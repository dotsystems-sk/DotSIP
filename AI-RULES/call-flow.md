# Call flow for configuring agents

Read this before you design a desk, a booking line, or any set of tools. The program you configure is a binary. You will not see its source. This page is the runtime.

Two other pages carry the JSON bodies: [json-messages.md](json-messages.md) and [route-decision.md](route-decision.md). How to write each text is in [agent-prompt.md](agent-prompt.md), [tool-parameters.md](tool-parameters.md), and [tools-for-agents.md](tools-for-agents.md). How a call ends is in [ending-a-call.md](ending-a-call.md).

## Two models, one session

A live call with an OpenAI voice is one OpenAI session with two models. They are not two HTTP servers, and your tool endpoint is not a third model. The other voice providers are in the section The other voice providers below.

| Model | Where it is set | What it does | What it does not do |
| --- | --- | --- | --- |
| Voice model | `agents.live_model` | Hears the caller and speaks. Decides that work should be handed to the text model. | Does not receive the tool schemas. Does not pick a tool name. Does not call your URL. |
| Text model | The model on the agent's tool router row | Sees the tool schemas. Picks one tool and fills the arguments. After the result, writes the sentence the voice model should say. | Does not speak on the phone. Does not run for the greeting. |
| Your HTTP server | `call_routes.url` and `catalog_tools.endpoint` | Answers `dotsip.route` and `dotsip.tool-call`. | Does not choose the tool. Does not see either prompt. |

The built-in router `tool-router-builtin` is the text model plus the router prompt. DotSIP does not POST `dotsip.tool-router` while the caller is on the line. An external router URL is not called on a live call either. See [tool-router.md](tool-router.md).

## What each model receives

At session start DotSIP sends both sides together.

**Voice model**

- `session.model` is the agent's live model, for example `gpt-live-1`.
- `session.instructions` is text only. It is the program's built-in voice instructions, then `agents.prompt`, then the route `prompt` for this caller.
- There is no tools array on this side. A tool name may appear in the built-in sentences ("when to hand work over"). The catalog descriptions are not copied here.
- The greeting is a commentary to this model. The text model does not run for it.

**Text model**

- `delegation.responses.model` is the model saved on the agent's tool router. The built-in row can point at a text model such as a GPT responses model. It is not the live model.
- `delegation.responses.instructions` is the program's built-in backend text, then the same agent prompt, then the same route prompt, then `tool_routers.prompt`.
- `delegation.responses.tools` is the function list. `tool_choice` is `auto`.
- `delegation.responses.tools` is the only place the catalog is sent. Each item is the whole function, not a name:

```json
{
  "type": "function",
  "name": "search_extensions",
  "description": "Find an internal extension by the person's name or by the extension number the caller dictated. Use this for a name. Do not use it to book a visit or to record arrival.",
  "strict": true,
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "Name or extension digits the caller said. Not a SIP URI."
      }
    },
    "required": ["query"],
    "additionalProperties": false
  }
}
```

`description` is `catalog_tools.description` in full. It is not shortened and there is no second, later description. Argument `description` fields inside `parameters` are sent as well. The endpoint URL, a bearer token, and `x-dotsip-wait` are not sent. See [tool-parameters.md](tool-parameters.md).

The backend text also contains a line of allowed names (`{{ENABLED_TOOLS}}`). That line is names only. The text model still needs the function objects above. Do not paste those objects into `agents.prompt`. The voice model would treat them as words to say.

An empty `agents.prompt` does not mean a blank agent. The built-in voice text and the built-in text-model text are still there. They are neutral: they hold the mechanics of a call, the end of the call included, and name no business and none of your tools. Write the agent prompt yourself, so the agent knows what its job is and what it must never invent. The prompt to start from is in [agent-prompt.md](agent-prompt.md), section The prompt to start with.

## The other voice providers

The two-model picture above is an agent with `voice_provider` `openai`. The provider of the agent decides who speaks and who calls the tools. The tools, the rights, the route and your endpoints are the same with every provider.

| `voice_provider`, `mode` | Who speaks | Who calls the tools | Who receives the function list |
| --- | --- | --- | --- |
| `openai` | The OpenAI voice model | The OpenAI text model, when the voice model hands work over | The text model |
| `elevenlabs`, `delegate` | ElevenLabs | The same text model inside DotSIP. ElevenLabs passes every sentence of the caller to it and speaks its answer | The text model |
| `elevenlabs`, `direct` | The model at ElevenLabs | The same model | That model |
| `gemini` | The Google model | The same model | That model |
| `grok` | The xAI Grok model | The same model | That model |

Where one model speaks and calls the tools, it receives what the text model receives: the built-in text-model prompt, the agent prompt, the route prompt, the router prompt, and the functions. A Grok model also receives one sentence DotSIP adds after all of these ([ending-a-call.md](ending-a-call.md), section xAI Grok). DotSIP still refuses a tool that the right of the call does not allow. Gemini and Grok keep one agent for the whole call: a tool result with `agent` is refused on such a call. Because the reader of the agent prompt differs, the prompt differs too: [agent-prompt.md](agent-prompt.md), section Prompt by voice arrangement. The set-up of each provider is in [voice-providers.md](voice-providers.md).

## One call, in order

The caller wants an extension. The route already decided this agent and this right. The text model was given `search_extensions` and `transfer_extension` because those two are in the agent's `tools` and list this right. It was also given `end_call`, which every call has.

1. SIP invite. DotSIP has not answered. It POSTs `dotsip.route`. `caller.rights` is null. Your server returns `answer` and `agent`, with `rights`, `user`, and a short `prompt`. Bodies are in [json-messages.md](json-messages.md).
2. DotSIP keeps the tools that are on that agent and on that right. `right-5` does not include `right-1`. A tool missing either link is absent for the whole call. `end_call` is the exception: it is offered on every call.
3. DotSIP answers and opens the session described above.
4. The voice model greets. No tool runs.
5. The caller says they need the extension of the sales desk. The voice model hands that situation to the text model. It does not send a free sentence such as "find out whether extensions exist". The text model already has the function list.
6. The text model returns one function call, for example `search_extensions` with `{ "query": "sales" }`.
7. DotSIP POSTs `dotsip.tool-call` to that row's `endpoint`. Your server returns JSON. You do not pick a different tool in this response. If you return `do` and `phone`, DotSIP strips those keys before the model sees the body and places the refer itself. See [tool-call.md](tool-call.md).
8. The same JSON, without the stripped keys, goes back to the text model as the tool result. The text model writes the sentence to speak. The voice model says it.
9. The next caller utterance starts at the voice model again. The text model runs only when the voice model hands work over, and again after a tool result.

```json
{
  "format": "dotsip.tool-call",
  "format_version": 1,
  "call_id": "c-7f3a",
  "tool": "search_extensions",
  "arguments": { "query": "sales" },
  "caller": {
    "number": "+421901234567",
    "name": "Peter",
    "rights": "right-5"
  }
}
```

```json
{
  "ok": true,
  "tool": "search_extensions",
  "result": {
    "display_name": "Sales",
    "spoken": "extension two hundred"
  }
}
```

## The list does not change mid-call

With tool delivery **All** (the default), the text model keeps the schemas from step 3 until the session ends. They are not dropped as the transcript grows. Nothing in a later turn loads a longer description, and nothing narrows the list to "the three that match this sentence".

A tool result may include `prompt`. That text is appended to the voice instructions. A tool result may include `agent`. The right stays the one from the route reply. The open session is not given a new tools array. Do not design a flow that picks a category first and then expects the detailed schemas of that category to appear, unless that agent is set to **Open** below.

The route runs before the caller speaks. It can choose the agent and the right from the number, the dialed user, and your own directory. It cannot choose them from the caller's first sentence. The agent you return must already hold every tool that first sentence might need.

## A large system

Booking, extensions, attendance, and a price list can live on one agent. Give the text model one tool per job, with a description that says when it is the one to call and which neighbour it is not.

| Caller says | Tool | Why it is one tool |
| --- | --- | --- |
| "What is the extension of sales?" | `search_extensions` | Name and dictated digits are both `query`. A second tool `search_extensions_by_id` is how the model picks the wrong one. |
| "Put me through." | `transfer_extension` | The extension number comes from the search result, not from the model inventing a SIP URI. |
| "Book me tomorrow at nine." | `search_slots`, then `book_slot` | Order goes in the router prompt. The voice prompt only says to hand booking over. |
| "I am arriving." | `record_attendance` | `action` is `arrive` or `leave`. Two tools that differ by one word will be confused. |

Write the neighbour into the description:

```text
Find an extension by name or by dictated digits.
Do not use this to book a visit (book_slot) or to record arrival (record_attendance).
Do not invent an extension the tool result did not return.
```

The router prompt is only the tie-break and the order. Example: "search_extensions before transfer_extension. search_slots before book_slot. If the sentence matches two tools, call none." It is not a second copy of the schemas. No token in it is replaced.

Split with rights when a person must not be able to cause an action. A visitor right omits `record_attendance`. An administrator right includes it. That split is permission, not a way to hide a hundred similar tools from the model. The text model still receives every tool on the right you sent, each with its full description.

If two descriptions could both match the same sentence, the text model will pick one of them. Fix the descriptions or merge the tools. Do not add a step where the text model asks your server for the long text of a tool. That step does not exist.

## Tool delivery on the agent

Each agent has **Tool delivery**. The admin field is on the agent. The column is `agents.tool_delivery`. The default is `all`. Leave it there for an agent that already works. Those calls receive every allowed full schema at session start.

| Value | What the text model gets at the start | Mid-call |
| --- | --- | --- |
| `all` | Every tool on the agent that the caller's right also allows. Full `description` and parameters. | The list stays. |
| `open` | An index in the instructions (id and the first sentence of each description), plus the function `open_tools`, plus `end_call`. | `open_tools` with up to 8 ids replaces the detailed schemas. `open_tools` and `end_call` stay. Another `open_tools` call replaces the previous eight. |

`open` is not chosen by a count. A catalog of 500 tools stays on `all` until you set that agent to `open`. Ids the caller is not allowed to use are dropped. An id that is not in the index is dropped. The voice model still does not receive schemas.

Do not name a catalog tool `open_tools`. If that id already exists, the agent stays on `all` for that call.

## Farewell cap on the agent

Each agent has **Farewell cap (s)**. The column is `agents.end_call_seconds`, the API field `end_call_seconds`. The default is `4`. It counts from the moment `end_call` was confirmed, and it is how long the farewell may take to **begin**. After the confirmation DotSIP keeps the line up at least 3 seconds. A farewell that has begun plays to its end: DotSIP hangs up when nothing was played to the caller for 1.2 seconds. When no farewell sound has begun within the cap, DotSIP hangs up without one. 30 seconds after the confirmation DotSIP hangs up in any case. A value below 1 is stored as 1, a value above 30 as 30. An existing row with no value behaves as 4. What is said is never inspected: no word, in any language, ends a call. The log lines are in [ending-a-call.md](ending-a-call.md).

## Built-in prompts

Two prompts are in the program. They are sent on every agent call, before the agent prompt, even when `agents.prompt` and the router prompt are empty.

| Prompt | Who reads it | Field of `/v1/builtin-prompts` |
| --- | --- | --- |
| Voice prompt | The OpenAI voice model | `voice` |
| Text-model prompt | The model that calls the tools: the text model of OpenAI and of ElevenLabs delegate, or the one model of ElevenLabs direct, Gemini and Grok. It comes before the agent prompt and the route prompt | `backend` |

ElevenLabs in delegate mode speaks with a fixed text DotSIP writes into the ElevenLabs agent; it is not one of these two.

The factory texts are neutral English sample texts about DotSIP, for you to adapt. They hold only the mechanics every agent shares: how work is handed over, how a tool result is spoken, and how a call ends. They name no business and none of your tools; the language of the call is filled in from the agent. In this version they carry the ending rule for every arrangement (quoted in [ending-a-call.md](ending-a-call.md)). With the factory texts an agent prompt that says nothing about the end of the call ends it: verified on real phone calls with DotSIP 0.2.0 for OpenAI, ElevenLabs delegate and direct, Gemini and Grok. A rewrite that drops the ending rule needs the ending in every agent prompt: the longer prompts of [agent-prompt.md](agent-prompt.md).

They are defaults. An installation may rewrite them for its own conditions, for all its agents at once. They are read and changed on the admin page **Built-in prompts**, in the left menu in the group Agent, between **Agents** and **Models**, or with `GET /v1/builtin-prompts` and `PATCH /v1/builtin-prompts` ([system-api.md](system-api.md)). The page warns that an edit can break every call. Each box has **Restore the factory prompt**; in the admin an empty box is the same as restore. Through the API, `null` restores a text; an empty string is refused with `400`. The factory text stays in the program.

Placeholders in double braces, such as `{{AGENT_NAME}}`, `{{GREETING}}` and `{{ENABLED_TOOLS}}`, stay in the text exactly as they are; the program fills them on every call. A change applies to the next call: each agent call reads the saved texts when it starts, and a call already running keeps the texts it started with. The one exception is a voice session that starts without an agent, which a route answer cannot start; it happens only when DotSIP could not open its database when it started, and such a session uses the texts read at program start.

Change a built-in prompt only when every agent of the installation needs the change. What one agent needs goes into its own prompt.
