# Voice providers: who speaks on the call

An agent in DotSIP is a prompt, a set of tools, and a **voice provider**. The provider is the live service that hears the caller and speaks back. The prompt, the tools, the rights and the route work the same with every provider; only the voice and the speed change.

| Provider | Value of `voice_provider` | What it is |
| --- | --- | --- |
| OpenAI | `openai` (default) | An OpenAI live model hears and speaks. An OpenAI text model in the same call runs the tools, when the live model hands work over to it. Needs the OpenAI key on both models under **Models**. |
| ElevenLabs | `elevenlabs` | ElevenLabs hears and speaks, with any voice from your ElevenLabs account, including cloned ones. Runs in one of two modes, below. |
| Google Gemini Live | `gemini` | One Google model hears, speaks and calls the tools itself. Needs only a Google API key on the agent. The lowest price per minute. |
| xAI Grok Voice | `grok` | One xAI model hears, speaks and calls the tools itself. Needs only an xAI API key on the agent. Verified on real phone calls in English and Slovak with DotSIP 0.2.0. |

Which one to take:

| You want | Take |
| --- | --- |
| The lowest price and a fast answer | Gemini |
| Your own or a cloned voice, the most natural speech | ElevenLabs, direct mode |
| The speaking model must not be able to act by itself | ElevenLabs, delegate mode |
| What has run in production the longest | OpenAI |
| xAI's voices, or a second provider of the one-model kind besides Gemini | Grok |

Every agent chooses its own provider. Two agents on the same DotSIP can use different ones, and the route decides which agent answers a call.

The provider is chosen when the agent is created and cannot be changed later. Another provider on the same number is another agent and one changed value in the answer of your route endpoint. The route endpoint, the tool endpoint, the tools and the SIP account stay as they are.

## The prompt, and who calls the tools

One short prompt serves every provider: who the agent is, what it does for callers, and what it must never invent. It names no tool and says nothing about the end of the call; DotSIP's built-in prompts carry both, in the form each provider needs. With the same three sentences, real calls with DotSIP 0.2.0 were answered, used the tool and ended by the agent on all five arrangements below. The prompt, and what each call did, is in [agent-prompt.md](agent-prompt.md).

The providers differ in one thing: which model calls the tools. It matters only when you write the end of the call into the prompt yourself; then the longer prompt of the arrangement fits, and the other one fails, most visibly at the end of a call.

| Provider, mode | Who calls the tools, `end_call` included | The short prompt | A longer prompt, if you write the ending yourself |
| --- | --- | --- | --- |
| OpenAI | A text model inside DotSIP. The speaking model hands work over to it | Yes | Says when to **delegate**, the end of the call included. Names no tool (Prompt A) |
| ElevenLabs, delegate | A text model inside DotSIP. The speaking side hands every sentence over to it | Yes | The same as for OpenAI |
| ElevenLabs, direct | The model that speaks | Yes | Names the tools. At the end: call `end_call` first, say the farewell after it is confirmed (Prompt B) |
| Google Gemini | The model that speaks | Yes | The same as for ElevenLabs direct, word for word |
| xAI Grok | The model that speaks | Yes | The same as for ElevenLabs direct, word for word |

How a call ends, and the wordings that left the line open, are in [ending-a-call.md](ending-a-call.md).

## Where each key is stored

| Provider | Where the key is | How to store it | How to check it |
| --- | --- | --- | --- |
| OpenAI | On the model. Each model can have its own key | **Models**, open the model, **API key**. API: `PATCH /v1/models/{id}` with `{"api_key": "sk-..."}`, where `{id}` is the numeric id from `GET /v1/models` | `has_api_key` is `true` on the live model of the agent and on the text model of its tool router |
| ElevenLabs | On the agent | **Agents**, open the agent, **API key (empty keeps the stored one)**. API: `voice_api_key` on the agent | `has_voice_api_key` is `true` on the agent |
| Google Gemini | On the agent | The same field. API: `voice_api_key` on the agent | `has_voice_api_key` is `true` on the agent |
| xAI Grok | On the agent | The same field. API: `voice_api_key` on the agent | `has_voice_api_key` is `true` on the agent |

A key is write-only: it is stored encrypted and never returned. An agent stores one voice key, for the provider it uses. Without its key an agent does not start: the call rings and drops, and the call history shows the result `failed`. In the admin the agent form shows **API key of the voice provider is stored** or **No API key of the voice provider**.

