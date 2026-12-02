# Route decision JSON

DotSIP does not contain a dialplan. Before a call is answered, and again after an API originate when a route is selected, it POSTs one JSON object to the route URL and runs the JSON object that comes back.

UTF-8 JSON. `Content-Type: application/json` for `http` and `https`. For `ws` and `wss`, one message out and one message back, then the connection closes. One call may receive at most ten plans. That count includes the first route reply and every waited callback that returns another plan. The next one is not sent. A call that is still ringing is rejected with reason `500`. A call that was already answered is hung up.

A timeout or a transport error uses the route row's failover. `failover_action` `answer` with `failover_agent` opens that agent. Empty failover, or `hangup`, ends the attempt. There is no second request. A non-object body or a plan that is not valid also ends the attempt. On a ringing inbound call that means the call is not answered. The same stored failover is used once when the voice session cannot open: `answer` starts the failover agent, and anything else rejects the still-ringing call. A second voice failure is not retried.

## Which route URL is used

| Situation | Route id |
| --- | --- |
| The caller is an extension and `dialed` is set, and that extension has an outbound route that exists | That extension's outbound route |
| Otherwise the SIP channel has an inbound route that exists | That SIP channel's inbound route |
| Otherwise | `route-tools` |
| API originate with an explicit `route` | That id, if it exists |
| API originate `behavior` `incoming` and no explicit route | SIP channel inbound route, else `route-tools` |
| API originate `behavior` `outbound` and no explicit route | The extension's outbound route. Missing route is an error and the call is not placed |
| API originate `behavior` `none` and no explicit route | No route POST. The answered call stays up |
| A callback leg, after the called party answers | The route id stored on the job. If that is empty, the same choice as an inbound call |

## Request DotSIP sends

| Field | Meaning |
| --- | --- |
| `format` | Always `dotsip.route`. |
| `format_version` | Integer `1`. |
| `direction` | `inbound` on a call that arrived, including when an extension dials out. Also `inbound` on an originate with `behavior` `incoming` or `none`. `outbound` only on an originate with `behavior` `outbound`. `callback` after a scheduled return call is answered. |
| `event` | `incoming` on the first inbound ask, `outgoing` on an outbound originate, `callback` on a return leg. `transfer_failed` when a transfer or dial found nobody. The answer to `transfer_failed` is the next plan. `announce_done` after an `announce` whose `then` is `ask`. `menu_input` after a `menu`, with `digits`. `agent_request` when the agent calls `escalate`, with `reason`. `ended` after the call is over. That reply is discarded. It carries `duration_s`, `end_reason`, and `history`. |
| `history` | List of earlier outcomes on this call. Empty on the first ask. A failed transfer appends `{ "action": "transfer", "phone", "status" }` before `transfer_failed` is sent. An announcement that asks again appends `{ "action": "announce", "status": "played" }` before `announce_done`. A menu appends `{ "action": "menu", "digits", "status" }` before `menu_input`. `escalate` appends `{ "action": "escalate", "status" }` before `agent_request`. |
| `call_id` | Stable id of this call. |
| `sip_account` | `{ "id", "name" }` or `null`. Today both strings are the SIP channel id. |
| `sip_phone` | On the first ask of a call: `{ "user": "101", "name": "Agent 101", "caller_id_name": "", "caller_id_number": "" }` when the caller is one of DotSIP's own phones (an agent dialing out from a softphone), `null` for a caller from a trunk. Use it, not the length of the number, to tell an agent's outbound call from a customer's call. Later asks (`transfer_failed`, `ended`) send `null`. |
| `dialed` | User part of what was dialed, or `null`. When an extension dials, this is the destination (`102` or the outside number), not the extension. On originate `incoming` it is the extension or the `caller` number. On originate `outbound` it is the destination number. |
| `route` | Id of the route that is being asked. |
| `caller.number` | Party treated as the caller, or `null`. On a trunk call this is the outside number. When an extension dials, this is the extension. On originate `incoming` this is the outside number. On originate `outbound` this is the extension or the `caller` number. |
| `caller.name` | On a real inbound call, the known display name, or `null`. DotSIP does not copy the number into the name. On a route POST after API originate, this is always `null`. |
| `caller.rights` | Always `null` on this request. The route response assigns the right for the call. |
| `caller.groups` | Array. Empty when the looked-up number is in no group. Each item is `{ "id", "label", "phones" }`. `phones` is the list of extension users in that group. On inbound the lookup is the caller number. On originate `outbound` the lookup is the extension. On `callback` the lookup is the number being called back. |

