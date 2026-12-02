# Call control: live calls, rooms, and the event log

This page is for a program that steers calls while they run: a dialer, a switchboard, a supervisor screen. It uses the same port and API key as [integration-api.md](integration-api.md). Placing a call is still `POST /v1/calls/originate`. Deciding what an answered call does first is still the route in [route-decision.md](route-decision.md), and a route can still hand the call to an AI agent. Nothing on this page replaces either.

DotSIP does not decide anything here. It reports what happens to each call and carries out the commands it is sent.

## The three things

| Thing | What it is |
| --- | --- |
| Call | One side of a conversation: the customer on the trunk, an agent's phone, a call DotSIP placed. It has a `call_id`. |
| Room | A place where calls hear each other. Two calls in a room are an ordinary conversation. More are a conference. A room exists while it has a member. Nothing creates or deletes it. |
| Event | One thing that happened to a call or a room. Events are numbered from 1 in the order they happened. |

A call is in at most one room. Joining a second room leaves the first.

## How a call center uses it

1. The agent's phone calls in, or DotSIP calls the agent's phone. When that call is answered, put it in a room named after the agent, for example `agent-101`. The agent stays there for the whole shift. The route can do this by itself: answer `dotsip.route` with the `room` command from [route-decision.md](route-decision.md).
2. Place a call to a customer with `POST /v1/calls/originate`. Send `"behavior": "none"` so no route runs and the answered call simply stays up.
3. Read `GET /v1/events`. `call.ringing` says the number rings. `call.answered` says the customer picked up. `call.ended` with `answered: false` says why nobody did.
4. On `call.answered`, join the customer's call to `agent-101`. They hear each other at once. The agent's phone did not ring and nobody had to press anything.
5. When the customer hangs up, `call.ended` arrives and the agent is still in the room, ready for the next customer.
6. A supervisor's call joins the same room with `"mode": "listen"` to hear the conversation, or `"mode": "whisper"` to speak to the agent only.
7. To give the agent the conversation as text, with hints from a language model, put the room under a transcription rule: [call-transcription.md](call-transcription.md).

If the agent's own call ends, the customer stays in the room alone and hears nothing. Your program sees `call.ended` for the agent's call and decides: join another agent, play a message, or hang up.

Steps 2 to 4 are for a dialer that calls many numbers and gives an agent only the calls somebody answered. When one agent dials one number and wants to hear it ring, use the next section instead.

## Dial a number straight into a room

`POST /v1/calls/originate` accepts `room`. The new call enters that room the moment it is dialed, before anybody answers.

```json
{
  "to": "+421901234567",
  "sip_account": "trunk",
  "caller": "0902123456",
  "behavior": "none",
  "room": "agent-101",
  "variables": { "lead_id": "L-9" }
}
```

`201` returns `{ "ok": true, "call_id": "<id>", "room": "agent-101" }`.

What the agent already in `agent-101` hears, in order:

1. A short tone, about 0.2 s at 1 kHz. Dialing has started. To play your own sound here, add `"room_sound": "dialing.wav"` to the originate body. It names a file in the media folder under the same rules as `media` in `play`, and it replaces the tone.
2. The number ringing. When the carrier sends its own ringback or a recorded announcement before answer ("the number you have dialed..."), the agent hears exactly that. When the carrier sends no audio, DotSIP makes a ringback for the room: 425 Hz, one second on, four seconds off.
3. The customer, from the first word. No request is needed between the answer and the conversation.

What the customer hears: nothing from the room until the call is answered. From the answer on, everyone in the room who is in `talk` mode.

What your program does: nothing, for a call that is answered. It still reads `call.ringing`, `call.answered` and `call.ended` to record the outcome. When nobody answers, end the call with `POST /v1/calls/{call_id}/hangup` after your own ring time. DotSIP does not stop ringing by itself before the carrier gives up. The agent stays in the room either way.

When the agent hangs up while the customer still rings, the customer's phone rings on into an empty room. To have DotSIP end it instead, send `"cancel_when_room_empty": true` with this originate (see the table below).