Where the model of each provider is chosen: an OpenAI agent names its live model in `live_model`; a Gemini agent names the model in `voice_config.model`; a Grok agent names the model in `voice_config.model`; an ElevenLabs agent names the conversation model in `voice_config.conversation_llm`. The models themselves are listed on the page **Models** ([integration-api.md](integration-api.md), section Models). `live_model` is needed only by an OpenAI agent: ElevenLabs, Gemini and Grok agents are created without it.

This page is written so that a person can follow it by clicking, and so that an AI assistant can tell a person exactly where to click. No source code is needed; everything is in the admin or in the integration API.

## The language of the call

Every provider has the field **Language** in the admin and `voice_config.language` in the API. Pick it from the list; empty is **Not set**. What DotSIP does with it differs per provider:

| Provider | A language set | **Not set** (empty) |
| --- | --- | --- |
| OpenAI | A code such as `en` or `en-US`. The voice speaks it | The installation's voice language (page **Languages**, `voice_language` of `GET /v1/languages`) |
| ElevenLabs | Sent to the ElevenLabs agent as its language, a code such as `sk` | DotSIP sends no language, and the ElevenLabs agent keeps its own (English when DotSIP created it) |
| Google Gemini | Sent to Google as a locale. The admin list stores `sk-SK` for Slovak, `en-US` for English and so on | DotSIP sends no language code, and Gemini recognises the spoken language by itself |
| xAI Grok | Sent to xAI as a hint for recognising the caller, a code such as `sk` | DotSIP sends no hint, and Grok recognises the spoken language by itself |

With every provider the built-in prompt also tells the model which language the caller hears: the agent's language, otherwise the installation's voice language, otherwise English. A language named in the agent prompt wins over both. So set the language, and say it in the prompt when callers speak a language other than English.

## ElevenLabs: the two modes

ElevenLabs always does the hearing and the speaking. The difference is **who decides and who runs your tools**.

| | Delegate | Direct |
| --- | --- | --- |
| Value of `mode` | `delegate` (default) | `direct` |
| Who runs the tools | An OpenAI text model inside DotSIP. ElevenLabs passes every sentence of the caller to it and speaks its answer. | The model at ElevenLabs. It calls your tools itself; DotSIP executes them. |
| Models in the chain | Two | One |
| Speed | Slower: every answer waits for the second model (measured: about 1.3 s to decide plus about 2 s to speak after a tool). | Faster: measured about 1 s from the tool to the spoken answer. |
| What you pay | ElevenLabs minutes, the ElevenLabs model, and the OpenAI text model. | ElevenLabs minutes and the ElevenLabs model. |
| Control | Strictest. The speaking model knows nothing and cannot act; only the text model sees your tools. | The speaking model sees the tools of the agent. DotSIP still refuses a tool the caller's right does not allow. |
| Needs an OpenAI key | Yes, on the text model of the agent's tool router: an enabled model with the role `responses` that supports tools. | No. No OpenAI model is used during the call. |
| The prompt | The delegating prompt, as for an OpenAI agent. | The prompt that names the tools and calls `end_call` before the farewell. |

In both modes your tools are the same tools: the same endpoint (your PHP script or any HTTP server) receives the same `dotsip.tool-call`. Nothing changes on your server when you switch. See [tool-call.md](tool-call.md).

Choose **direct** when speed and price matter and the agent's tools are safe for the model to choose from. Choose **delegate** when you want the speaking model to be unable to do anything by itself.

You can switch at any time. The next call uses the new mode.

## Set up an ElevenLabs agent in the admin, click by click

You need: an ElevenLabs account, and an API key from it. In ElevenLabs open your profile, **API keys**, **Create key**. The key must be allowed to read and write **Agents** (ElevenLabs calls the permission *ElevenLabs Agents* or *Conversational AI*). Copy it; ElevenLabs shows it once.

1. Open the DotSIP admin in the browser and sign in.
2. In the left menu click **Agents**.
3. Click the agent you want to change, or fill the form **New** at the top to create one.
4. **Voice provider**: choose `ElevenLabs remote agent`. This is chosen once, when the agent is created.
5. **Who runs the tools**: choose `Direct` or `Delegate` (the table above).
6. **API key (empty keeps the stored one)**: paste the key. The field is empty when you come back later; an empty field keeps the stored key.
7. **ElevenLabs agent ID (empty: DotSIP creates it)**: leave it empty. DotSIP creates the agent in your ElevenLabs account when you save. Fill it only when you already have an agent there that DotSIP created before.
8. **First sentence said on answer**: what the agent says when it picks up, for example `Good morning, how can I help you?`. Empty means the agent waits silently for the caller to speak first.
9. **Language**: pick the language of the call, for example `Slovak` or `English`.
10. **Voice ID**: save once, then click **Load ElevenLabs voices (own and cloned)** under the form and pick one from the list.
11. **Tools**: tick the tools this agent may use. Hanging up (`end_call`) is always there; you do not tick it.
12. **Prompt**: what the agent is, what it does for callers and what it must never invent: the short prompt of [agent-prompt.md](agent-prompt.md). It is the same in direct and in delegate mode. Only a longer prompt that spells the ending out differs between the two modes.
13. Click **Save**.