A `callback` request also sends `parent_call_id` (the call that scheduled the return) and `reason` `callback`. `dialed` and `caller.number` are that same number. `caller.name` is the stored display name, or `null`.

The reply uses the same actions as an inbound call. An `answer` that names a known agent opens that agent, including `rights`, `user`, `prompt`, and `recording`. `hangup` with `error` is an outage and the job is tried again. `hangup` without `error`, a body that is not a plan, or a plan with no known agent cancels the job. A missing route gives the job up. A plan that only plays or transfers, and does not name an agent, is cancelled. The tool URL is not called on this leg.

Inbound example:

```json
{
  "format": "dotsip.route",
  "format_version": 1,
  "direction": "inbound",
  "call_id": "c-7f3a",
  "sip_account": { "id": "trunk", "name": "trunk" },
  "sip_phone": null,
  "dialed": "101",
  "route": "route-tools",
  "caller": {
    "number": "+421901234567",
    "name": null,
    "rights": null,
    "groups": [
      {
        "id": "reception",
        "label": "Reception",
        "phones": ["101", "102"]
      }
    ]
  }
}
```

## Response the route returns

Two shapes are accepted. Unknown top-level fields other than `commands`, `action` / `do`, and the v1 extras below are ignored by the plan parser. `recording` is read separately. See [recording.md](recording.md).

`format_version` is an integer from 1 to 2. Omitted means 1. A response that contains `commands` is treated as version 2 even if the field says 1.

### Version 1, one action

`action` or `do` is required when `commands` is absent.

| `action` | What is built |
| --- | --- |
| `answer` | One `answer`. Then, if present, object `play`, object `gather`, and an `agent` command when string `agent` is non-empty. `rights`, `user`, and `prompt` on the same object are copied onto that agent command. |
| `transfer` | One `transfer` command. The same object supplies `phone` and the transfer fields. |
| `hangup` or `reject` | That one command. |
| Any other known command name | That one command. If the action is `play` and `gather` is also an object, a gather command is appended. |

`answer` does not imply an agent. An agent starts only when `agent` is set, or when a later command says `agent`.

```json
{
  "format_version": 1,
  "action": "answer",
  "agent": "agent-desk",
  "rights": "right-3",
  "user": "Peter",
  "prompt": "Address him by name."
}
```

### Version 2, a batch

`commands` is a list of 1 to 32 objects. Each object has `do` or `action`. The names are the same. Nesting through `digits`, `on_busy`, and `on_fail` may go two levels deep. Deeper than that is rejected. An empty list is rejected.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "play", "media": "hello.wav", "barge_in": false },
    { "do": "agent", "agent": "agent-desk", "rights": "right-3" }
  ]
}
```

Commands run in order until one of them closes the plan. `answer` picks up if the call is still ringing. `agent` also picks up, then ends the plan: commands after it do not run. `gather` pauses the plan until a digit key or a waited callback continues it. A batch that needs the call to stay up (`play`, `wait`, `gather`, `hook`, `dial`, `queue`, `record`, `agent`, `announce`, `menu`, `forward`, `place`) is not treated as a one-shot hangup. Which combinations actually run is in [combinations.md](combinations.md).

## Commands

Boolean fields accept JSON `true` / `false` and the strings `1`, `true`, `yes`, `on` and `0`, `false`, `no`, `off`. A bad `wait` string is a parse error. A missing `wait` means true.

### `answer`

No extra fields. Picks up the call.

### `reject`

| Field | Default | Meaning |
| --- | --- | --- |
| `reason` | empty | Sent with the rejection when `sip_code` is absent. If the call was already answered, this command hangs up instead. |
| `sip_code` | 480 | `404`, `480`, `486`, or `603`. Any other value rejects the plan. Used only while the call is still ringing. |

### `hangup`

| Field | Default | Meaning |
| --- | --- | --- |
| `reason` | empty | Used when the call was not answered yet and `sip_code` is absent. An answered call is hung up. |
| `sip_code` | 480 | `404`, `480`, `486`, or `603`, while the call is still ringing. Any other value rejects the plan. |
| `announce` | empty | A URL string, or an object with `audio_url` or `media`. DotSIP answers, plays that clip, then hangs up. |

### `announce`

Answers if the call is still ringing, plays one clip, then either hangs up or asks the route again.

| Field | Default | Meaning |
| --- | --- | --- |
| `audio_url` or `url` | empty | PCM16 WAV, same rules as `play`. |
| `media` | empty | File name, same rules as `play`. One of `audio_url` or `media` is required. |
| `then` | `hangup` | `hangup` ends the call after the clip. `ask` sends `event` `announce_done` and runs the next plan. |

A top-level `hangup` that includes `announce` is this command with `then` `hangup`.

### `menu`

Answers if the call is still ringing, plays a clip when one is given, then collects DTMF and asks the route with `event` `menu_input` and `digits`.

| Field | Default | Meaning |
| --- | --- | --- |
| `audio_url` or `url` | empty | PCM16 WAV, same rules as `play`. Optional. |
| `media` | empty | File name, same rules as `play`. Optional. |
| `text` | empty | Accepted only together with `audio_url` or `media`. Text alone rejects the plan. |
| `digits_max` | 1 | How many digits to collect before asking. At most 16. |
| `timeout_s` | 8 | Seconds to wait. A timeout still asks, with an empty `digits` when nothing arrived. |
| `terminator` | `#` | This digit ends collection and is not included. An empty string waits for `digits_max` or the timeout. |

