# Building a call center on DotSIP

Read this page before you build anything that has agents who phone customers. It is written for an AI agent helping a person who is not a telephony engineer. It says how a call center works, what the person will expect without saying it, and which requests make it happen. The exact fields and error codes are in [call-control.md](call-control.md), [integration-api.md](integration-api.md) and [route-decision.md](route-decision.md).

DotSIP carries the calls. Your program is the call center: it knows the agents, the campaigns and the numbers to call, and it tells DotSIP what to do one request at a time. DotSIP holds no campaign, no list of numbers and no agent states.

## The one idea everything rests on

An agent does not pick up a phone for every customer. In the morning the agent's phone is connected to DotSIP once, and that connection stays open all day. It sits in a **room**. Every customer the agent talks to is another call that your program puts into the same room.

Why it is done this way:

- The customer hears the agent the instant they answer. Nothing rings on the agent's side and nobody has to click "accept".
- The agent can hear the number ringing, a carrier announcement, or a voicemail greeting, and react.
- A supervisor can enter the same room to listen or to help.
- When the customer hangs up, the agent is already there for the next one.

A room needs no setup. It exists while a call is in it. Name it after the agent's id in your own database, for example `agent-17`. Two agents never share a room unless you want them to.

## Words the person will use

| They say | It means here |
| --- | --- |
| agent, operator | A person who talks to customers. One room each. |
| login, start of shift | The agent's phone gets connected and put into the agent's room. |
| softphone | The program on the agent's computer that is the phone (Zoiper, MicroSIP, a desk phone). It registers on DotSIP as an extension. |
| extension | A phone account on DotSIP: a number such as `101` and a password. See [api-client.md](api-client.md). |
| trunk, SIP account, line | The connection to the phone company or to a GSM gateway. Calls to the outside go through it. |
| GSM gateway | A box with SIM cards that turns SIP calls into mobile calls. To DotSIP it is one more SIP account. |
| campaign | A list of numbers to call for one purpose. It lives in your program. |
| lead, contact | One person to call. Put its id into the call's `variables`. |
| dial, originate | Start a call to a number. |
| disposition, call result | What the agent marks after the call: sale, not interested, call back. It lives in your program. |
| wrap-up | The time after a call when the agent types notes and is not given another call. Your program keeps that timer. |
| pause, break | The agent stays logged in but gets no calls. Your program's state. The room stays. |
| listen, monitor | A supervisor hears the conversation, nobody hears the supervisor. |
| whisper, coach | The supervisor speaks to the agent only. The customer does not hear it. |
| barge, join in | The supervisor speaks to both. |
| manual, preview dialing | The agent sees the contact, clicks, and hears the number ring. |
| progressive, power dialing | The program dials the next number by itself as soon as the agent is free. One number per free agent. |
| predictive dialing | The program dials more numbers than there are free agents, because many will not answer. Only answered calls reach an agent. |
| abandoned, dropped call | A customer answered and no agent was free. Regulated in many countries; keep it rare. |

## What DotSIP gives you and what you build

| DotSIP does | Your program does |
| --- | --- |
| Registers agents' phones. Connects to trunks and gateways. | Keeps agents, their passwords and who is on shift. |
| Places a call when asked. Reports ringing, answer, end, and why it ended. | Decides which number to call, when, and how many at once. |
| Keeps calls in rooms and mixes their audio. | Decides who goes into which room. |
| Plays a WAV to a call. Sends and receives key presses. | Decides what to play and what a key means. |
| Keeps your `variables` on a call and returns them in every event. | Stores results, notes, statistics, the campaign and the contact. |
| Turns what both sides say into text while they talk. | Shows it to the agent and asks a language model for hints. |

## Before the first call

1. A SIP account for the trunk or gateway, enabled for outgoing calls. [api-client.md](api-client.md), "SIP channel".
2. One extension per agent, with a password, so the softphone can register. [api-client.md](api-client.md), "Extension".
3. An API key with the scopes `calls:originate` and `calls:control`. [integration-api.md](integration-api.md).
4. Nothing more. Agents' phones, trunks and GSM gateways may be different SIP accounts. A room can hold calls from all of them.