After **Save** a line appears above the form:

- `ElevenLabs agent is ready in DIRECT mode. It calls these tools itself: ...` or `ElevenLabs agent is ready in DELEGATE mode: ...`: everything is set. Call the number.
- `Saved, but the ElevenLabs agent could not be set up: ...`: the settings are stored, the ElevenLabs account was not changed. The reason is in the line (a wrong key, a key without the Agents permission, no internet). Fix it and click **Save** again.

You never set anything up in the ElevenLabs dashboard. DotSIP creates the agent there, gives it the tools, and keeps them equal to the tools ticked in DotSIP: on every **Save**, and again before a call if something differs.

**Do not** add webhook tools, MCP servers, a knowledge base or a workflow to that agent in the ElevenLabs dashboard. DotSIP checks the agent before every call and refuses the call when it finds something that could act outside DotSIP.

### Switching the mode later

**Agents**, click the agent, change **Who runs the tools**, **Save**. Wait for the line `ElevenLabs agent is ready in ... mode`. The next call uses it.

### Changing the tools later

Tick or untick tools on the agent and **Save**. In direct mode the line after saving lists the tools the ElevenLabs model now has. When you change a tool itself (its description or parameters, under **Tools**), open the agent and click **Save** once; if you forget, DotSIP updates the ElevenLabs agent by itself before the next call, which makes that one call start about a second later.

## The same through the integration API

All of it is on the agent object of [integration-api.md](integration-api.md).

| Field | Meaning |
| --- | --- |
| `voice_provider` | `openai`, `elevenlabs`, `gemini` or `grok`. |
| `voice_api_key` | The key of the voice provider (ElevenLabs, Google or xAI). Write-only: it is never returned; `has_voice_api_key` says whether one is stored. Needs the scope `credentials:write` when the DotSIP key lists scopes. |
| `delete_voice_api_key` | `true` removes the stored key. |
| `voice_config` | Object, below. A PATCH replaces the whole object: send every field you want to keep. |

Every provider accepts only its own keys in `voice_config`. A key the provider does not have is refused with `400`, nothing is stored, and `error` names the unknown keys and the accepted ones. A value out of range is refused with `400` too. The texts, exactly:

| Provider | Unknown key, for example `voice` on an OpenAI agent | A wrong value |
| --- | --- | --- |
| OpenAI | `voice_config has keys the openai voice does not accept: voice. Accepted keys: first_message, language.` | `first_message may have at most 4000 characters.`, `language must be a language code, for example en or en-US.` |
| ElevenLabs | `voice_config has keys the elevenlabs voice does not accept: ... Accepted keys: ...` (every field of the ElevenLabs table below) | `Invalid ElevenLabs voice config or unsupported setting.` |
| Google Gemini | `voice_config has keys the gemini voice does not accept: ... Accepted keys: model, voice, language, first_message, temperature, timeout_seconds.` | `Invalid Gemini voice config or unsupported setting.` |
| xAI Grok | `voice_config has keys the grok voice does not accept: ... Accepted keys: model, voice, language, first_message, reasoning_effort, vad_threshold, silence_duration_ms, prefix_padding_ms, speed, timeout_seconds.` | `Invalid Grok voice config or unsupported setting.` |

`voice_config` of an ElevenLabs agent:

| Field of `voice_config` | Meaning |
| --- | --- |
| `mode` | `delegate` (default) or `direct`. |
| `agent_id` | The id of the agent in ElevenLabs. Omit it on the first save: DotSIP creates the agent and stores the id. Send it back on later PATCHes. |
| `voice_id` | ElevenLabs voice id. Omitted uses the voice stored on the ElevenLabs agent. |
| `first_message` | The sentence said on answer. |
| `language` | Language code, for example `sk`. |
| `conversation_llm` | The model ElevenLabs uses to converse, for example `gpt-4o-mini` or `gemini-2.5-flash`. In direct mode this is the model that calls your tools. When set, DotSIP sends it with every call. Omitted keeps what the ElevenLabs agent has: an ElevenLabs agent that DotSIP creates (no `agent_id` given) is created with `gpt-4o-mini`. |
| `tts_model_id` | ElevenLabs speech model, for example `eleven_flash_v2_5`. |
| `speed`, `stability`, `similarity_boost` | Voice settings: speed 0.7 to 1.2, the others 0 to 1. |
| `region` | `default`, `us`, `eu`, `in`, `sg`. |