A digit during the clip stops playback and counts, unless `barge_in` is false.

### `forward` and `place`

Answers if the call is still ringing, dials `number` through the SIP account `account`, and bridges the audio when that leg answers. `place` is the same step on an outbound call. Nobody answering asks the route again with `transfer_failed`.

| Field | Default | Meaning |
| --- | --- | --- |
| `account` | required | Id of an outgoing SIP account. |
| `number` | required | Digits, optional leading `+`. |
| `display` | empty | Name shown on the outbound leg. It becomes `"name" <account URI>`. A value that already starts with `sip:` is used as the From URI. Empty, when the caller is one of our extensions: that extension's caller ID is used. With a `caller_id_number` the From is `"<caller_id_name>" <sip:<caller_id_number>@<host of the account URI>>`; with only a `caller_id_name` it is `"<caller_id_name>" <account URI>`; with neither, the account URI. Whether the provider shows a number other than the account's own is the provider's decision. |
| `timeout_ms` | 20000 | How long the outbound leg may ring. |

### `play`

Needs `url` or `media`. Both may be set; a URL is how a remote file is named, `media` is a file name.

| Field | Default | Meaning |
| --- | --- | --- |
| `url` | empty | `http` or `https` URL of a PCM16 WAV. Max 512 characters. When both `url` and `media` are set, the URL is fetched and `media` is ignored. |
| `media` or `file` or `moh` | empty | File name ending in `.wav`. Letters, digits, `.`, `_`, and `-` only. No slashes, no `..`. Any other character rejects the whole plan. The file is `data/media/<name>` next to the database. |
| `barge_in` or `collect` | false | False waits until the WAV ends. True accepts DTMF during playback, stops it, and feeds those digits into the next `gather`. |

A file of any length is played whole. Until this release a file longer than about 0.6 s lost everything but its last 0.6 s when it was played by `play`, `announce`, `menu`, or as waiting audio in `queue` and `dial`.

WAV only. Not MP3. Mono PCM16 at 8000, 16000, or 24000 Hz, at most 8 MiB. A download waits at most 8 seconds. `https` checks the certificate. A missing file, a bad WAV, or a failed download skips this command and the plan continues.

### `wait`

| Field | Default | Range |
| --- | --- | --- |
| `ms` or `timeout_ms` | required | 1 to 60000 |

### `gather`

Needs `callback_url` (or `url`) or a `digits` map.

| Field | Default | Meaning |
| --- | --- | --- |
| `callback_url` or `url` | empty | `http` or `https`. Receives `dotsip.dtmf` when no digit key matches. |
| `digits` | none | Object. Each key is the word `timeout`, or a string whose characters are only `0-9`, `*`, and `#`. The key is the whole collected string (`12` is one key). Each value is a command list. |
| `max_digits` | 1 | 1 to 16. |
| `timeout_ms` | 8000 | 200 to 60000. |
| `finish_on` | `#` | One DTMF character, or empty to disable the finish key. |
| `wait` | true | False posts `dotsip.dtmf` and does not run a returned plan. |

`dotsip.dtmf`:

```json
{
  "format": "dotsip.dtmf",
  "format_version": 1,
  "call_id": "c-7f3a",
  "digits": "12",
  "timeout": false,
  "caller": { "number": "+421901234567" }
}
```

If `wait` is true and the body is a plan (`commands`, `action`, or `do`), that plan runs next.

### `hook`

Needs `url` or `callback_url`.