Every example below sends `Authorization: Bearer <token>` and `Content-Type: application/json` to `https://<host>:<key port>`.

## Scenario 1: the agent starts the shift

The agent's phone must end up answered and in the room `agent-17`. There are two ways. Both need the agent's softphone registered on DotSIP as an extension, here `117`.

**DotSIP calls the agent's phone.** The agent clicks "Start" in your screen; you place a call to extension `117` and put it straight into the room. `to` is the extension's number, and DotSIP rings the phone registered under it.

```http
POST /v1/calls/originate

{ "to": "117", "extension": "117", "behavior": "none", "room": "agent-17",
  "answer_play": "logged-in.wav",
  "variables": { "agent": "17", "kind": "agent" } }
```

`201` `{ "ok": true, "call_id": "a1f0...", "room": "agent-17" }`. The phone rings, the agent answers. Remember that `call_id` as the agent's call. When `call.answered` arrives for it, mark the agent as ready.

`answer_play` is what an old exchange said as "agent logged in": the agent hears it the moment the phone is picked up and knows the shift has started. `logged-in.wav` is a file in the media folder, for example "Login successful, have a good working day." made once with a text-to-speech service. For a greeting with the agent's own name, make one file per agent (`logged-in-17.wav`) and send its name, or send `answer_play_url` with the address of a WAV your server has just made.

A second click on "Start" while the agent's phone already rings or is in the room is refused with `409` `already_calling`, and the answer names the call that exists. The phone never rings twice.

**The agent's phone dials in.** The agent dials a number you choose, for example `*17`. DotSIP asks your route URL what to do with that call and you answer with the `room` command:

```json
{ "format_version": 2, "commands": [ { "do": "room", "room": "agent-17" } ] }
```

Set the softphone to answer automatically or to redial when the connection drops, if it can. The agent's call is the one that must not be lost.

## Scenario 2: the agent dials one number and listens to it ring

This is manual or preview dialing. The agent clicks a number in your screen.

```http
POST /v1/calls/originate

{ "to": "0901234567", "sip_account": "trunk", "caller": "0902123456",
  "behavior": "none", "room": "agent-17",
  "variables": { "lead_id": "5521", "campaign": "spring", "agent": "17" } }
```

The agent hears a short tone, then the ringing, then the customer. You send nothing more. To use your own sound in place of the tone, add `"room_sound": "dialing.wav"`.

Start a ring timer in your program, 25 to 30 seconds. If no `call.answered` came by then, end the attempt:

```http
POST /v1/calls/c7e2.../hangup
```

The customer's phone stops ringing. The agent stays in the room.