Create an ElevenLabs agent in direct mode with one tool:

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-light",
  "prompt": "You are the house assistant. You switch the lights on and off for callers. You never say a light was switched unless the switch says so.",
  "tools": ["switch_light"],
  "voice_provider": "elevenlabs",
  "voice_api_key": "sk_your-elevenlabs-key",
  "voice_config": {"mode": "direct", "voice_id": "XJ2fW4ybq7HouelYYGcL", "language": "en", "first_message": "Hello, how can I help?"}
}
```

The answer is `201` with the saved `item` (its `voice_config.agent_id` is now filled) and a report of what was done in ElevenLabs:

```json
{"ok": true, "item": {"id": "agent-light", "...": "..."},
 "voice_setup": {"ok": true, "mode": "direct", "agent_id": "agent_8001...", "tools": ["switch_light", "end_call"], "created": ["switch_light", "end_call"], "updated": [], "removed": [], "kept": []}}
```

`voice_setup.ok` false means the agent is saved in DotSIP but ElevenLabs was not set up; `voice_setup.error` says why. The HTTP status of the save is still `201` or `200`. In direct mode `voice_setup.tools` lists the tools the model at ElevenLabs has; `end_call` is always among them.

`live_model` is not in the request. It is the OpenAI live model, and only an OpenAI voice uses it.

Switch the mode: PATCH the whole `voice_config` with the other `mode`.

```http
PATCH /v1/agents/agent-light HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"voice_config": {"mode": "delegate", "agent_id": "agent_8001...", "voice_id": "XJ2fW4ybq7HouelYYGcL", "language": "en", "first_message": "Hello, how can I help?"}}
```

A PATCH that contains `voice_config`, `voice_api_key` or `tools` sets the ElevenLabs agent up again and returns `voice_setup`. A PATCH of the `prompt` needs no further step: DotSIP sends the prompt with every call, so the next call uses the changed prompt. `voice_provider` cannot be changed: a different value is `409`.

Run the set-up by itself after you changed the description or the parameters of a tool, `end_call` included. The tools of an ElevenLabs agent live in the ElevenLabs account, and this request brings them up to date:

```http
POST /v1/agents/agent-light/voice-setup HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

`200` with `voice_setup` when ElevenLabs is ready, `502` with `voice_setup.error` when it is not, `409` when the agent does not use ElevenLabs, `404` for an unknown agent. The answer lists what was changed, for example `"updated": ["end_call"]` after a new description of that tool.

## Google Gemini Live

One Google model hears the caller, speaks, and calls your tools itself. It is the cheapest of the providers and answers fast (measured on a call: the tool was called 0.35 s after the caller stopped speaking, the spoken answer started 0.6 to 1.3 s after the tool returned). The voices are Google's built-in ones; you cannot clone your own.

### What you need

A Google API key for Gemini:

1. Open `https://aistudio.google.com/` in the browser and sign in with a Google account.
2. Click **Get API key** (left menu), then **Create API key**.
3. Copy the key. Paid use needs billing switched on for the Google project the key belongs to; without it the free limits apply and a busy line will be refused by Google.

### Set up a Gemini agent in the admin, click by click

1. Open the DotSIP admin in the browser and sign in.
2. In the left menu click **Agents**.
3. Click the agent you want to change, or fill the form **New** at the top to create one.
4. **Voice provider**: choose `Google Gemini Live`.
5. **API key (empty keeps the stored one)**: paste the Google key. The field is empty when you come back later; an empty field keeps the stored key.
6. **First sentence said on answer**: for example `Good morning, how can I help you?`. The agent says exactly this when it picks up. Empty: the agent greets in its own words, as its prompt says.
7. **Language**: pick the language of the callers, for example `Slovak`. DotSIP sends it to Google as `sk-SK`. **Not set**: Gemini recognises the language by itself. Set it when callers speak one language; recognition is more reliable.
8. **Live model (from the Models page)**: leave `Default (gemini-3.8-live)`. Change it only when Google publishes a newer live model and you added it on the **Models** page.
9. **Voice**: pick a voice, for example `Kore` (female) or `Puck` (male). `Default (Kore)` is `Kore`.
10. **Tools**: tick the tools this agent may use. Hanging up (`end_call`) is always there.
11. **Prompt**: what the agent is, what it does for callers and what it must never invent: the short prompt of [agent-prompt.md](agent-prompt.md), the same as for every provider.
12. Click **Save**.

