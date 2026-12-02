# Combinations

One route reply, one tool reply, and one originate body can each carry several fields at once. This page is what those fields do together. Field lists stay in [route-decision.md](route-decision.md), [tool-call.md](tool-call.md), [integration-api.md](integration-api.md), and [recording.md](recording.md).

A fresh database already has `right-1` through `right-5` (`right-1` is the default), route `route-tools`, router `tool-router-builtin`, and group `all`. Group `all` has no members until you insert them. The seeded placeholder tools `list_phones`, `get_phone`, `search_contacts` and `prepare_transfer` are linked only to `right-5` and point at `http://127.0.0.1:9099/tool`, where nothing listens; do not put them on an agent. The seeded tool `end_call` is built in: it is offered on every call, whatever the agent lists and whatever right the call has, and DotSIP confirms it itself ([ending-a-call.md](ending-a-call.md)).

The OpenAI key is not a SQL column you fill. It is stored on the model: `PATCH /v1/models/{id}` with `api_key`, or in the admin. A call whose live model has no key never opens the voice session. The integration API cannot create an API key.

## What may sit on one route reply

`commands` (or v1 `action`) and `recording` are independent. A recording object does not change which commands run. See [recording.md](recording.md).

Put telephony in `commands`. A top-level `action` of `transfer` with no `commands` array refers at once. It does not check the line, does not post `dotsip.line`, and does not run `on_busy`, `on_fail`, or `callback_url`. If `phone` does not resolve, the call is rejected. A top-level `do` of `transfer` with no `commands` array does not take that shortcut. It runs as a normal transfer. A top-level `action` of `hangup` with no `commands` array rejects and ignores `reason`. `sip_code` `404`, `480`, `486`, or `603` is sent as the SIP status. A missing code stays `route_hangup`. A top-level `do` of `hangup` with no `commands` array is a normal hangup command and may use `reason`. Use a `commands` list when you need those fields.

`agent` answers the call if it is still ringing, starts the voice session, and ends the plan. Commands after `agent` in the same list never run. A second `agent` in that list never starts. Switch later with `agent` on a tool result.

`gather` pauses the list. Commands after it run only when a digit branch or a waited callback plan finishes, and only if that branch did not close the call. No matching key and no callback leaves the call up and drops the rest of the list. Put `agent` inside the digit branch or inside the plan the callback returns.

`play` with `barge_in` true stops on the first DTMF and feeds those digits into the next `gather`. A missing or bad WAV is skipped. The next command still runs.

`transfer` and `dial` close the plan when the refer succeeds (`answered` or `committed`). `on_busy` and `on_fail` run only on the matching failure, and they are the same command lists as a route plan, including `agent`. `queue` does not close the plan until a transfer inside it succeeds.

`hook`, `gather`, `transfer`, `dial`, and `record` post their callback with a 5000 ms timeout. That is not `call_routes.timeout_ms`. `wait` false posts and continues. `wait` true runs a returned plan before the rest of the list.

## Digit maps

The key is the whole string collected so far, not a menu of single characters. Every character must be `0-9`, `*`, or `#`. The word `timeout` is the other key. `max_digits` is 1 to 16. `finish_on` stops collection and is not part of the key.

| What the caller did | Key that is looked up |
| --- | --- |
| Reached `max_digits` | The digits, for example `12` when `max_digits` is 2 |
| Pressed `finish_on` | Digits collected before that key. `#` with no digits matches nothing |
| Waited out `timeout_ms` | The word `timeout`, not the partial digits |

Partial digits are in the `dotsip.dtmf` body when no key matched. A key `1` does not match the digits `12`.

```json
{
  "do": "gather",
  "max_digits": 2,
  "finish_on": "#",
  "timeout_ms": 8000,
  "digits": {
    "10": [{ "do": "transfer", "phone": "200" }],
    "timeout": [{ "do": "agent", "agent": "agent-desk", "rights": "right-1" }]
  }
}
```

Nesting through `digits`, `on_busy`, and `on_fail` stops at two levels. An unknown agent id on the top-level list rejects the call before answer, even when `play` would have run first. An unknown agent id only inside a digit branch or `on_busy` is not checked up front.

## Queue and dial

Both the route `queue` and the tool `queue` stop after about 60 seconds. `timeout_ms` of 120000 therefore waits about 60 seconds, not 120. A longer value does not extend that wait. A route `queue` that sets `url` or `media` can run longer than 60 seconds, because that WAV is played during the wait. After the wait:

| Kind | When nobody was idle |
| --- | --- |
| Route `queue` | Runs `on_fail`. Does not transfer. |
| Tool `queue` | Transfers to the first extension anyway. No `on_fail`. |

Route `dial` has no `on_busy`. `mode` `sequence` skips `busy` and `unavailable`, does not play the WAV, and runs `on_fail` with status `no_answer` when nobody is connected. `parallel` rings the idle targets together, plays the WAV once at the start, and if they cannot be rung together they are tried one after another. If every target is `busy` or `unavailable`, `on_fail` runs with status `busy`. `number` is an outside number; `phones`, `phone`, and `group` are ignored when `number` is set. At most 8 targets. Group members are read from `phone_group_members` in `phone_id` order and appended after `phones` and `phone`. Group `all` is only the members you inserted.