| Rule | Detail |
| --- | --- |
| `room` | A room name: 1 to 64 characters from letters, digits, `.`, `_` and `-`. Anything else is `400` `invalid_room` and no call is placed. |
| Mode | The call joins in `talk` mode. A call that is not answered yet cannot join as `listen`, `whisper` or `hold`. |
| `behavior` | Send `none`. With a route, the route's plan runs after the answer while the call is already in the room. |
| SIP accounts | The new call may be on another SIP account than the calls already in the room, for example the agent on the trunk and the customer on a GSM gateway. |
| Empty room | The room does not have to hold anyone. The call then rings and is answered into an empty room, and whoever joins later hears the customer. |
| `cancel_when_room_empty` | `true`: while this call still rings, it is ended once no answered call is left in its room, for example the agent hung up first. `end_reason` is `room_empty`. Off by default: the call rings on. |
| `answer_play` | A file in the media folder, played to **this** call the moment it is answered, before anything else. Typical: the agent's phone hears "You are logged in, have a good day". Nothing plays while it rings. A wrong name does not stop the call; the answer carries `answer_play_error`. `answer_play_url` takes a URL to a WAV instead, for a prompt your application has just made for this agent. |
| `record`, `room_record` | Record this call (from its answer) or its room. `true` or `{ "folder": ..., "name": ... }`. See [call-recording.md](call-recording.md). |
| `allow_duplicate` | `true` allows a second call to a number that is already being called. See "Protection against calling twice". |
| `sip_account` as a list | Several trunks tried in order. See "Several SIP accounts, tried in order". |

When the call was placed but could not enter the room, DotSIP ends that call and answers with the reason and the `call_id`, for example `502` `{ "ok": false, "error": "room_tie_failed", "call_id": "<id>" }` or `502` `room_join_failed`. `call.ended` for that `call_id` follows in the event log.

An outbound call that is already ringing can also be joined later with `POST /v1/rooms/{room}/join`, in `talk` mode only. Add `"tone": true` to that body to play the short tone to the members already in the room. An inbound call must be answered before it can join any room.

## Several SIP accounts, tried in order

`sip_account` may be a list. DotSIP dials through the first; when that trunk fails, it dials the same number through the next, and so on. Typical: three GSM gateways, then the VoIP trunk.

```json
POST /v1/calls/originate
{ "to": "0905123456", "caller": "0902123456", "behavior": "none", "room": "agent-101",
  "sip_account": ["gsm1", "gsm2", "gsm3", "main"] }
```

| The trunk answers | What DotSIP does |
| --- | --- |
| `503`, no free channel or SIM | Next account. |
| `5xx`, a network or carrier failure | Next account. |
| `401`, `407`, wrong credentials | Next account. |
| Nothing at all, not even `100 Trying`, within `no_response_s` (default 4 s) | Cancels that attempt, next account. |
| `100 Trying`, then it rings or fails | Waits for it (up to 12 s); a failure from the list above still moves on. |
| Rings (`180`, `183`) or answers | Done: this account carries the call. |
| Busy (`486`), no answer, a wrong number, refused | Done: the number is the problem, another trunk would not help. `409` `call_failed`. |

The answer names the account that took the call and every attempt before it:

```json
{ "ok": true, "call_id": "c7e2...", "room": "agent-101", "sip_account": "gsm2",
  "trunk_attempts": [ { "sip_account": "gsm1", "end_reason": "no_free_channel", "sip_status": 503, "call_id": "..." } ] }
```

The call keeps `trunk_attempts` too (`GET /v1/calls/{id}`, every event), and `sip_account` on the call is the account it went out on. When every account failed: `503` `{ "error": "all_trunks_failed", "trunk_attempts": [...] }`.

| Field | Default | Meaning |
| --- | --- | --- |
| `sip_account` | | One id, or a list of up to 8 different ids. |
| `no_response_s` | `4` | Seconds a trunk may stay silent before the next one is tried. 1 to 30. |
| `failover_on` | `["no_free_channel", "network_failure", "trunk_auth_failed", "no_response"]` | The `end_reason` values that move on to the next account. Add `"unavailable"` if your gateway answers `480` when a SIM is out of order. |

Which SIM of a gateway carried the call is known only to the gateway; DotSIP knows the account (the gateway).

## Protection against calling twice

A double click, two screens, or a retry after a timeout must not ring one phone twice. Before it dials, DotSIP checks two things:

| Answer | When | What to do |
| --- | --- | --- |
| `409` `{ "error": "already_calling", "call_id": "<id>" }` | A call to the same `to` is being dialed or is still up. `call_id` is that call; it is `null` when the first request is still being placed (two requests at the same moment). | Nothing. Use the call that exists. |
| `409` `{ "error": "phone_busy" }` | `to` is one of DotSIP's own phones and that phone is on a call already, from any room, an incoming call, anything. A second call would put the first one on hold. | Wait until the phone is free. |
| `503` `{ "error": "capacity_exhausted" }` | Every call slot allowed in the settings is taken (admin, maximum concurrent calls). | Not a fault. Dial again later. Slow down if it repeats. |
| `409` `{ "error": "call_failed", "end_reason": ..., "sip_status": ..., "call_id": ... }` | The call was started but ended at once (the phone is not registered, the trunk refused). | Read `end_reason`, see `call.ended` below. |