Nothing has to be set up at Google. There is no remote agent: DotSIP sends the prompt, the voice and the tools with every call. Call the number.

The form shows only the fields of the chosen provider; the ElevenLabs fields are hidden for a Gemini agent.

### The same through the integration API

| Field | Meaning |
| --- | --- |
| `voice_provider` | `gemini` |
| `voice_api_key` | The Google API key. Write-only, like the ElevenLabs key. |
| `voice_config` | Object, below. Every field is optional; `{}` is a working Gemini voice. A PATCH replaces the whole object. |

| Field of `voice_config` | Meaning |
| --- | --- |
| `model` | Live model name without `models/`. Default `gemini-3.8-live`. |
| `voice` | Google voice name. Default `Kore`. |
| `language` | BCP-47 code such as `sk-SK`. |
| `first_message` | The sentence said on answer. |
| `temperature` | 0 to 2. Omitted uses Google's default. |
| `timeout_seconds` | How long DotSIP waits for Google when the call starts. |

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-gemini",
  "prompt": "You are the house assistant. You switch the lights on and off for callers. You never say a light was switched unless the switch says so.",
  "tools": ["switch_light"],
  "voice_provider": "gemini",
  "voice_api_key": "your-google-api-key",
  "voice_config": {"voice": "Kore", "language": "en-US", "first_message": "Hello, how can I help?"}
}
```

`live_model` is not in the request. It is the OpenAI live model: a Gemini call does not use it and needs no OpenAI key, and the admin hides the field for a Gemini agent.

### What is different from the other providers

- **Tools are fixed when the call starts.** Gemini cannot receive new tools in the middle of a call. Keep the agent's **Tool delivery** on `All`. A tool result that switches the call to another agent (`agent` in the result) is refused on a Gemini call; route the caller to the right agent at the start instead.
- **Long calls.** Google ends a connection after some minutes. DotSIP opens a new one in the same moment and the model keeps what was said; the caller notices nothing. The log gets a line `gemini.resumed`.
- **One key per agent.** An agent stores one voice key, for its provider. Two Gemini agents may use two different Google keys.

## xAI Grok Voice

> Verified on real phone calls in English and Slovak with DotSIP 0.2.0.

One xAI model hears the caller, speaks, and calls your tools itself, like Gemini. DotSIP connects to xAI's realtime voice service (`wss://api.x.ai/v1/realtime`) for every call and sends the prompt, the voice, the language hint and the tools; nothing is set up at xAI. The voices are xAI's built-in ones.

### What you need

An xAI API key. Create it in the xAI console, `https://console.x.ai/`, for your team, and copy it. API use is billed to that team, with prepaid credits or an invoice; whether a Grok, SuperGrok or X Premium subscription includes API use is not stated by xAI, so do not count on it.

Price and limits are xAI's and can change; check xAI's current price list before you rely on them. At the time of writing xAI lists, for `grok-voice-3.0`:

| What | At the time of writing |
| --- | --- |
| Price | $0.08 per minute of a voice session, plus a small charge for text sent into the session. The whole duration of the session is billed, not only the time someone speaks |
| Longest session | 120 minutes. xAI then ends it; the log gets `grok.error` with `max_duration`, and the agent stops |
| Sessions at the same time | Set per xAI team by xAI's rate tier: 10 at the lowest tier |
| Where xAI runs it | The US region `us-east-1` |

### Set up a Grok agent in the admin, click by click

1. Open the DotSIP admin in the browser and sign in.
2. In the left menu click **Agents**.
3. Fill the form **New** at the top. (An existing agent keeps its provider; for Grok create a new agent.)
4. **Id**: for example `agent-grok`.
5. **Voice provider**: choose `xAI Grok Voice`. The form now shows only the fields Grok uses, and the hint "xAI Grok Voice: paste the xAI API key (console.x.ai), pick a voice and a language, press Save. Nothing else is needed."
6. **API key (empty keeps the stored one)**: paste the xAI key. The field is empty when you come back later; an empty field keeps the stored key.
7. **Live model (from the Models page)**: leave `Default (grok-voice-3.0)`. Change it only when xAI publishes a newer voice model and you added it on the **Models** page with the provider `xAI Grok`.
8. **Voice**: pick a voice from the list. `Default (eve)` is `eve`.
9. **Language**: pick the language of the callers, for example `English`, or leave **Not set** (below).
10. **First sentence said on answer**: for example `Good morning, how can I help you?`. Grok says exactly this when it picks up. Empty: Grok greets in its own words, as its prompt says.
11. **Tools**: tick the tools this agent may use. Hanging up (`end_call`) is always there; you do not tick it.
12. **Prompt**: what the agent is, what it does for callers and what it must never invent: the short prompt of [agent-prompt.md](agent-prompt.md), the same as for every provider.
13. **Advanced voice settings (JSON)**: leave empty. The settings it takes are in the table of the next section.
14. Click **Save**. The form then shows **API key of the voice provider is stored**.