| Field | Default | Meaning |
| --- | --- | --- |
| `url` or `callback_url` | required | `http` or `https`. |
| `event` | `hook` | Copied into the payload. Max 128 characters. |
| `wait` | true | False posts and ignores the body. |

`dotsip.hook`:

```json
{
  "format": "dotsip.hook",
  "format_version": 1,
  "call_id": "c-7f3a",
  "event": "after-hours",
  "caller": { "number": "+421901234567" }
}
```

A waited 200 that is a plan is executed. Anything else is ignored and the batch continues.

### `agent`

| Field | Default | Meaning |
| --- | --- | --- |
| `agent` | empty | Agent id. Unknown id refuses the call before answer when this is the route result. |
| `rights` | empty | Right id for this call. This is the only place a route sets rights. |
| `user` | empty | Display name for the rest of the call. |
| `prompt` | empty | Appended to that agent's saved prompt for this call. The voice stays the agent's voice. This is how one caller is personalized. See [call-personalization.md](call-personalization.md). |

`agent` answers if the call is still ringing, then ends this plan. Commands written after it do not run. A later tool result may switch the agent. Rights do not change on that switch. See [tool-call.md](tool-call.md). An unknown agent id on this top-level list rejects the call before answer.

A call that `dial` connects to a phone is not in a room, so no room rule transcribes it. Whether its two calls can be transcribed with `POST /v1/calls/{call_id}/transcribe` has not been tested. For an incoming call connected to a phone with both sides transcribed, use `answer` and `room` with an originate to the phone: [call-transcription.md](call-transcription.md), section Recipe.

### `room`

Puts the call into a room and leaves it there with no agent. This is how an agent's phone enters its room for the shift, and how a supervisor's phone starts to listen. Rooms are described in [call-control.md](call-control.md).

| Field | Default | Meaning |
| --- | --- | --- |
| `room` | required | Room name: 1 to 64 characters from letters, digits, `.`, `_` and `-`. Any other name rejects the plan. |
| `mode` | `talk` | `talk`, `listen`, `whisper`, or `hold`. Any other value rejects the plan. |
| `coach` | with `whisper` | The `call_id` that hears this call. `whisper` without it rejects the plan. |
| `on_fail` | none | Command list when the call could not be put into the room. |

`room` answers if the call is still ringing. After it the call stays up until one side hangs up or a program moves or ends it over the API in [call-control.md](call-control.md). Commands written after `room` in the same list do run, for example a `play` of a short tone that tells the agent the login worked.