To call the same number twice on purpose, for example a second line to the same office, send `"allow_duplicate": true`. Both checks are then skipped.

The numbers are compared without spaces: `"0905 123 456"` and `"0905123456"` are the same number.

## Scope and request limit

Every path on this page needs the scope `calls:control`. `POST /v1/calls/originate` still needs `calls:originate`.

These paths and originate share their own request allowance of 6000 requests per key per minute. It is separate from the 120 per minute that applies to the configuration paths. Over the limit the answer is `429` `{ "ok": false, "error": "rate" }`.

## Calls

`GET /v1/calls` lists every call that has not ended.

```json
{
  "ok": true,
  "last_seq": 41,
  "items": [
    {
      "call_id": "out-7f3a",
      "direction": "outbound",
      "state": "up",
      "caller": "0902123456",
      "dialed": "+421901234567",
      "sip_account": "trunk",
      "created_at": "2026-11-15T09:12:01.120Z",
      "answered_at": "2026-11-15T09:12:09.480Z",
      "ended_at": null,
      "sip_status": 183,
      "end_reason": null,
      "early_media": true,
      "room": "agent-101",
      "mode": "talk",
      "coach": null,
      "variables": { "lead_id": "L-9", "campaign": "orange" }
    }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `direction` | `inbound` when the call arrived. `outbound` when DotSIP placed it. |
| `state` | `ringing`: an inbound call not answered yet. `dialing`: an outbound call with no reply from the far end yet. `early`: the far end rings. `up`: answered. `ended`. |
| `sip_status` | The last SIP status of an outbound call: `180` or `183` while it rings, the final status when it failed. `null` when there is none. |
| `end_reason` | Filled when the call ends. See the table under `call.ended`. |
| `early_media` | True when the carrier sent audio before answer: a ringback tone or a recorded announcement. |
| `room`, `mode`, `coach` | The room the call is in and how. `null` outside a room. |
| `transcribe` | `{ "language", "model", "source" }` while what this call says is being transcribed, else `null`. See [call-transcription.md](call-transcription.md). |
| `variables` | Your own data on the call. |

`GET /v1/calls/{call_id}` returns `{ "ok": true, "item": { ... } }` for a live call and for one of the last 500 that ended. An unknown id is `404` `{ "ok": false, "error": "unknown_call" }`.

### Is a phone registered

`GET /v1/phones/{user}` tells whether one of DotSIP's own phones (an extension) is registered now and whether it is on a call. Scope `calls:control`.

```json
{ "ok": true, "user": "7001", "registered": true, "busy": false }
```

| Answer | When |
| --- | --- |
| `200`, `"registered": false` | No phone is registered as this `user` now, or no extension has this `user` |
| `400` `invalid_extension` | `user` is empty, longer than 64 characters, or has a character other than letters, digits, `.`, `_` and `-` |
| `501` `status_unsupported` | The installed SIP helper is older than this API |
| `502` `status_unavailable` | The SIP side did not answer within a second, for example while it restarts after a change of extensions or of the SIP settings ([integration-api.md](integration-api.md)). Ask again after a second |
| `503` `runtime` | The call engine is starting or stopped |

The WebSocket command `phone` with `user` answers the same. Ask it before you ring an operator's phone: an originate to a phone that is on a call is `409` `phone_busy`.

### Your own data on a call

`PATCH /v1/calls/{call_id}` with `{ "variables": { "lead_id": "L-9" } }` merges those names into the call. An empty string removes a name. Every later event about that call carries the variables, so your program does not have to remember which `call_id` was which lead.

`POST /v1/calls/originate` accepts the same `variables` object. The call has them from its first event.

A name is 1 to 64 characters from letters, digits, `.`, `_` and `-`. A value is a string, a number or a boolean, stored as a string of at most 256 characters. A call holds at most 32. An object or a list as a value is `400` `invalid_variable_value`.

### End a call

`POST /v1/calls/{call_id}/hangup` with an empty body.

An answered call is ended. An outbound call that still rings is cancelled at the far end, so the callee's phone stops ringing. A call that already ended is `409` `call_ended`.

### Send digits

`POST /v1/calls/{call_id}/dtmf` with `{ "digits": "12#" }`. Digits, `*` and `#`, at most 32. The call must be answered.

### Play a sound to a call