Then name `agent-grok` in the answer of your route endpoint and call the number.

### Voices

The admin offers these xAI voices, all of them multilingual: `eve` (the default), `ara`, `rex`, `sal`, `leo`, `altair`, `atlas`, `aurora`, `carina`, `castor`, `celeste`, `cosmo`, `helios`, `helix`, `iris`, `kepler`, `liora`, `lumen`, `luna`, `lux`, `naksh`, `orion`, `perseus`, `rigel`, `sirius`, `ursa`, `zagan`, `zenith`. DotSIP always sends the voice; without it xAI would speak with another voice. Through the API `voice_config.voice` also takes another name (letters, digits, `_` and `-`), for example a custom voice of your xAI account; DotSIP passes it on and xAI decides. A custom voice has not been tested.

### Language

`language` is sent to xAI as a hint for recognising what the caller says, as a code such as `en` or `sk`. xAI lists these languages as supported: `en`, `ar-EG`, `ar-SA`, `ar-AE`, `bn`, `zh`, `fr`, `de`, `hi`, `id`, `it`, `ja`, `ko`, `pt-BR`, `pt-PT`, `ru`, `es-MX`, `es-ES`, `tr`, `vi`. **Slovak, Czech, Hungarian, Polish, Ukrainian and every other language outside that list are sent as a hint and are not guaranteed**: xAI says that it ignores a code it does not recognise, and that the model speaks further languages "with varying degrees of accuracy". In a test against the live xAI API Grok understood a Slovak sentence (with one wrong accent in the transcript) and answered in fluent Slovak. Test your language with a real call before you rely on it.

**Not set**: DotSIP sends no hint, and Grok recognises the spoken language by itself. The language the agent speaks follows the built-in prompt and the agent prompt, as with every provider (section The language of the call).

### The same through the integration API

| Field | Meaning |
| --- | --- |
| `voice_provider` | `grok` |
| `voice_api_key` | The xAI API key. Write-only, like the other voice keys. |
| `voice_config` | Object, below. Every field is optional; `{}` is a working Grok voice. A PATCH replaces the whole object. |

| Field of `voice_config` | Meaning | Default when omitted | Allowed |
| --- | --- | --- | --- |
| `model` | The xAI voice model | `grok-voice-3.0` | Letters, digits, `.`, `_`, `-`; at most 100 |
| `voice` | The xAI voice | `eve` | Letters, digits, `_`, `-`; at most 60 |
| `language` | The language hint, BCP-47 | None: Grok recognises the language | For example `en`, `en-US`, `sk` |
| `first_message` | The sentence said on answer, word for word | None: Grok greets as its prompt says | At most 4000 characters |
| `reasoning_effort` | How much the model thinks before it answers. `none` may answer sooner | xAI's default, `high` | `high` or `none` |
| `vad_threshold` | How loud a sound must be to count as the caller speaking. Higher: echo and noise less often interrupt the agent | xAI's default (0.85 when checked) | 0 to 1 |
| `silence_duration_ms` | How long the caller must be silent before Grok answers | xAI's default (500 when checked) | 200 to 3000 |
| `prefix_padding_ms` | How much sound before the detected speech is kept | xAI's default (333 when checked) | 0 to 1000 |
| `speed` | Speaking rate | xAI's default | 0.7 to 1.5 |
| `timeout_seconds` | How long DotSIP waits for xAI when the call starts | `10` | More than 0, at most 60 |

The admin form fills `model`, `voice`, `language` and `first_message`. The others go into **Advanced voice settings (JSON)**, for example `{"vad_threshold": 0.9}`.

Create a Grok agent with one tool:

```http
POST /v1/agents HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{
  "id": "agent-grok",
  "prompt": "You are the house assistant. You switch the lights on and off for callers. You never say a light was switched unless the switch says so.",
  "tools": ["switch_light"],
  "voice_provider": "grok",
  "voice_api_key": "your-xai-api-key",
  "voice_config": {"voice": "eve", "language": "en", "first_message": "Hello, how can I help?"}
}
```