With several GSM gateways, send them all, in the order you want them tried: `"sip_account": ["gsm1", "gsm2", "gsm3", "trunk"]`. A gateway with no free SIM is skipped and the answer says which one took the call. See [call-control.md](call-control.md#several-sip-accounts-tried-in-order).

If the agent may hang up before the customer answers, add `"cancel_when_room_empty": true` to the originate. When the agent's call ends while the customer still rings, DotSIP ends the customer's call too (`end_reason` `room_empty`). Without it the customer's phone rings on, and if they answer they hear an empty room; some call centers want exactly that, to put another agent in quickly, so it is off unless you ask.

## Scenario 3: the program dials, the agent only gets answered calls

This is progressive and predictive dialing. Do not put the call into a room when you dial it.

```http
POST /v1/calls/originate

{ "to": "0901234567", "sip_account": "trunk", "caller": "0902123456",
  "behavior": "none", "variables": { "lead_id": "5521", "campaign": "spring" } }
```

Read the event log. When `call.answered` arrives for that call, pick a free agent and join the customer to that agent's room:

```http
POST /v1/rooms/agent-17/join

{ "call_id": "c7e2...", "tone": true }
```

`tone` gives the agent a short signal that a customer is now on the line. Mark the agent busy in your program before you send the join, so that two answered calls are never given to one agent.

When a customer answers and no agent is free, play a short message and end the call. Do not leave the customer in silence.

```http
POST /v1/calls/c7e2.../play
{ "media": "sorry-busy.wav" }
```

Wait for `call.play_ended` for that call, then `POST /v1/calls/c7e2.../hangup`. Count these calls. If they are more than a few in a hundred answered calls, you are dialing too many numbers at once.

How many to dial at once: start with one number per free agent. Raise it only after you have measured, over the last few hundred calls, what share is answered. With half answered, two numbers per free agent is already too many once agents talk for long. Never dial for an agent who is in wrap-up or on a break.

## Scenario 4: the call was not answered. What now?

`call.ended` with `answered: false` carries `call.end_reason`. This table is the heart of a dialer. Offer it to the person as the default and let them change the times.

| `end_reason` | What happened | Call it again? |
| --- | --- | --- |
| `busy` | The line was engaged. | Yes, in about 15 minutes. |
| `no_answer` | It rang and nobody picked up, or the phone is off. | Yes, in a few hours, at another time of day. |
| `cancelled` | Your own ring timer or the agent ended it while it rang. | Treat as `no_answer`. |
| `rejected` | The person or the carrier declined the call. | Once more the next day, then stop. |
| `invalid_number` | The number does not exist. | Never. Mark the contact's number as wrong. |
| `no_free_channel` | Every line of the trunk or every SIM of the gateway is in use. | Yes, in a minute. It does not count as an attempt. Dial fewer at once. |
| `trunk_auth_failed` | The SIP account's name or password is wrong. | Stop the campaign and tell the administrator. Every call will fail. |
| `media_not_acceptable` | The two sides have no codec in common. | Stop and tell the administrator. |
| `network_failure` | The carrier had an error. | Yes, in a few minutes. Stop the campaign if it keeps happening. |
| `failed` | Something else. | Once more later. |

Set a limit of attempts per number, for example five, and per day, for example two. Keep the hours in which calling is allowed. Keep a list of numbers that must never be called and check it before every originate.

A call that was answered ends with `end_reason` `ended`, or `api_hangup` when your program ended it. `duration_s` is how long they talked. A call answered for two or three seconds was most likely a voicemail or a hang-up; many call centers count it as not reached.

## Scenario 5: the conversation ends

- **The customer hangs up.** `call.ended` arrives for the customer's call. The agent is still in the room. Start the wrap-up timer and show the result buttons.
- **The agent ends the call.** The agent clicks "Hang up" in your screen and you send `POST /v1/calls/{customer call_id}/hangup`. Never hang up the agent's own call for this.
- **The agent's phone drops.** `call.ended` arrives for the agent's call. The customer, if any, is alone in the room and hears nothing. Play them a message and hang up, or join another agent. Mark the agent as not ready and connect the agent's phone again as in Scenario 1.

## Scenario 6: the supervisor

The supervisor has a phone connected the same way as an agent, as its own call. To listen to agent 17:

```http
POST /v1/rooms/agent-17/join
{ "call_id": "<supervisor call_id>", "mode": "listen" }
```

To speak to the agent only, send the same request with `"mode": "whisper"` and `"coach": "<agent call_id>"`. To speak to both, `"mode": "talk"`. To leave, `POST /v1/rooms/agent-17/leave` with the supervisor's `call_id`. The supervisor's call stays up and can enter another agent's room next.

`GET /v1/rooms` shows every room and who is in it. That is the live picture for a supervisor screen: an agent's room with two calls in `talk` mode is an agent on a call.

## Scenario 7: hold, a second person, handing the customer over

**Hold.** Join the customer's call to the same room again with `"mode": "hold"`. The customer hears nothing from the room. Play them waiting music with `play`. To come back, join again with `"mode": "talk"` and send `play/stop`.

**A third person in the conversation.** Dial the third person into the same room, as in Scenario 2. A room holds as many calls as you put in it.

**Hand the customer to another agent.** Join the customer's call to the other agent's room: `POST /v1/rooms/agent-22/join`. The customer leaves the first room by that, and the first agent is free. To introduce the customer first, put the customer on hold, join agent 22's call to room `agent-17` so the two agents can talk, then move agent 22's call back to `agent-22` and join the customer there.

## Scenario 8: sounds

`POST /v1/calls/{call_id}/play` plays a WAV to one call. Only that call hears it.

Things people ask for: a tone or a spoken "customer on the line" for the agent, the notice that the call is recorded for the customer right after the answer, waiting music on hold, a goodbye message before a hang-up.

Files go into the folder `data/media/` next to the database. They must be WAV, one channel, 16-bit, 8000, 16000 or 24000 Hz. MP3 is not played; convert it once.

## Scenario 9: tell each side what is happening, then connect them

Two people are called one after the other, each hears a short message, and then they talk. The first is called through the trunk `trunk`, the second through the GSM gateway `gsm`. This is the full exchange, request by request. Wait for the named event before you send the next request.

**1. Call the first person.**

```http
POST /v1/calls/originate

{ "to": "0903123456", "sip_account": "trunk", "caller": "0902123456",
  "behavior": "none", "variables": { "side": "first" } }
```

`201` `{ "ok": true, "call_id": "A" }`

Wait for `call.answered` with `call_id` `A`. If `call.ended` comes instead, stop: the first person did not answer.

**2. Tell them what comes next.**

```http
POST /v1/calls/A/play

{ "media": "connecting-you.wav" }
```

`200` `{ "ok": true, "seconds": 2.4, "item": { ... } }`

Wait for `call.play_ended` with `call_id` `A` and `completed: true`.

**3. Put the first person in a room and call the second.**

```http
POST /v1/rooms/pair-5521/join

{ "call_id": "A" }
```

```http
POST /v1/calls/originate

{ "to": "0905123456", "sip_account": "gsm", "caller": "0902123456",
  "behavior": "none", "variables": { "side": "second" } }
```

`201` `{ "ok": true, "call_id": "B" }`

Wait for `call.answered` with `call_id` `B`. While it rings, the first person waits in silence; to give them music, send `POST /v1/calls/A/play` with a longer file now and `POST /v1/calls/A/play/stop` in step 5. If `call.ended` comes for `B`, play the first person a "could not reach" message and hang up `A`.

**4. Tell the second person.**

```http
POST /v1/calls/B/play

{ "media": "connecting-you-to-phone.wav" }
```

Wait for `call.play_ended` with `call_id` `B`.

**5. Connect them.**

```http
POST /v1/rooms/pair-5521/join

{ "call_id": "B" }
```

`200`, and `room.joined` for `B` follows. They hear each other from this moment. `A` is on the trunk and `B` on the gateway; nothing extra is needed for that.

**6. The end.** When either hangs up, `call.ended` arrives for that call. The other is alone in the room. End it too:

```http
POST /v1/calls/B/hangup
```

Give the room a name that is unique for this pair, such as the contact's id. Both calls leave it when they end and the name is free again.

Variations on the same six steps:

| Wanted | Change |
| --- | --- |
| The first person hears the second one's phone ring | In step 3 send originate with `"room": "pair-5521"` and skip step 5. Step 4 is then heard by both; leave it out or play it before step 3. |
| No message for the second person | Leave out step 4. |
| The second person presses 1 to accept | After step 4, wait for `call.dtmf` with `digit` `1` for `B` before step 5. Hang up `B` on any other key or after ten seconds. |
| Three people | Repeat steps 3 to 5 with a third call and the same room. |

## Scenario 10: a menu and a PIN

"To speak to Jozef press 1, for the office press 2." Then, for some choices, "Enter your four-digit code."

**1. Ask the menu question on an answered call `A`.**

```http
POST /v1/calls/A/gather

{ "media": "menu.wav", "max_digits": 1, "timeout_s": 6, "tag": "menu" }
```

Wait for `call.digits` with `call_id` `A` and `tag` `menu`.

| `digits` | Do |
| --- | --- |
| `"1"` | Go on to step 2, or connect at once as in Scenario 9, step 3. |
| `"2"` | The same for the office. |
| `""` with `reason` `timeout` | Ask once more. After the second silence, say goodbye and hang up. |
| anything else | Play "that is not a choice" and ask again. |

**2. Ask for the code.**

```http
POST /v1/calls/A/gather

{ "media": "enter-code.wav", "max_digits": 4, "end_key": "#", "timeout_s": 8,
  "during_prompt": false, "tag": "code" }
```

Wait for `call.digits` with `tag` `code`. With `reason` `max_digits` you have four digits. With `end_key` or `timeout` the caller stopped early; compare what you got or ask again. Check the code in your program. DotSIP only reports the keys.

Give a caller three tries at most, then end the call. Do not write codes into `variables` or into logs.

The same request serves an agent too: an agent who is in the room can be asked to press a key to accept a call, to mark a result, or to go on a break, without touching the computer.

## Scenario 11: the event loop

Everything above reacts to events. Keep one reader running for the whole life of your program.

```text
last = 0
forever:
    reply = GET /v1/events?after=<last>&wait=25
    if reply.lost:
        calls = GET /v1/calls        # what exists right now
        rooms = GET /v1/rooms
        rebuild your picture of agents and calls from these two
        last = reply.last_seq
        continue
    for event in reply.events:
        handle(event)
        last = event.seq
```

Use `variables` to know what an event is about. An event for a call with `"kind": "agent"` is about an agent's phone. One with a `lead_id` is about a customer. You never need to keep a table of which `call_id` was which contact.

`lost: true` means DotSIP restarted or your reader was away too long. All calls that were up during a DotSIP restart are gone. Mark every agent as not ready and connect them again.

Do the same when your own program restarts: read `GET /v1/calls` and `GET /v1/rooms` first. Calls that were up keep running while your program is down.

## Scenario 12: recording

One file per customer: add `"record": { "folder": "spring/2026-11-16", "name": "lead-5521" }` to the customer's originate. The file starts when the customer answers and ends when they hang up. Left channel the customer, right channel the agent. `recording.ended` brings the path; store it with the lead.

The whole shift like VICIdial: add `"room_record": { "folder": "agents/17", "name": "2026-11-16" }` to the agent's originate in Scenario 1.

Leave a card number out: `POST /v1/calls/{call_id}/record/pause`, then `/record/resume`. Silence is written in between.

MP3: the administrator sets ffmpeg as the command after a recording. DotSIP itself writes WAV.

Every detail, every path and every event: [call-recording.md](call-recording.md).

## Scenario 13: the agent sees the conversation as text and gets hints

The person asks for "AI that helps the agent", "live transcript", "prompts on the screen", "a silent assistant". DotSIP turns the speech of both sides into text while they talk; your program shows it and asks a language model what the agent should say next. Nothing is ever spoken into the call. Every field is in [call-transcription.md](call-transcription.md). When there is no shift and no dialer, only incoming calls that ring one softphone, take the recipe of that page instead: an incoming call connected to a softphone, both sides transcribed.

Before the first call a person saves the OpenAI key on the model `gpt-live-transcribe` (**Models**) and picks the language under **SIP settings → Live transcription**. Check `transcription_ready` in `GET /v1/settings`; while it is `false`, tell the person what is missing instead of failing later. The key of your event reader needs `recordings:read` beside `calls:control`, or the events arrive without their text.

**1. The shift starts.** The same request as in Scenario 1, with one more field:

```http
POST /v1/calls/originate

{ "to": "117", "extension": "117", "behavior": "none", "room": "agent-17",
  "variables": { "kind": "agent", "agent": "17" },
  "room_transcribe": { "language": "sk", "keywords": ["Premium", "DotSIP"] } }
```

`keywords` are the names the model should get right: your products, tariffs, the company. The room is now under a rule, and nothing is transcribed yet: the agent is alone. When the agent's phone dials in through a route instead, send `POST /v1/rooms/agent-17/transcribe` after `room.joined` arrives for the agent's call.

**2. A customer is connected**, by Scenario 2, 3 or an inbound call your program joins to the room. Put the contact on the customer's call: `"variables": { "lead_id": "5521" }`. You send nothing about transcription. `transcript.started` arrives for both calls.

**3. Every sentence is an event.**

```json
{ "seq": 1904, "type": "call.transcript", "call_id": "c7e2a1", "room": "agent-17",
  "utterance": 12, "final": true, "spoken_at": "2026-11-26T09:12:08.900Z",
  "speaker": "+421901234567", "text": "A koľko by to stálo mesačne?",
  "call": { "variables": { "lead_id": "5521" } } }
```

In the event loop of Scenario 11:

```text
on call.transcript:
    who  = "Agent" if event.call.variables.kind == "agent" else "Customer"
    talk = conversation of event.room                 # one list per agent's room
    add (who, event.text, event.spoken_at) to talk, keep talk sorted by spoken_at
    send talk to the browser of the agent of that room
    if who == "Customer":
        hint = ask your language model:
                   your instructions (tone, what may be promised, the price list)
                   what you know about lead event.call.variables.lead_id
                   the last 8 lines of talk
        send hint to the browser of the agent
on room.left for a call with lead_id:
    store talk with the lead, then empty it
```

Rules that make it work:

- Sort by `spoken_at`, not by arrival. A long sentence is ready later than the short answer to it.
- Ask the model only after the customer's sentence, and drop a hint that is still being made when the next sentence arrives. An agent cannot read three hints at once.
- Keep the prompt short and tell the model to answer with one line. The agent reads while talking.
- The model call is yours: your prompt, your model, your data. DotSIP is not asked and does not see it.

**4. The agent's page.** The browser does not talk to DotSIP. Your server pushes the lines and hints to it (your own WebSocket or server-sent events). When the page is opened in the middle of a call, fill it from `GET /v1/calls/{customer call_id}/transcript`: the customer's transcript holds both sides.

To show words as they are spoken, open the WebSocket with `&partials=1`; each `partial` replaces the line with the same `call_id` and `utterance` until the `call.transcript` event settles it. A reader of `GET /v1/events` gets finished sentences only, which is enough for hints.

**5. The customer leaves.** `transcript.ended` arrives, for the agent with `reason` `idle`: the rule waits for the next customer. With `history_transcripts` on, the conversation is also in `GET /v1/history/{customer call_id}`; give that text to a model once more for a summary of the call and store it with the lead.

**When no text comes.** `transcript.ended` with `reason` `failed` says why in `error`: `key_refused` (a wrong key on the model), `refused` (the provider's sentence is in `message`, usually an unknown language), `transcription_limit` (raise `transcription_max_streams`). Show it to whoever runs the system; do not retry in a loop. DotSIP tries again by itself with the next customer.

**A supervisor.** A supervisor who listens (Scenario 6) is not transcribed. A whisper is transcribed and appears only in the agent's transcript, never in the customer's.

**Ask the person:** must callers be told that the call is transcribed, and how long may the text be kept? The audio goes to the provider of the model.

## What to ask the person before you build

1. How many agents work at once, and how many calls at once does the trunk or gateway allow?
2. Do agents click each number (Scenario 2), or does the program dial for them (Scenario 3)? Many call centers want both, per campaign.
3. Which number should customers see as the caller? One per campaign?
4. What are the call results agents choose from, and which of them mean "call again"?
5. How many attempts per number, how far apart, and in which hours?
6. Is there a list of numbers that must never be called?
7. Must calls be recorded, and must the customer be told? One file per customer, the agent's whole shift, or both? WAV, or MP3 made by ffmpeg? Where must the files go?
8. Does a supervisor need to listen, whisper and join in?
9. What should the customer hear when they answer and no agent is free?
10. What do agents do when a customer calls back to the number they saw? That is an inbound call: it reaches your route URL, and the route can put it into a waiting room, play music, and your program joins it to a free agent.
11. Should agents see the conversation as text, with hints from a language model (Scenario 13)? In which language do customers speak, and may the audio be sent to the provider of the model?

## What is not there yet

Say so plainly when the person asks for one of these.

- Telling a person from an answering machine automatically.
- Phones of agents over TLS. A trunk can use UDP, TCP or TLS with encrypted audio (SRTP); phones registered on DotSIP itself use UDP, so an agent outside the office needs a VPN.
- Codecs other than G.711 (PCMA, PCMU).
- More than 1024 calls at once on one SIP account, or more than 1024 phones.