`POST /v1/calls/{call_id}/play` plays one WAV to one answered call. Only that call hears it. If the call is in a room, the room audio continues underneath, and the other members do not hear the sound.

```json
{ "media": "welcome.wav" }
```

| Field | Meaning |
| --- | --- |
| `media` | A file name in the media folder, `data/media/` next to the database. Letters, digits, `.`, `_` and `-`, ending in `.wav`. No folders. |
| `url` | Instead of `media`: an `http` or `https` address DotSIP downloads the WAV from, at most 8 MB. |

Send exactly one of the two. `200` returns `{ "ok": true, "seconds": 2.4, "item": { ... } }`, where `seconds` is the length of the sound. The answer comes when playing starts, not when it ends. `call.play_ended` in the event log says when it ended.

The file must be a WAV with one channel, 16-bit PCM, at 8000, 16000 or 24000 Hz. MP3 is not played. Convert it once, for example `ffmpeg -i in.mp3 -ac 1 -ar 16000 -c:a pcm_s16le out.wav`.

A second `play` on the same call stops the first and starts the new one. `POST /v1/calls/{call_id}/play/stop` with an empty body stops the sound; with nothing playing it still answers `200`. A sound stops by itself when the call ends.

There is no limit on length. Audio is handed to the SIP side just ahead of real time, so stopping it takes effect at once.

| Status | `error` | When |
| --- | --- | --- |
| `400` | `play_needs_media_or_url` | Neither or both were sent. |
| `400` | `invalid_media` | The name has another character, a folder, or does not end in `.wav`. |
| `400` | `media_missing` | No such file in the media folder. |
| `400` | `play_not_wav`, `play_wav_corrupt` | The file is not a readable WAV. |
| `400` | `play_not_mono` | More than one channel. |
| `400` | `play_not_pcm16` | Not 16-bit PCM. |
| `400` | `play_rate` | A sample rate other than 8000, 16000 or 24000 Hz. |
| `400` | `play_too_large` | Over 8 MB. |
| `400` | `play_url`, `play_unreachable`, `play_http_404` and other `play_http_` codes | The address is not allowed, did not answer, or answered with that HTTP status. |
| `409` | `call_not_answered` | The call is not answered yet. |

### Ask for key presses

`POST /v1/calls/{call_id}/gather` collects the keys the other side presses and reports them together in one event. Use it for a menu ("press 1 for sales"), a PIN, a customer number, a yes or no.

```json
{ "media": "enter-pin.wav", "max_digits": 6, "end_key": "#", "timeout_s": 8,
  "during_prompt": true, "tag": "pin" }
```

| Field | Default | Meaning |
| --- | --- | --- |
| `media` or `url` | none | A prompt to play first, same rules as in `play`. Without it collecting starts at once. |
| `max_digits` | `1` | Collecting ends when this many keys were pressed. 1 to 32. Use 1 for a menu, the PIN's length for a PIN. |
| `end_key` | `"#"` | `"#"`, `"*"`, or `""`. This key ends the entry and is not part of the result. With `""` there is no end key, and `#` and `*` are collected like digits. |
| `timeout_s` | `8` | Seconds of silence that end the entry: before the first key, and again after each key. 1 to 120. It does not run while the prompt plays. |
| `during_prompt` | `true` | `true`: a key pressed while the prompt plays counts, and the first one stops the prompt. `false`: the prompt always plays to its end, keys pressed during it are thrown away, and collecting starts when it ends. |
| `tag` | `""` | Your own label, returned in the result so you know which question was answered. Letters, digits, `.`, `_`, `-`. |

`200` returns `{ "ok": true, "seconds": 3.8, "item": { ... } }` at once; `seconds` is the prompt's length, `0` without one. The answer to the question comes later as the event `call.digits`:

```json
{ "seq": 57, "type": "call.digits", "call_id": "c7e2...", "digits": "785521",
  "reason": "end_key", "tag": "pin", "call": { "...": "..." } }
```

| `reason` | Meaning |
| --- | --- |
| `max_digits` | The entry reached `max_digits`. |
| `end_key` | The end key was pressed. `digits` may be shorter than `max_digits`, and may be empty. |
| `timeout` | Nothing more was pressed for `timeout_s`. `digits` holds what came before, possibly nothing. |
| `stopped` | `POST /v1/calls/{call_id}/gather/stop` ended it. |
| `replaced` | A new `gather` on the same call started before this one finished. |

When the call ends while keys are being collected, there is no `call.digits`, only `call.ended`.

Each key also arrives on its own as `call.dtmf`, whether or not a `gather` is running. Use `gather` when you want the whole entry, `call.dtmf` when you react to single keys yourself.