The answer is `201` with the saved `item`, `"voice_provider": "grok"` and `"has_voice_api_key": true`. There is no `voice_setup`: nothing is prepared at xAI. `live_model` is not in the request; a Grok call needs no OpenAI key. `GET /v1/models?provider=grok` lists the Grok models of the **Models** page; a new installation has `grok-voice-3.0`.

### What is different from the other providers

- **DotSIP's Grok connection adds to the ending.** A note after all instructions that a thank-you after an answer is not the end and that at a goodbye Grok calls `end_call` without a word and says its one farewell after the confirmation; the dropping of a sentence Grok still says with `end_call` when none of it has been played yet; a short hold of `end_call` until a sentence partly played was heard to its end; and a refusal of `end_call` when the caller speaks meanwhile. All four are in [ending-a-call.md](ending-a-call.md), section xAI Grok.
- **One agent for the whole call.** A tool result that switches the call to another agent (`agent` in the result) is refused on a Grok call; route the caller to the right agent at the start instead. Keep **Tool delivery** on `All`; `Open` has not been tested with Grok.
- **Only your tools.** DotSIP gives Grok the tools of the agent and nothing else. xAI's own tools (web search, X search, file search, MCP) are never switched on.
- **The caller can interrupt.** When the caller talks over the agent, its sound stops at once and DotSIP tells xAI how much of the answer was heard. The log gets `grok.barge_in call_id=... truncated_ms=...`. The call history keeps the whole sentence of an interrupted answer, not only the part that was heard.
- **Transcripts in whole sentences.** Each turn of the agent is written to the history as one line.
- **One key per agent.** Two Grok agents may use two different xAI keys.

## OpenAI

Nothing to set up beyond the models under **Models**: the live model the agent speaks with (`live_model`) and the text model of its tool router, each with the OpenAI key. The call rings and drops when the key is missing.

`voice_config` of an OpenAI agent has two settings, both shared with the other providers:

- **First sentence said on answer** (`voice_config.first_message`): the agent greets with exactly this sentence. At most 4000 characters. Empty: the agent greets in its own words, from its prompt, and the wording can differ from call to call.
- **Language** (`voice_config.language`): a language code such as `en` or `en-US`. Empty: the installation's voice language (`voice_language` of `GET /v1/languages`). The prompt can still name another language.

```http
PATCH /v1/agents/agent-openai HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"voice_config": {"first_message": "Good morning, how can I help you?", "language": "en"}}
```

Any other key is refused with `400` and the text `voice_config has keys the openai voice does not accept: voice. Accepted keys: first_message, language.` (with the names you sent in place of `voice`). Nothing is stored.

In the admin: **Agents**, click the agent, fill **First sentence said on answer** and **Language**, **Save**.

Set the same first sentence on every agent that answers the same line. Then callers hear the same greeting whichever provider speaks.

## What every agent can do, with any provider

- **Greet with a fixed sentence.** `first_message` in `voice_config`, the field **First sentence said on answer** in the admin. The same field for OpenAI, ElevenLabs, Gemini and Grok.
- **Hang up.** `end_call` is offered on every call, whatever tools the agent has and whatever right the call has. The model calls it, DotSIP confirms it, the farewell is played and the call ends. A spoken goodbye alone does not end a call. The built-in prompts make the model call `end_call` when the caller is finished; the agent prompt needs no sentence for it: [ending-a-call.md](ending-a-call.md).
- **Tell the time and the date.** They are given to the agent at the start of the call.
- **Know the caller.** Your route can add text for this one call, including the last conversation; see [call-personalization.md](call-personalization.md).

## When something does not work