`phone` on a transfer or dial is resolved in this order: `extension_profile.number` when a row matches `slug` or `phone_id`, otherwise `phones.user`, otherwise the digits in the string (max 20). Do not insert `extension_profile`. A value with no digits and no phone row does not transfer. On a normal transfer command, `on_fail` runs instead. A SIP URI does not transfer.

Line `unknown` still transfers. `busy` and `unavailable` do not. Ringing counts as `busy`.

## What may sit on one tool reply

`ok` true is required before `do` runs. These fields may all be present together:

| Field | Effect on that same reply |
| --- | --- |
| `result` | Spoken facts. The model reads them. |
| `prompt` | Appended to the live instructions when `agent` is empty or names an agent that exists. Not appended when `agent` names an unknown id. The text still sits in the JSON the model reads. |
| `agent` | Switches agent when that id exists. Rights stay. The saved prompt of the new agent, plus `prompt` on this object, is appended. An unknown id does not switch and does not append `prompt`. The current agent continues, and `do` still runs. The open voice session does not receive a new tool schema either way. After a real switch, the next tool call uses the new list. |
| `do` | One of `transfer`, `queue`, or `callback`. `transfer` waits until the spoken sentence goes quiet, then refers. The agent's farewell cap is the latest it keeps waiting for more words; audio already produced still plays. If the model stays silent, the refer goes ahead after about two seconds. `queue` starts waiting at once and applies that same pause only before the refer. `callback` is scheduled at once. |

`rights` is ignored. `action` is another name for `do` and is removed. `to` and `extension` are removed and are not the target. The target is `phone`. Also removed before the model sees the body: `phones`, `group`, `delay_seconds`, `timeout_ms`.

Route-only fields do nothing on a tool reply and stay visible to the model if you leave them in: `on_busy`, `on_fail`, `callback_url`, `media`, `url`, `mode`, `digits`. Do not send them here.

`end_call` with `ok` true hangs up only when `agent` is absent or empty. A `do` on that same body does not move the call. When `agent` is non-empty, the hangup does not run and `do` may still run. Use `callback` on a normal tool, then let the call end with `end_call` and no `agent`.

A tool result larger than 32768 bytes is truncated before the model sees it. A background tool (`x-dotsip-wait` false) is shortened to 2000 characters in the later instruction. The same locator check walks nested objects and lists on the waiting result and on that background text. These keys, or a string value that starts with `sip:`, `sips:`, or `tel:`, are refused. The model gets a rejected result instead, and `do` on that same reply does not run: `extension`, `klapka`, `sip_uri`, `target_uri`, `refer_uri`, `uri`, `extension_status_resource`, `phone_e164`, `e164`, `dest_uri`.

An empty `rights` on the route uses the right whose `is_default` is 1. A rights id that does not exist does not fall back to that default. The call then has none of your tools. `end_call` is still offered.

## Originate together with a route

`POST /v1/calls/originate` may set `behavior`, `route`, and `recording` on one body. `behavior` chooses the direction and the default route. `route`, when set, replaces that default. `recording` is the same object as on a route reply. The route POST still happens after the far end answers, unless `behavior` is `none` and `route` is omitted.

| `behavior` | `route` omitted | `route` set |
| --- | --- | --- |
| `incoming` | SIP inbound route, else `route-tools` | That id, direction `inbound` |
| `outbound` | The extension's outbound route. Empty means the call is not placed | That id, direction `outbound` |
| `none` | No route POST | That id, direction `inbound` |

The route reply is then the combinations above. `behavior` `none` with no route leaves the answered call up with no agent and no plan.

## Plans that work

Closed for the day, no agent. `closed.wav` is `data/media/closed.wav`.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "play", "media": "closed.wav" },
    { "do": "hangup" }
  ]
}
```

Menu, then an agent only on timeout. Each `media` name is a file in `data/media/` next to the database. Mono PCM16, 8000, 16000, or 24000 Hz, at most 8 MiB. A URL, when set, is fetched and `media` is ignored.

```json
{
  "format_version": 2,
  "recording": { "record": true, "overwriteglobal": true, "name": "menu.wav" },
  "commands": [
    { "do": "answer" },
    { "do": "play", "media": "menu.wav", "barge_in": true },
    {
      "do": "gather",
      "max_digits": 1,
      "timeout_ms": 8000,
      "digits": {
        "1": [{ "do": "transfer", "phone": "200", "on_busy": [{ "do": "agent", "agent": "agent-desk", "rights": "right-1" }] }],
        "2": [{ "do": "queue", "group": "reception", "on_fail": [{ "do": "play", "media": "busy.wav" }, { "do": "hangup" }] }],
        "timeout": [{ "do": "agent", "agent": "agent-desk", "rights": "right-1" }]
      }
    }
  ]
}
```

Agent first, move the call later from a tool. Nothing after `agent` in this list would run.

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "agent", "agent": "agent-desk", "rights": "right-3", "user": "Peter" }
  ]
}
```

The tool that should transfer, and also change the overlay, answers:

```json
{
  "ok": true,
  "result": { "message": "I am connecting you with the reception. Goodbye." },
  "prompt": "You are handing the caller to reception.",
  "do": "transfer",
  "phone": "200"
}
```

Switch agent and queue in one reply:

```json
{
  "ok": true,
  "result": { "message": "Chvíľu počkáte, prepájam vás na prvú voľnú linku." },
  "agent": "agent-desk",
  "do": "queue",
  "group": "reception",
  "timeout_ms": 60000
}
```
