# Live transcription: what is said on a call, as text, while the call runs

DotSIP sends what one side of a call says to a speech-to-text model and returns the text as events. A program uses it to show the conversation to an agent, to ask a language model for a hint, to search calls, or to write a summary afterwards. The paths use the same port and API key as [call-control.md](call-control.md).

Transcription only reads. It takes a copy of the audio a call receives and has no path into the call: nothing it does can be heard by anybody.

DotSIP does not decide what to advise. It delivers the words. The prompt, the language model and the customer's data are your program's.

## The parts

| Part | What it is |
| --- | --- |
| Transcription of a call | What that call's party says, from the answer until the call ends or it is switched off. |
| Transcription of a room | A rule on a room: every call that talks there is transcribed, while two or more talk. |
| Utterance | One sentence or breath of speech. It ends after about 0.7 s of silence, or after 30 s without a pause. Numbered 1, 2, 3 on each call. |
| Transcript of a call | The utterances that call said and the ones it heard from the other calls in its room, oldest first. |

## Before the first transcription

A person does this once in the admin; a program can do the second step over the API.

1. **Models**, open the model `gpt-live-transcribe`, save the OpenAI **API key** on it. Over the API: `PATCH /v1/models/gpt-live-transcribe` with `api_key` (scope `credentials:write`), see [integration-api.md](integration-api.md).
2. **SIP settings → Live transcription**, or `PATCH /v1/settings`:

| Field | Meaning |
| --- | --- |
| `transcription_model` | Alias of an enabled OpenAI model with `role` `transcribe`. Empty: the first such model. Anything else is `400` with `field`. |
| `transcription_language` | Language code of the calls: `sk`, `cs`, `en`, `pt-br`. Lower case. Empty: the model detects the language. |
| `transcription_max_streams` | Whole number 1 to 500: transcriptions that may run at once. Default `20`. One conversation of an agent and a customer is two. |
| `transcription_delay` | Empty (the model's default), `minimal`, `low`, `medium`, `high`, `xhigh`. Sooner text, or more accurate text. |
| `transcription_ready` | Read only. `true` when the chosen model has an API key. Check it before you offer the feature. |

## Switch it on

Scope `calls:control`. Nothing is transcribed until a program asks.

### A room

`POST /v1/rooms/{room}/transcribe`

```json
{ "language": "sk", "keywords": ["DotSIP", "Premium"] }
```

`200` `{ "ok": true, "item": { "room": "agent-17", "sip_account": "trunk", "members": [...], "transcribe": { "language": "sk" } } }`.

- A member is transcribed when its call is answered, its mode is `talk` or `whisper`, and at least two such members are in the room. `listen` and `hold` are not transcribed and do not count.
- One agent alone in the room: nothing runs and nothing is paid for. A customer joins: `transcript.started` for both. The customer leaves: `transcript.ended` for both, the agent's with `reason` `idle`.
- The rule lives as long as the room, until its last member leaves. Send it once after the agent's call is in the room, or with the call that puts it there: `"room_transcribe": { "language": "sk" }` in `POST /v1/calls/originate`.
- `{ "on": false }` removes the rule. A room with no member is `409` `room_empty`.

### One call

`POST /v1/calls/{call_id}/transcribe`

```json
{ "language": "sk" }
```

`200` `{ "ok": true, "item": { ...the call... } }`. A call that still rings is transcribed from its answer. It runs until the call ends or `{ "on": false }` is sent, in a room or outside one. With the call itself: `"transcribe": true` or `"transcribe": { "language": "sk" }` in `POST /v1/calls/originate`.

Use this for a call that is not in a room: a call a route connected with `forward`, or a call an AI agent talks on. Each side of such a conversation is its own call; ask for both.

### Body

| Field | Default | Meaning |
| --- | --- | --- |
| `on` | `true` | `false` stops. |
| `language` | the setting | Language code for this request. |
| `keywords` | none | List of at most 100 words or names the model should recognise, each at most 80 characters, without `<`, `>` or a line break. A comma-separated string is accepted. |
| `prompt` | none | What the calls are about, at most 2000 characters. |

In `originate` a refusal does not stop the call. The reply then has `transcribe_error` or `room_transcribe_error` with the code; `room_transcribe` without `room` is `no_room`.

### Refusals

| Status | `error` | When |
| --- | --- | --- |
| `400` | `invalid_language`, `invalid_keywords`, `invalid_prompt` | A field of the body is wrong. Nothing changed. |
| `404` | `unknown_call` | No such call. |
| `409` | `call_ended` | The call ended. |
| `400` | `invalid_room` | The room name breaks the rule in [call-control.md](call-control.md). |
| `409` | `room_empty` | The room has no member. |
| `409` | `transcription_no_model` | No enabled model with the role `transcribe`. |
| `409` | `transcription_no_key` | The model has no API key. |
| `409` | `transcription_limit` | `transcription_max_streams` transcriptions already run. For a call only; a room reports it as an event. |
| `501` | `transcription_unavailable` | This installation cannot transcribe. |

## Events

They arrive in `GET /v1/events` and on the WebSocket, in the order of every other event.

| `type` | When | Extra fields |
| --- | --- | --- |
| `transcript.started` | The transcription of a call began. | `transcribe`: `{ "language", "model", "source" }`, `source` is `call` or `room` |
| `call.transcript` | An utterance is finished. | `utterance`, `text`, `final` (always `true`), `spoken_at`, `speaker`, `room` |
| `transcript.ended` | The transcription of a call stopped. | `reason`; with `failed` also `error`, sometimes `message` |

```json
{
  "seq": 1904,
  "at": "2026-11-26T09:12:11.480Z",
  "type": "call.transcript",
  "call_id": "c7e2a1",
  "utterance": 12,
  "text": "A koľko by to stálo mesačne?",
  "final": true,
  "spoken_at": "2026-11-26T09:12:08.900Z",
  "speaker": "+421901234567",
  "room": "agent-17",
  "call": { "call_id": "c7e2a1", "direction": "inbound", "variables": { "lead_id": "5521" }, "...": "..." }
}
```

| Field | Meaning |
| --- | --- |
| `call_id` | The call whose party said it. |
| `utterance` | Its number on that call. It grows by one and never repeats, also after a stop and a new start. |
| `spoken_at` | When the utterance began. Sort a conversation by this field. `at` is when the text was ready, and a long utterance of one side is ready after a short answer of the other. |
| `speaker` | The number of the party on that call: `caller` of an inbound call, `dialed` of a call DotSIP placed. |
| `room` | The room the call was in, or `null`. |
| `call.variables` | Your own data. Tell the agent from the customer by it, for example `kind` `agent` on the agent's call. |

An utterance that turns out to be noise produces no event.

The call object in `GET /v1/calls` and in every event has `transcribe`: the same object as in `transcript.started` while the call is transcribed, else `null`. The room object has `transcribe`: `{ "language" }` while the room has a rule, else `null`.

### `transcript.ended`

| `reason` | Meaning |
| --- | --- |
| `stopped` | `on` `false` was sent, the room's rule was removed, or the call left the transcribed room. |
| `idle` | The call is still under a room's rule and fewer than two calls talk there, or it was put on `hold` or `listen`. It starts again by itself. |
| `call_ended` | The call is over. The last utterance, when it was still being said, is finished first: its `call.transcript` comes before this event. |
| `failed` | It could not run. See `error`. |

| `error` | Meaning | Do |
| --- | --- | --- |
| `key_refused` | The provider refused the API key of the model. | Tell the person to save a valid key in **Models**. |
| `refused` | The provider refused the settings; `message` is its sentence. Usually a language code the model does not know. | Correct the request. |
| `transcription_no_key`, `transcription_no_model` | The settings no longer allow it. | As in the refusals above. |
| `transcription_limit` | A room needed more transcriptions than `transcription_max_streams`. | Raise the setting or transcribe fewer rooms. |
| `connect_failed`, `closed`, `not_ready` | The provider could not be reached several times in a row. | Nothing; see below. |

A failure is one event, not a stream of them. DotSIP tries again when the call stops being wanted and is wanted again: the next customer joins the room, or `transcribe` is sent again.

## Text while it is being spoken

Only on the WebSocket, and only when the address has `&partials=1`:

```json
{ "partial": { "type": "call.transcript", "call_id": "c7e2a1", "utterance": 12, "final": false,
               "text": "A koľko by to", "spoken_at": "2026-11-26T09:12:08.900Z",
               "speaker": "+421901234567", "room": "agent-17", "variables": { "lead_id": "5521" } } }
```

| Rule | |
| --- | --- |
| `text` is the whole utterance so far | Replace what you show for this `call_id` and `utterance`; do not append. |
| The end is the event | `call.transcript` with the same `utterance` carries the final text. |
| `"final": true` with an empty `text` in a `partial` | The utterance was noise. Remove the line. |
| No `seq` | Partials are not events: not kept, not in `GET /v1/events`, not replayed with `after`. |

A reader that does not send `partials=1` gets none. Use them for a screen a person watches; a program that asks a model for hints needs only the events.

## The conversation so far

`GET /v1/calls/{call_id}/transcript`, scope `recordings:read`.

```json
{
  "ok": true,
  "transcribing": true,
  "items": [
    { "utterance": 4, "call_id": "a1f0", "speaker": "117",
      "spoken_at": "2026-11-26T09:12:01.200Z", "text": "Dobrý deň, volám vám ohľadom vašej objednávky." },
    { "utterance": 12, "call_id": "c7e2a1", "speaker": "+421901234567",
      "spoken_at": "2026-11-26T09:12:08.900Z", "text": "A koľko by to stálo mesačne?" }
  ]
}
```

- `items` are the utterances this call said and the ones it heard: of a `talk` member, every member of the room that is not on `hold` hears it; of a `whisper` member, only its `coach` call. The transcript of a customer's call is the whole conversation with the agent and never contains a whisper.
- `call_id` in an item is the call that said it. `utterance` is that call's own numbering.
- Works for a live call and for one of the last 500 that ended; an unknown id is `404` `unknown_call`. A call keeps its newest 5000 items.
- Use it when an agent's page is opened in the middle of a call. For everything else, use the events.

When a call ends and the call history keeps transcripts (`history_transcripts` in `/v1/settings`), its transcript is stored with the call: one line per utterance, `speaker: text`, in the order it was said. `GET /v1/history/{call_id}` returns it ([integration-api.md](integration-api.md)). The agent's own call, which lasts the whole shift, is stored when the shift ends.

## Who may read the words

| Operation | Scope |
| --- | --- |
| `POST .../transcribe`, the WebSocket commands | `calls:control` |
| `transcribe` and `room_transcribe` in `originate` | `calls:originate`, as the rest of that request |
| `text` in `call.transcript`, partials, `GET .../transcript`, the history | `recordings:read` |

A key without `recordings:read` receives `call.transcript` with `"text": null` and `"redacted": true`, receives no partials, and gets `403` on the transcript. The event still comes, so its `seq` is never skipped.

Never put a key with `recordings:read` into a page a browser loads. Let your server hold the connection and send the agent's page only its own conversation.

## WebSocket commands

| `do` | Fields | Same as |
| --- | --- | --- |
| `transcribe` | `call_id`, `on`, `language`, `keywords`, `prompt` | `POST /v1/calls/{call_id}/transcribe` |
| `room_transcribe` | `room`, `on`, `language`, `keywords`, `prompt` | `POST /v1/rooms/{room}/transcribe` |
| `transcript` | `call_id` | `GET /v1/calls/{call_id}/transcript`; `403` `forbidden` without `recordings:read` |

## What it costs and what limits it

| | |
| --- | --- |
| Sent to the provider | Only utterances. Silence between them, and a call nobody talks to, are never sent. |
| A dropped connection to the provider | Opened again by DotSIP. Audio waits up to 8 seconds; an utterance that was being said then is lost. |
| Quality | Telephone audio is narrow (G.711). Names, numbers and addresses are the first to go wrong. `keywords` and the right `language` help. |
| What the text lacks | Word timings, confidence, punctuation you can rely on. |
| Languages | Whatever the model takes. A code it does not take ends the transcription with `error` `refused`. |
| Load | Each transcribed call brings its audio into the DotSIP program and holds one connection to the provider. Keep `transcription_max_streams` at what you need. |

## Recipe: an incoming call connected to a softphone, both sides transcribed

A caller dials your number. A softphone in your office (Zoiper, MicroSIP, a desk phone) rings, somebody picks it up, and while the two talk, what each of them says arrives as text. Verified on real calls on 1 December 2026 with DotSIP 0.2.0: callers on a SIP account rang a Zoiper softphone registered as an extension on the same network; both sides were transcribed in Slovak, word for word, over `GET /v1/events` and over the WebSocket with `&partials=1`; the final text of a sentence arrived 1.3 to 3.4 seconds after the sentence began. The values below are examples: the extension `7001`, the SIP account `main`, the route `route-desk`, the endpoint on `http://127.0.0.1:8097`.

What happens on each call:

1. A call arrives on the SIP account `main`. DotSIP asks its inbound route, `route-desk`, what to do.
2. `route.php` places a call to the phone into a new room `desk-<call_id>`, with a transcription rule for that room (`room_transcribe`), and answers `answer` and `room`: the caller is answered and joins the same room. When the phone is picked up, the two talk.
3. A room is transcribed while two calls talk in it. `transcript.started` arrives for both calls, then one `call.transcript` for every finished sentence. The phone's call carries `"variables": {"side": "phone"}`; `speaker` is the caller's number on the caller's call and `7001` on the phone's call.
4. One side hangs up. The other one is left answered and alone in the room, and DotSIP keeps such a call until somebody ends it ([case-studies.md](case-studies.md), entry 12). The program ends it: `route.php` when DotSIP reports the caller's call as `ended`, `events.php` when the phone hangs up first.

### Once, before the first call

| # | Request | Why |
| --- | --- | --- |
| 1 | `PATCH /v1/models/gpt-live-transcribe` with `{"api_key": "sk-your-openai-key"}`; then `GET /v1/settings` shows `"transcription_ready": true` | The transcription model needs the OpenAI key. Scope `credentials:write` |
| 2 | `PATCH /v1/sip-settings` with `{"registrar_enabled": true}` | Phones may register only with the registrar on. Scope `system:write` |
| 3 | `POST /v1/extensions` with `{"user": "7001", "display_name": "Desk phone", "password": "a-long-password-7001"}` | The phone's extension. Use digits only: an originate cannot call an extension whose user has letters |
| 4 | Enter the extension in the softphone, as [integration-api.md](integration-api.md), section What to enter in a softphone. Then `GET /v1/phones/7001` shows `"registered": true` | The phone must be registered before a call arrives |
| 5 | `POST /v1/routes` with `{"id": "route-desk", "scheme": "http", "url": "http://127.0.0.1:8097/route.php", "verify_ssl": false, "timeout_ms": 5000}` | Where DotSIP asks about each call |
| 6 | `PATCH /v1/sip-accounts/main` with `{"inbound_route": "route-desk"}`; `GET /v1/sip-settings` lists `main` in `incoming_account_ids` | The calls of this number go to the route |
| 7 | An API key with the scopes `calls:originate`, `calls:control` and `recordings:read`, created by a person in the admin, page **API** | The two scripts use it. Without `recordings:read` the sentences arrive without their text |

Steps 1 to 6 need a key with `config:read`, `config:write`, `credentials:write` and `system:write` (or `*`); it does not have to be the key of step 7. Do steps 2 and 3 when no call is up. Each of them can restart the SIP side of DotSIP; see [integration-api.md](integration-api.md), section What a change of extensions or SIP settings does.

### The three files

`config.php`, the settings and two helpers both scripts use:

```php
<?php
// config.php: settings shared by route.php and events.php. The key stays on this server.
const DOTSIP_API  = 'http://127.0.0.1:19555';  // the integration API of DotSIP
const DOTSIP_KEY  = 'dsk_your_key';            // scopes calls:originate, calls:control, recordings:read
const PHONE       = '7001';                    // the extension the softphone is registered as
const LANGUAGE    = 'sk';                      // the language of the calls
const ROOM_PREFIX = 'desk-';                   // rooms of this recipe start with it

// One request to DotSIP. Returns [HTTP status, decoded JSON].
function dotsip(string $method, string $path, ?array $body = null, int $timeout = 3): array {
    $ch = curl_init(DOTSIP_API . $path);
    $headers = ['Authorization: Bearer ' . DOTSIP_KEY];
    curl_setopt_array($ch, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => $timeout, CURLOPT_CUSTOMREQUEST => $method]);
    if ($body !== null) {
        $headers[] = 'Content-Type: application/json';
        curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($body));
    } elseif ($method === 'POST') {
        curl_setopt($ch, CURLOPT_POSTFIELDS, '');   // a POST with an empty body
    }
    curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);
    $raw = curl_exec($ch);
    $status = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);
    $json = is_string($raw) ? json_decode($raw, true) : null;
    return [$status, is_array($json) ? $json : []];
}

// The caller and the phone talk in one room. When one of them hangs up, the other is left
// answered and alone: DotSIP keeps such a call until somebody ends it. End it here.
function end_lonely_calls(): void {
    [, $calls] = dotsip('GET', '/v1/calls');
    $rooms = [];
    foreach ($calls['items'] ?? [] as $call) {
        $room = (string)($call['room'] ?? '');
        if (str_starts_with($room, ROOM_PREFIX)) {
            $rooms[$room][] = $call;
        }
    }
    foreach ($rooms as $members) {
        if (count($members) === 1 && ($members[0]['state'] ?? '') === 'up') {
            dotsip('POST', '/v1/calls/' . rawurlencode((string)$members[0]['call_id']) . '/hangup');
        }
    }
}
```

`route.php`, the route endpoint:

```php
<?php
// route.php: every incoming call rings the softphone PHONE. The caller and the phone
// talk in one room, and DotSIP transcribes both sides while they talk.
require __DIR__ . '/config.php';
header('Content-Type: application/json');

$ask = json_decode(file_get_contents('php://input'), true) ?: [];

// The caller hung up. DotSIP only reports it; the answer is discarded.
// The phone's call is still up, alone in the room: end it, or the phone stays busy.
if (($ask['event'] ?? '') === 'ended') {
    end_lonely_calls();
    echo json_encode(['format_version' => 1, 'action' => 'reject']);
    exit;
}

// A call that one of DotSIP's own phones makes is not for this route.
if (!empty($ask['sip_phone'])) {
    echo json_encode(['format_version' => 1, 'action' => 'reject', 'sip_code' => 404]);
    exit;
}

$callId = preg_replace('/[^A-Za-z0-9._-]/', '', (string)($ask['call_id'] ?? ''));
$room = ROOM_PREFIX . substr($callId, 0, 40);
$caller = preg_replace('/[^0-9+]/', '', (string)($ask['caller']['number'] ?? ''));

// Ring the phone into the room, with a transcription rule for the room.
// DotSIP answers as soon as the call is placed, before the phone rings.
$originate = [
    'to' => PHONE,
    'extension' => PHONE,
    'behavior' => 'none',
    'room' => $room,
    'cancel_when_room_empty' => true,
    'variables' => ['side' => 'phone'],
    'room_transcribe' => ['language' => LANGUAGE],
];
if ($caller !== '') {
    $originate['caller_id'] = $caller;   // the phone shows the caller's number
}
[$status, $placed] = dotsip('POST', '/v1/calls/originate', $originate, 3);

// Safety net: the phone is still in a call that nothing ended. End it and ring once more.
if ($status === 409 && ($placed['error'] ?? '') === 'already_calling' && !empty($placed['call_id'])) {
    dotsip('POST', '/v1/calls/' . rawurlencode((string)$placed['call_id']) . '/hangup');
    for ($i = 0; $i < 6; $i++) {
        usleep(150000);
        [, $phone] = dotsip('GET', '/v1/phones/' . PHONE, null, 1);
        if (empty($phone['busy'])) {
            break;
        }
    }
    [$status, $placed] = dotsip('POST', '/v1/calls/originate', $originate, 2);
}

if ($status !== 201 || empty($placed['ok'])) {
    // The phone is not registered, it is busy, or the call failed: do not answer the caller.
    echo json_encode(['format_version' => 2, 'commands' => [['do' => 'reject', 'sip_code' => 480]]]);
    exit;
}

// Answer the caller and put the call into the same room.
echo json_encode([
    'format_version' => 2,
    'commands' => [
        ['do' => 'answer'],
        ['do' => 'room', 'room' => $room, 'mode' => 'talk'],
    ],
]);
```

`events.php`, the event reader. It runs on the server, beside the endpoint; the key never reaches a browser:

```php
<?php
// events.php: start it once with "php events.php"; it runs until you stop it.
// It prints what both sides say, and ends a call that is left alone in a room.
require __DIR__ . '/config.php';

[, $now] = dotsip('GET', '/v1/calls');
$after = (int)($now['last_seq'] ?? 0);   // start with the events from now on

while (true) {
    [$status, $got] = dotsip('GET', '/v1/events?after=' . $after . '&wait=25', null, 35);
    if ($status !== 200) {
        sleep(1);
        continue;
    }
    if (!empty($got['lost'])) {          // DotSIP restarted, or this reader fell behind
        end_lonely_calls();
        [, $now] = dotsip('GET', '/v1/calls');
        $after = (int)($now['last_seq'] ?? 0);
        continue;
    }
    foreach ($got['events'] ?? [] as $event) {
        $after = (int)$event['seq'];
        $type = (string)($event['type'] ?? '');
        if ($type === 'call.transcript') {
            $side = (($event['call']['variables']['side'] ?? '') === 'phone') ? 'Phone ' : 'Caller';
            $text = $event['text'] ?? '(no text: the key lacks recordings:read)';
            echo $event['spoken_at'] . '  ' . $side . '  ' . $text . "\n";
        } elseif ($type === 'transcript.ended' && ($event['reason'] ?? '') === 'failed') {
            echo 'Transcription failed: ' . ($event['error'] ?? '') . ' ' . ($event['message'] ?? '') . "\n";
        } elseif ($type === 'room.left' || $type === 'call.ended') {
            end_lonely_calls();          // the phone hung up first: end the caller's call too
        }
    }
}
```

Start both, on the computer DotSIP runs on:

```bash
php -S 127.0.0.1:8097 -t .
php events.php
```

### Timing against the route's timeout

`route.php` places the call to the phone before it answers DotSIP, so the whole answer must come within the route's `timeout_ms` (here 5000 ms). The originate answers as soon as the call to the phone is placed and in its room; it does not wait for the phone to ring or to be picked up. On the test calls the route's whole answer, the originate included, came 0.42 to 0.53 seconds after the call arrived, on nine calls in a row. The curl timeouts in `route.php` (3 seconds for the first originate) stay below `timeout_ms`; a route answer that comes too late runs the route's failover instead.

### Check it

1. `GET /v1/phones/7001`: `"registered": true, "busy": false`.
2. `GET /v1/settings`: `"transcription_ready": true`.
3. Call your number and pick up the softphone. Both sides say a sentence. `events.php` prints a line for each, marked `Caller` or `Phone`.
4. Hang up the softphone first, once, and the caller first, once. After each, `GET /v1/calls` lists no call in a `desk-` room, and `GET /v1/phones/7001` says `"busy": false`.

| What you see | What happened | What to change |
| --- | --- | --- |
| The caller is refused at once (`480`), the phone does not ring | The originate failed: the phone is not registered, it is on another call (`phone_busy`), or a call to it was never ended (`already_calling`) | `GET /v1/phones/7001`. For `already_calling`: the clean-up of step 4 above is missing; see [case-studies.md](case-studies.md), entry 12 |
| The first call works, every later one is refused | The phone's call of the first caller was never ended | The `ended` branch of `route.php` and `events.php` must both run |
| `transcript.ended` with `"reason": "failed"` | The provider refused: `key_refused` (the key on the model), `refused` (`message` says why, usually the language code) | Step 1, or `LANGUAGE` |
| `call.transcript` with `"text": null` | The key lacks `recordings:read` | Step 7 |
| `GET /v1/phones/7001` answers `502` `status_unavailable` | The SIP side of DotSIP did not answer, for example while it restarts after step 2 or 3 | Ask again after a second |

Not covered by the tests of this recipe: the safety net for `already_calling` in `route.php` (the clean-up made it unnecessary on the test calls), a phone that nobody picks up (it rings until the phone gives up; with `cancel_when_room_empty` it stops when the caller hangs up first), and a softphone outside the local network.

## Tell the person

- The audio of transcribed calls leaves the installation: it is sent to the provider of the model. Callers must be told where the law asks for it, as with a recording.
- Transcripts are personal data. Ask how long they may be kept, and whether `history_transcripts` should stay on.
- The text is good enough to follow a conversation and to prompt a language model. It is not a legal record of what was said.

A worked example, from the agent's login to a hint on the agent's screen, is Scenario 13 in [call-center-guide.md](call-center-guide.md). An incoming call connected to one softphone, both sides transcribed, is the recipe above.