| What you hear or see | Reason and what to do |
| --- | --- |
| The line after **Save** says the agent could not be set up, `ElevenLabs answered 401` | The key is wrong or was deleted in ElevenLabs. Paste a valid key, **Save**. |
| ... `ElevenLabs answered 403` or the permission is named | The key may not write Agents. Create a key with the Agents permission. |
| The call is answered and nobody speaks | **First sentence said on answer** is empty: the agent waits for the caller. Fill it in. |
| The call is not answered by the agent at all | The ElevenLabs agent was changed by hand in the dashboard (a webhook tool, a knowledge base, a workflow). Remove that there, or clear **ElevenLabs agent ID** and **Save** to let DotSIP create a clean one. |
| The agent says it cannot do something it has a tool for | The tool is not ticked on the agent, or the caller's right does not include it. Tick it, **Save**, check the right on the tool. |
| The call rings and drops, the agent never speaks | The key of the provider is missing where the agent looks for it: OpenAI on the model, ElevenLabs, Google and xAI on the agent. See Where each key is stored. |
| The agent says goodbye and stays on the line | The model did not call `end_call`. A sentence of the prompt puts the farewell before the tool, a longer prompt is the one of the other arrangement, or the built-in prompts were rewritten. Remove the sentence or use the short prompt; restore the built-in prompts; for ElevenLabs run the set-up after a changed tool description. See [ending-a-call.md](ending-a-call.md). |
| The agent ends the call right after its first answer | The prompt puts a goodbye next to an answer. Remove that sentence. |
| Direct mode: the first call after a change starts late or fails once | The ElevenLabs agent was being updated during that call. Click **Save** on the agent after a change, wait for the `ready` line, then call. |
| The voice is fine but slow to answer | Delegate mode has two models. On a test call on 0.2.0 the first tool call in delegate mode came 4.1 seconds after the caller's question (the next ones 1.0 to 1.3 seconds), and the log line `latency.responses_delegate call_id=... ms=...` gives that first time: from the caller's last sentence to the first tool call of the call. From 0.2.1 the line is written once per call; 0.2.0 repeated the same number on every later tool call. Switch to direct, or choose a faster `conversation_llm`. |
| Gemini: the call is not answered by the agent, the log has `gemini.channel_failed at=start` | The key is wrong, billing is off, or the model name does not exist. `close_code` and `reason` on that log line are Google's own words. Paste a valid key, set **Live model** back to `Default`, **Save**. |
| Gemini: the agent answers in another language | Pick **Language** (for example `Slovak`) and say the language in the prompt. |
| Gemini: the agent does not know a tool you added during the call | Tools are fixed at the start of a Gemini call. The next call has it. |
| Grok: the call is not answered by the agent, the log has `grok.channel_failed at=start` | The key is wrong, the xAI team has no credit, or the model name does not exist. `close_code` and `reason` are xAI's own words; `detail=Grok refused the connection.` or `detail=Grok refused the session settings.` means xAI answered with an error, which a `grok.error` line before it names. Paste a valid key, set **Live model** back to `Default`, **Save**. |
| Grok: `grok.error call_id=... type=... code=... param=... message=...` in the log | xAI reported an error. Most errors leave the session open and the call goes on. `max_duration` or `timeout` ends the agent's session. |
| Grok: the log has `grok.channel_failed` with another `at=` during the call | The connection to xAI broke. The agent's session ends. |
| Grok: the agent stops in the middle of its own sentences, the log has many `grok.barge_in` lines while the caller was silent | Echo or noise on the line counts as the caller speaking. Raise `vad_threshold` in **Advanced voice settings (JSON)**, for example `{"vad_threshold": 0.9}`, **Save**, call again. |
| Grok: the caller said goodbye, the agent said something, the call goes on, the log has `grok.end_call_refused` | The caller spoke while the sentence Grok said with `end_call` was being played, or within 0.8 seconds after it, so DotSIP treated the call as not finished. The call ends when Grok calls `end_call` again; the caller can also hang up. |
| Grok: the agent answers in another language or mishears words | Pick **Language** and say the language in the prompt. For a language outside xAI's supported list, see Language above. |

For a detailed trace of one call, start DotSIP with the environment variable `DOTSIP_VOICE_TRACE=1`. The log then gets one line for every message from ElevenLabs, Gemini or Grok (what was heard, what was said, which tool was called); for Grok also a `grok.send type=...` line for every control message DotSIP sends. It contains no audio and no keys. Leave it off in normal operation.

These lines are always in the log of a Grok call, without the trace:

| Line | Meaning |
| --- | --- |
| `grok.session call_id=... model=grok-voice-3.0 voice=eve` | The session started. `model` is what xAI reports, `voice` what DotSIP sent |
| `grok.barge_in call_id=... truncated_ms=...` | The caller interrupted the agent; `truncated_ms` is how much of that answer was heard |
| `grok.end_call_refused call_id=... reason=caller_spoke` | `end_call` was refused because the caller spoke over the sentence Grok said with it, or within 0.8 seconds after it |
| `grok.end_call_speech_dropped call_id=... dropped_ms=...` | Grok said a sentence with `end_call` and none of it had been played yet: it was dropped and `end_call` passed on at once |
| `grok.error call_id=... type=... code=... param=... message=...` | An error reported by xAI |
| `grok.response_failed call_id=... code=...` | xAI ended one answer with the status failed |
| `grok.channel_failed at=... error=... close_code=... reason=... detail=...` | The connection to xAI failed; `at=start` when the call started |