Choose `during_prompt` by what the prompt is. For a menu that regular callers know by heart, `true` lets them press without waiting. For a legal notice or a prompt whose last words matter, `false`.

A person needs time: allow at least 5 seconds for the first key and 3 to 4 between keys. Over a mobile network a key press reaches DotSIP about a quarter of a second after the finger.

`gather` on a call in a room works; the other members hear neither the prompt nor the tones' meaning, but they do hear the key tones the caller's phone sends as sound.

| Status | `error` | When |
| --- | --- | --- |
| `400` | `invalid_max_digits` | Not 1 to 32. |
| `400` | `invalid_end_key` | Not `#`, `*` or empty. |
| `400` | `invalid_timeout` | Not 1 to 120. |
| `400` | `invalid_tag` | The tag has another character. |
| `400` | `invalid_gather` | `max_digits` or `timeout_s` is not a number. |
| `400` | the `play` errors | The prompt cannot be played. Nothing is collected. |
| `409` | `call_not_answered` | The call is not answered yet. |

## Rooms

`POST /v1/rooms/{room}/join`

```json
{ "call_id": "out-7f3a", "mode": "talk" }
```

| Field | Required | Meaning |
| --- | --- | --- |
| `call_id` | yes | An answered call. An outbound call that still rings is also accepted, in `talk` mode only. |
| `mode` | no | `talk` (default), `listen`, `whisper`, or `hold`. |
| `coach` | with `whisper` | The `call_id` that hears this call. It must already be in the same room. |
| `tone` | no | `true` plays a short tone, about 0.2 s at 1 kHz, to the members already in the room. The call that joins does not hear it. Default `false`. |
| `sound` | no | A file name in the media folder, same rules as `media` in `play`. That WAV is played to every answered member already in the room, in place of the tone. The call that joins does not hear it. When the file cannot be played the join is refused with the `play` error and nothing changes. |

### Room names are yours

There is no list of rooms and nothing to create, reserve or free. A room exists from the moment its first call joins until its last call leaves. Use any name that is stable in your own data, for example `agent-` followed by the agent's id in your database. Two agents can never collide as long as their ids differ. The same name can be used again as soon as the room is empty.