When the join fails and there is no `on_fail`, DotSIP hangs up, so a caller is never left in silence. The join fails when the room already holds calls of another SIP account, when the `coach` call is not in that room, or when the installed SIP helper has no rooms.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "room", "room": "agent-101" }
  ]
}
```

### `transfer`

| Field | Default | Meaning |
| --- | --- | --- |
| `phone` | empty | Extension to ring. |
| `timeout_ms` | 20000 | 200 to 120000. How long to wait for an answer. |
| `callback_url` | empty | Receives `dotsip.line` before the refer, and `dotsip.transfer-result` after a failure. |
| `wait` | true | False posts those events and does not run a returned plan. The refer still proceeds. |
| `on_busy` | none | Command list when the line is `busy` or `unavailable` and the callback did not take over. |
| `on_fail` | none | Command list after `no_answer` or `failed`, same condition. |

`dotsip.line` is sent first when `callback_url` is set:

```json
{
  "format": "dotsip.line",
  "format_version": 1,
  "call_id": "c-7f3a",
  "phone": "102",
  "status": "idle",
  "caller": { "number": "+421901234567" }
}
```

`status` is `idle`, `busy`, `unavailable`, or `unknown`. `ringing` and `in_use` are reported as `busy`.

If `wait` is true and the body is a plan, that plan runs and the refer is not sent. If status is `busy` or `unavailable` and there is no plan, `on_busy` runs and the call stays up. If the phone cannot be resolved, `on_fail` runs and there is no refer and no `dotsip.transfer-result`. After a refer, success (`answered` or `committed`) ends the plan. Failure posts `dotsip.transfer-result` with `status` `no_answer` or `failed`, then runs `on_fail` unless that callback returned a plan.

### `dial`

Needs at least one of `phones`, `group`, `phone`, or `number`.

| Field | Default | Meaning |
| --- | --- | --- |
| `phones` | empty | List of at most 8 extension users. A single string is accepted. |
| `phone` | empty | One more extension, added if not already listed. |
| `group` | empty | Group id. Its members are added, still capped at 8. |
| `number` | empty | External number, digits and `+` only, max 20. When set, the other targets are not used. The URI comes from the SIP channel transfer template. DotSIP does not dial it: it sends the caller's side a SIP REFER and that side calls the number. Use it only on a call from a trunk whose provider accepts REFER. When one of DotSIP's own extensions dials out (`sip_phone` is set), use `forward` instead; see [case-studies.md](case-studies.md). |
| `mode` | empty | `sequence` or `parallel`. Empty means sequence. |
| `url` or `media` | empty | Optional WAV while dialing, same rules as `play`. |
| `timeout_ms` | 20000 | 200 to 120000, per leg. |
| `callback_url` | empty | After a connected parallel dial, receives `dotsip.dial`. Sequence and an outside number do not post it when someone answers. On failure they post `dotsip.transfer-result` when this URL is set. |
| `on_fail` | none | Command list when nobody answers. |

`sequence` tries one idle extension at a time. `parallel` rings them together and keeps the first that answers. Only that parallel success posts `dotsip.dial`, with the same keys as `dotsip.line` and `status` `answered`. `phone` on that callback is the winning leg id, not the extension number. When every parallel target is busy or unavailable, `dotsip.transfer-result` has `status` `busy`.

### `queue`

Needs `group`, `phones`, or `phone`.

| Field | Default | Meaning |
| --- | --- | --- |
| `group`, `phones`, `phone` |  | Same membership rules as `dial`. |
| `timeout_ms` | 120000 | 1000 to 300000. |
| `url` or `media` | empty | Optional WAV loop while waiting. |
| `on_fail` | none | Command list when the wait ends with nobody idle. |
| `callback_url` | empty | When the wait ends with nobody idle, receives `dotsip.transfer-result` with `status` `timeout` before `on_fail`, unless a waited reply returned a plan. |

The wait ends after about 60 seconds. `timeout_ms` above 120000 does not extend that wait, unless `url` or `media` is set. With a WAV the wait can run longer. When the wait ends it runs `on_fail`. It does not transfer to the first extension. A tool-result `queue` does transfer to the first extension, and it cannot play a WAV. See [combinations.md](combinations.md).

### `record`

This is a timed capture inside a command batch, not the global call recording in [recording.md](recording.md).

| Field | Default | Meaning |
| --- | --- | --- |
| `timeout_ms` | 20000 | 1000 to 120000. |
| `finish_on` | `#` | DTMF that stops the capture. |
| `callback_url` | empty | Receives `dotsip.recording`. |
| `wait` | true | False ignores a returned plan. |

The file is a PCM16 WAV named from the call id, under `data/recordings`. `digits` are only the keys pressed before `finish_on` or before the timeout. The finish key itself is not included, so finish alone is `""`. The callback body is:

```json
{
  "format": "dotsip.recording",
  "format_version": 1,
  "call_id": "c-7f3a",
  "file": "c-7f3a.wav",
  "digits": "12",
  "caller": { "number": "+421901234567" }
}
```

## Combinations that parse

| Response | Result |
| --- | --- |
| `action` `answer` only | Pick up. No agent. |
| `action` `answer` plus `agent` | Pick up, then that agent, with optional `rights`, `user`, `prompt`. |
| `action` `answer` plus `play` and/or `gather` | Those commands run before the agent, in that order. |
| `action` `hangup` and no `commands` | Rejected at once. The `reason` field is ignored. `sip_code` `404`, `480`, `486`, or `603` is the SIP status. Anything else refuses the call. A missing code stays `route_hangup`. |
| `action` `reject` | Call is not kept. |
| `action` `transfer` and no `commands` | Blind refer. No line check, no `on_busy`, no `on_fail`, no callback. Unknown `phone` rejects the call. |
| `commands` list | Those commands, in order, max 32, until `agent` or a successful refer closes the plan. |
| `play` without `url` and without `media` | Rejected. |
| `gather` without URL and without `digits` | Rejected. |
| `hook` without URL | Rejected. |
| `dial` or `queue` with no targets | Rejected. |
| `wait` missing | Means true. |
| `wait` not a boolean and not `1`, `true`, `yes`, `on`, `0`, `false`, `no`, or `off` | Rejected. |
| Digit key that is not `timeout` and contains a character other than `0-9`, `*`, `#` | Rejected. The key `12` is allowed. |
| More than 32 commands, or digit maps nested deeper than 2 | Rejected. |

A plan returned from `gather`, `hook`, `transfer`, `dial`, or `record` is the same parser. `wait` false posts the event and drops the body.