A room holds as many calls as you join to it: two for a conversation, three for a consultation, more for a conference. Every member in `talk` mode is heard by all the others. The limit is the number of calls one SIP account can carry at once: 1024, or less when the setting *maximum concurrent calls* is lower. See [Limits](#limits).

| Mode | Hears the room | Is heard by |
| --- | --- | --- |
| `talk` | yes | everyone |
| `listen` | yes | nobody |
| `whisper` | yes | only the `coach` call |
| `hold` | no | nobody |

Joining the room a call is already in changes its mode. That is how a supervisor goes from `listen` to `whisper` to `talk`, and how a call is put on hold and taken back.

A call on `hold` hears silence from the room. Audio that DotSIP plays to that call, such as waiting music, is still heard: room audio and played audio are added together for every member.

`200` returns the call and the room:

```json
{
  "ok": true,
  "item": { "call_id": "out-7f3a", "room": "agent-101", "mode": "talk", "...": "..." },
  "room": {
    "room": "agent-101",
    "sip_account": "trunk",
    "members": [
      { "call_id": "in-22c1", "mode": "talk", "coach": null },
      { "call_id": "out-7f3a", "mode": "talk", "coach": null }
    ]
  }
}
```

`POST /v1/rooms/{room}/leave` with `{ "call_id": "out-7f3a" }` takes the call out. The call stays up and hears nothing until it is joined somewhere or ended. A call that is not in that room is `409` `not_in_room`.

`GET /v1/rooms` lists the rooms that have a member. `GET /v1/rooms/{room}` returns one, or `404` `unknown_room`.

A room name follows the same rule as a variable name: 1 to 64 characters from letters, digits, `.`, `_` and `-`.

### Calls from different SIP accounts in one room

Any calls can share a room: two calls on the same SIP account, a call on a trunk with a call on a GSM gateway, a phone registered on DotSIP with either, two such phones. You join them the same way and DotSIP works out the rest.

The room belongs to the SIP account of the first call that joined it. A call from another account is connected to it by an internal call between the two accounts on the same machine. You never see that internal call: it is not in `GET /v1/calls`, not in the room's members, and not in the event log. The room shows your call as a member like any other.

What changes for a call that joins from another account:

- The join takes a little longer, up to about 0.2 s, and can fail with `502` `room_tie_failed`. The call is then not in the room and still up.
- Its audio travels one more hop inside the machine. The added delay is about 40 ms.
- Each such call uses one extra call slot on both accounts while it is in the room.

`sip_account` in the room object is the account the room belongs to. When the room empties, the next call that joins decides again.

### Refusals

| Status | `error` | When |
| --- | --- | --- |
| `404` | `unknown_call` | No such call. |
| `409` | `call_ended` | The call ended. |
| `409` | `call_not_answered` | The call is not answered yet. |
| `400` | `invalid_room` | The room name breaks the rule above. |
| `400` | `invalid_mode` | `mode` is not one of the four. |
| `400` | `invalid_coach` | `whisper` without a `coach`, with an unknown one, or with the call itself. |
| `409` | `coach_not_in_room` | The `coach` call is not in this room. |
| `502` | `room_tie_failed` | The call is on another SIP account than the room and the internal connection between the two could not be made. Nothing changed. Try again; if it repeats, one of the accounts is not running. |
| `409` | `room_on_other_sip_account` | Only on an installation with a single SIP process that cannot connect accounts. |
| `501` | `rooms_unsupported` | The installed SIP helper is older than this API. |
| `502` | `room_join_failed`, `room_leave_failed` | The SIP process refused. Nothing changed. |

## Events

`GET /v1/events?after=41&wait=25&limit=200`

| Query | Default | Meaning |
| --- | --- | --- |
| `after` | `0` | Return events with `seq` greater than this. Send the `seq` of the last event you handled. |
| `wait` | `0` | When there is nothing new, wait up to this many seconds for the next event. At most 30. |
| `limit` | `200` | At most this many events in one answer. At most 500. |

```json
{
  "ok": true,
  "last_seq": 43,
  "lost": false,
  "events": [
    {
      "seq": 42,
      "at": "2026-11-15T09:12:09.480Z",
      "type": "call.answered",
      "call_id": "out-7f3a",
      "call": { "call_id": "out-7f3a", "state": "up", "variables": { "lead_id": "L-9" }, "...": "..." }
    },
    {
      "seq": 43,
      "at": "2026-11-15T09:12:09.910Z",
      "type": "room.joined",
      "call_id": "out-7f3a",
      "room": "agent-101",
      "call": { "call_id": "out-7f3a", "room": "agent-101", "mode": "talk", "...": "..." }
    }
  ]
}
```

Read in a loop: ask with `after` set to the last `seq` you handled and `wait=25`, handle what comes back, ask again. An empty `events` after the wait is normal. One reader that keeps this loop open sees every event within milliseconds.

`call` is the whole call as it was right after the event, in the same shape as `GET /v1/calls`.

DotSIP keeps the last 5000 events in memory. `lost` is `true` when events you have not read were already dropped, and also when your `after` is larger than `last_seq`, which means DotSIP restarted and counts from 1 again. On `lost`, read `GET /v1/calls` and `GET /v1/rooms` to learn the current state, then continue from the `last_seq` in that answer.

| `type` | When | Extra fields |
| --- | --- | --- |
| `call.incoming` | A call arrived and rings. | |
| `call.outgoing` | DotSIP started a call. | |
| `call.ringing` | The far end of an outbound call rings. `call.sip_status` is `180` or `183`. It comes a second time when early media starts. | |
| `call.answered` | The call was answered. | |
| `call.dtmf` | The other side pressed a key. | `digit` |
| `call.digits` | A `gather` finished. See "Ask for key presses". | `digits`, `reason`, `tag` |
| `call.variables` | `PATCH` changed the variables. | |
| `call.play_started` | A sound started to play to the call, by `play` or as a room join sound. | `media` |
| `call.play_ended` | That sound is over. `completed` is `true` when it played to its end, `false` when it was stopped or replaced. It does not come when the call itself ended first. | `media`, `completed` |
| `call.ended` | The call is over. | `answered`, `duration_s` |
| `call.final_status` | An outbound call was hung up by DotSIP while it rang, and the far end's final SIP status arrived afterwards. `call.sip_status` now holds it. | |
| `room.joined` | A call entered a room. | `room` |
| `room.changed` | A call changed its mode in the room it is in. | `room` |
| `room.left` | A call left a room, by command or because it ended. It comes before that call's `call.ended`. | `room` |
| `room.coach_gone` | The call a whisperer was coaching left the room. The whisperer is now heard by nobody. | `room` |
| `transcript.started`, `call.transcript`, `transcript.ended` | Live transcription: it began for a call, somebody finished a sentence, it stopped. See [call-transcription.md](call-transcription.md). | `transcribe`; `utterance`, `text`, `final`, `spoken_at`, `speaker`, `room`; `reason`, `error` |
| `recording.waiting`, `recording.started`, `recording.paused`, `recording.resumed`, `recording.ended`, `recording.failed` | A call or room recording changed. A room recording's events have `call_id` and `call` set to `null`. See [call-recording.md](call-recording.md). | `recording`, and on `recording.ended`: `reason`, `duration_s`, `size_bytes`, `complete`, `lost_frames` |

### `call.ended`

`answered` is true when the call was answered before it ended. `duration_s` is the time from answer to end, `0` when it was never answered.

`furthest` says how far the call got:

| `furthest` | Meaning |
| --- | --- |
| `answered` | Answered. |
| `early_media` | The carrier sent sound before answer: a ringback or an announcement. |
| `ringing` | `180`: the callee's phone rang. |
| `session_progress` | `183` and nothing more: no ringing, no sound. A GSM gateway that took the call but never dialed it (SIM out of credit or signal, a blocked number, a dead line). Tell the agent "the gateway did not dial", not "nobody answered". |
| `trying` | Only `100 Trying`. |
| `none` | Not even that. The trunk did not answer at all. |

`call.end_reason` says why. For an answered call it is `ended`, or `api_hangup` when your program ended it. For a call that was never answered it follows the final SIP status:

| `end_reason` | SIP status | What a dialer does with it |
| --- | --- | --- |
| `busy` | 486, 600 | Try again soon. |
| `no_answer` | 408, 480, or no status at all | Try again later. |
| `invalid_number` | 404, 410, 484, 604 | Stop calling this number. |
| `rejected` | 403, 603, 607 | The callee or the carrier refused. |
| `cancelled` | 487, or the call still rang when DotSIP gave up | Your own ring timeout or hangup. |
| `trunk_auth_failed` | 401, 407 | The SIP account's credentials are wrong. Not the number's fault. |
| `media_not_acceptable` | 415, 488 | No common codec. |
| `no_free_channel` | 503 | Every channel of the trunk or every SIM of the GSM gateway is in use. The number is fine. Wait and dial it again; do not count it as an attempt against the number. Slow down if it repeats. |
| `network_failure` | 500, 501, 502, 504 and above | The carrier failed. Not the number's fault. |
| `room_empty` | | The call rang into a room and the last answered call left it, with `cancel_when_room_empty` set. |
| `failed` | anything else | |

## What the SIP side does for a dialer

These need no request. They are how DotSIP behaves on the wire.

- An outbound `INVITE` with no reply is sent again after 0.5 s, 1 s, 2 s, then every 4 s, and given up after about 32 s. A lost packet no longer loses the call.
- Hanging up an outbound call that still rings sends `CANCEL`. If the callee answers in that same instant, DotSIP acknowledges the answer and ends the call with `BYE`. No call is left ringing or connected with nobody on it.
- A `183` with audio before answer is received. `early_media` on the call says so. Until the call is answered DotSIP sends silence to the address the carrier named, so that the carrier's ringback or announcement can come back through a NAT. Nothing DotSIP was asked to play is sent before answer.
- Inside a running call DotSIP accepts `re-INVITE` and `UPDATE`: hold and resume from a phone, a carrier's session refresh, and media moved to another address. The call continues. An offer with no usable codec is answered `488` and changes nothing.
- DTMF arrives as RTP telephone-events and as SIP `INFO` with `application/dtmf-relay`. Both produce `call.dtmf`.
- A SIP account may use TLS toward its provider, and encrypted audio (SRTP, `AES_CM_128_HMAC_SHA1_80` or `_32`, keys in the SDP). With `srtp` `required` a provider call without encryption is refused with `488`; an answered call whose answer has no encryption is ended at once with `BYE`. Rooms, recording, prompts and key presses work the same on encrypted calls. See the SIP account fields in [integration-api.md](integration-api.md).
- When a phone or a carrier restarts its audio stream with a new identifier, for example after hold, the new stream is accepted once the old one has been silent for half a second.
- A phone that writes a wrong address into its SDP still has two-way audio. Zoiper with STUN turned on, a phone behind NAT or a VPN tunnel names its router's public address; DotSIP sends the call's audio back to where the phone's audio really comes from. It takes that address only from the machine the call's SIP came from, so nobody else on the network can take a call's audio over. Admin, **SIP settings**, *Network and NAT*; on by default. Asterisk calls this `nat=yes`.
- A phone on the server itself registers through `127.0.0.1` but sends its `ACK` and `BYE` to the server's LAN address. DotSIP counts both addresses as one machine, so that phone's hang-up is seen at once. Same place in the settings; on by default.
- Prompts (`play`, `answer_play`, the room sound) are played by the SIP process from the file. 300 calls hearing a prompt at once cost the program one command each, not 50 audio messages a second.

## After a restart or a crash

| What | What happens |
| --- | --- |
| Phones registered on DotSIP | They stay registered. DotSIP keeps the registrations in `data\phone-bindings-<port>.txt` and reads them back when it starts. A phone does not have to log in again. Changing a phone in the admin or through the API does not log the other phones out either, also when the change restarts the SIP side ([integration-api.md](integration-api.md), section What a change of extensions or SIP settings does). |
| Calls that were up | They are over: DotSIP does not take a running conversation over a restart. Each phone and each carrier still gets a `BYE`, also after a crash: DotSIP keeps the answered calls in `data\open-calls-<port>.txt` and ends them when it starts again. No phone is left with a call nobody is on. |
| The event log | Starts again at 1. A reader whose `after` is larger than `last_seq` gets `lost: true`: read `GET /v1/calls` and `GET /v1/rooms` again. The same happens when a change of extensions or of the SIP settings restarts the SIP side, without a restart of the program. |
| Recordings | Closed properly on a normal stop. After a crash a file plays up to its last second. |

## Limits

| What | Limit |
| --- | --- |
| Calls at the same time, per SIP account | 1024 in the SIP process. The setting *maximum concurrent calls* sets the real number, at most 1024. |
| Phones registered on DotSIP | 1024 |
| Recordings at the same time | about 1080 (two per call, plus rooms) |
| Measured on the development machine (16 logical processors) | 300 calls in rooms, each recorded and hearing a prompt: no gap over 40 ms, no lost packet. The media work for 1024 calls takes 14 ms of each 20 ms tick. |
| One-processor server | Works. The send work spreads over the processors there are; with one it runs in one thread. |

## WebSocket

`ws://127.0.0.1:19555/v1/ws?token=<API key>` (or `wss://` on a TLS listener). One connection carries commands, their answers and every event. The key needs the scope `calls:control`; `originate` also needs `calls:originate`.

After the connection opens DotSIP sends:

```json
{ "hello": { "last_seq": 1820, "after": 1820 } }
```

Add `&after=<seq>` to the URL to receive the events after that number first, for example after a reconnect. Without it you get only new events.

A command is one JSON object with `do`. Add `id` and the answer repeats it:

```json
→ { "id": 7, "do": "originate", "to": "101", "extension": "101", "behavior": "none", "room": "agent-101" }
← { "id": 7, "ok": true, "call_id": "aea39807...", "room": "agent-101", "status": 201 }
```

A refused command answers `{ "id": 7, "ok": false, "error": "already_calling", "status": 409 }`. `status` is the HTTP status the same request would have had.

Events arrive on their own, in order: `{ "event": { "seq": 1821, "type": "call.answered", ... } }`, the same objects as `GET /v1/events`. When the reader fell behind or DotSIP restarted: `{ "lost": true, "last_seq": 12 }`; send `calls` and `rooms` and continue.

| `do` | Fields | Same as |
| --- | --- | --- |
| `originate` | the originate body | `POST /v1/calls/originate` |
| `calls`, `rooms` | | `GET /v1/calls`, `GET /v1/rooms` |
| `call` | `call_id` | `GET /v1/calls/{call_id}` |
| `phone` | `user` | `GET /v1/phones/{user}`: is the phone registered, is it busy (section Is a phone registered) |
| `hangup`, `dtmf` (`digits`), `variables` (`variables`) | `call_id` | the call paths |
| `play` (`media` or `url`), `play_stop` | `call_id` | |
| `gather`, `gather_stop` | `call_id` and the gather fields | |
| `join` (`room`, `mode`, `coach`, `tone`, `sound`), `leave` | `call_id` | `POST /v1/rooms/{room}/join`, `/leave` |
| `record`, `record_stop`, `record_pause`, `record_resume`, `room_record`, `room_record_stop`, `recordings` | see [call-recording.md](call-recording.md) | |
| `transcribe`, `room_transcribe`, `transcript` | see [call-transcription.md](call-transcription.md) | |
| `ping` | | answers `{ "ok": true }` |

The connection closes with code `4401` when the key is wrong or lacks `calls:control`, and `4503` while DotSIP's call engine is starting. Connect again after a second.

A browser page must not hold the full API key in production. Give the agent's page a key of its own with only `calls:control`, from your server, or let your server hold the connection and forward what the page needs.
