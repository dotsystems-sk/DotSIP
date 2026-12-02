# Recording calls and rooms

This page is for a call center: a recording of every customer call, a recording of an agent's whole shift, or both. It uses the API key and port of [call-control.md](call-control.md). Every path needs the scope `calls:control`.

DotSIP has two recording features. Do not mix them up.

| Feature | Fields | For |
| --- | --- | --- |
| Call center recording, this page | `record`, `room_record`, `/v1/calls/{id}/record`, `/v1/rooms/{room}/record` | Any number of calls at once. The SIP process writes the file itself. Use this for a call center. |
| Recording of an AI agent's call | the `recording` object, the global **Call recording** setting | One AI conversation. See [recording.md](recording.md). It passes all audio through the program and is not meant for hundreds of calls. |

## What a recording is

| Kind | What it holds | File |
| --- | --- | --- |
| Call recording | One call, from the moment it is answered to the moment it ends. **Left channel**: what that phone says. **Right channel**: everything that phone hears (the agent, other room members, prompts). | Stereo WAV, 8 kHz |
| Room recording | Everyone who talks in a room, mixed. A member in `listen` or `hold` mode is not in it; a member in `whisper` mode is not in it either, because the customer does not hear a whisper. | Mono WAV, 8 kHz |

Nothing is cut afterwards. One call recording is one customer conversation. A room recording runs from its start until it is stopped or the room is empty.

The sound quality is that of the telephone line. 8 kHz is all a telephone call carries; a higher rate would only make the file larger.

The format is set in admin, **SIP settings**, **Recording**:

| Format | One hour of a call recording | One hour of a room recording | Plays in |
| --- | --- | --- | --- |
| WAV PCM 16 bit (default) | 115 MB | 58 MB | everything |
| WAV A-law | 58 MB | 29 MB | VLC, ffmpeg, most players |

DotSIP writes only WAV. It contains no MP3 or Opus encoder. To have MP3, set the command after a recording (below) to ffmpeg, or convert the files yourself in a batch.

## Where the files go

The API names a folder and a file name. Both always end up **inside the recordings folder** of the settings (admin, **SIP settings**, **Recording**, *Recordings folder*). Empty means `data\recordings` next to the program.

```json
{ "folder": "orange/2026-11-16", "name": "lead-4711" }
```

becomes `<recordings folder>\orange\2026-11-16\lead-4711.wav`.

| Rule | Detail |
| --- | --- |
| `folder` | Up to 6 parts separated by `/` or `\`. Each part: letters of any language, digits, space and `. _ - @ ( ) + ,`. Empty: today's date, `2026-11-16`. |
| `name` | The same characters. `.wav` is added. Empty: `call-<time>-<call id>` or `room-<room>-<time>`. |
| Refused | `..`, a drive such as `C:`, the Windows device names `CON`, `NUL`, `COM1`..., any other character. Answer `400` `invalid_recording_path`. A leading `/` or `\` is ignored: the folder is always inside the recordings folder. |
| Existing file | Never overwritten. `lead-4711-2.wav`, `lead-4711-3.wav`... are used instead. |
| Folders | Created when missing. |

A stolen API key can therefore never write a file anywhere else on the machine.

## Recipe 1: one file per customer, nothing else

Record the customer's call when you dial it. The recording starts when the customer answers.

```json
POST /v1/calls/originate
{
  "to": "0905123456",
  "sip_account": "gsm",
  "behavior": "none",
  "room": "agent-101",
  "record": { "folder": "orange/2026-11-16", "name": "lead-4711" },
  "variables": { "lead_id": "4711" }
}
```

Answer: `201` with `"record": { "rec_id": "rec-5f2a...", "state": "waiting", "path": "..." }`.

Then, in the event log or on the WebSocket:

| Event | Meaning |
| --- | --- |
| `recording.waiting` | The call rings; the recording waits for the answer. |
| `recording.started` | The customer answered; the file is being written. |
| `recording.ended` | The call ended and the file is closed. See "The end of a recording". |

`record: true` instead of an object uses the default folder (today's date) and name.

If the customer never answers, `recording.ended` comes with `reason: "not_answered"` and `path: null`. No file was made.

## Recipe 2: the agent's whole shift (like VICIdial)

Record the room when you call the agent into it at the start of the shift:

```json
POST /v1/calls/originate
{
  "to": "101",
  "extension": "101",
  "behavior": "none",
  "room": "agent-101",
  "answer_play": "prihlasenie.wav",
  "room_record": { "folder": "agents/101", "name": "2026-11-16-shift" }
}
```

The file holds everything said in the room until the agent's call ends and the room is empty (`reason: "room_empty"`), or until you stop it.

## Recipe 3: one room file per customer, without cutting anything

Start a room recording when the customer joins the agent's room, stop it when the customer leaves:

```
POST /v1/rooms/agent-101/record        { "folder": "orange/2026-11-16", "name": "lead-4711-room" }
... the conversation ...
POST /v1/rooms/agent-101/record/stop
```

Each customer has a file of their own. This is what VICIdial does by cutting the shift recording afterwards; here nothing is cut.

## Recipe 4: both (twice, to be safe)

Send `room_record` with the agent's call (Recipe 2) and `record` with every customer's call (Recipe 1). A call can carry at most two call recordings at once; a third is refused with `409` `too_many_recordings`.

## Recipe 5: leave the card number out

While the customer reads out a card number or a personal number, pause the call recording:

```
POST /v1/calls/{call_id}/record/pause
... the customer reads the number ...
POST /v1/calls/{call_id}/record/resume
```

During a pause **silence** is written, so the file keeps the length of the call and the times in it still match your notes. Events `recording.paused` and `recording.resumed`. To pause a room recording, send the room recording's `rec_id`:

```
POST /v1/calls/{any call id}/record/pause   { "rec_id": "rec-5f2a..." }
```

or over the WebSocket `{ "do": "record_pause", "rec_id": "rec-5f2a..." }`.

## All paths

| Request | Body | What it does |
| --- | --- | --- |
| `POST /v1/calls/{call_id}/record` | `folder`, `name` (both optional) | Record this call. A ringing call is recorded from its answer. |
| `POST /v1/calls/{call_id}/record/stop` | optional `rec_id` | Stop the recordings of this call, or the one named. |
| `POST /v1/calls/{call_id}/record/pause` | optional `rec_id` | Pause them (silence is written). |
| `POST /v1/calls/{call_id}/record/resume` | optional `rec_id` | Resume them. |
| `POST /v1/rooms/{room}/record` | `folder`, `name` | Record the room. The room must have a member: `409` `room_empty` otherwise. |
| `POST /v1/rooms/{room}/record/stop` | | Stop the room's recordings. |
| `GET /v1/recordings` | | Every recording that is waiting, recording or paused. |
| `POST /v1/calls/originate` | `record`, `room_record` | Recipe 1 and 2. A recording that cannot start does not stop the call: the answer then carries `record_error` or `room_record_error` with the reason. |

A recording in the answers and events looks like this:

```json
{
  "rec_id": "rec-5f2a8c0d9e1b3a47",
  "what": "call",
  "call_id": "e2e5a58d3a774968ac61d9b864d1f8d4",
  "room": null,
  "path": "D:\\Recordings\\orange\\2026-11-16\\lead-4711.wav",
  "format": "pcm16",
  "state": "recording",
  "started_at": "2026-11-16T16:18:05.405Z"
}
```

`what` is `call` or `room`. `state` is `waiting`, `recording` or `paused`.

The same commands over the WebSocket ([call-control.md](call-control.md#websocket)):

| `do` | Fields |
| --- | --- |
| `record` | `call_id`, `folder`, `name` |
| `record_stop`, `record_pause`, `record_resume` | `call_id`, or `rec_id` |
| `room_record` | `room`, `folder`, `name` |
| `room_record_stop` | `room` |
| `recordings` | |

## The end of a recording

`recording.ended`:

```json
{
  "type": "recording.ended",
  "call_id": "e2e5a58d...",
  "reason": "call_ended",
  "duration_s": 182.4,
  "size_bytes": 5838124,
  "complete": true,
  "lost_frames": 0,
  "recording": { "rec_id": "rec-5f2a...", "path": "D:\\Recordings\\orange\\2026-11-16\\lead-4711.wav", "...": "..." },
  "call": { "...": "..." }
}
```

| `reason` | Why |
| --- | --- |
| `call_ended` | The call was hung up. |
| `stopped` | Your program stopped it. |
| `room_empty` | A room recording: the last member left. |
| `not_answered` | The call never answered. No file (`path` is null). |
| `disk_error` | The disk refused a write (full, removed). The file holds what was written before. |
| `shutdown` | DotSIP was stopped. The file is closed properly. |

`complete` is `false` only for `disk_error`. `lost_frames` counts 20 ms pieces left out because the disk fell more than about four seconds behind; on a working SSD it is 0. A room recording's events carry `call_id: null` and `call: null`, because they belong to no call.

Store `path` with the lead in your application. The file is complete when this event arrives.

## The command after a recording

Admin, **SIP settings**, **Recording**, *Command after a recording*. It runs after every recording that ended `complete`, at low priority, without a command shell. Only the administrator sets it; the API cannot.

| Placeholder | Becomes |
| --- | --- |
| `{file}` | The full path of the WAV |
| `{dir}` | Its folder |
| `{name}` | `lead-4711.wav` |
| `{stem}` | `lead-4711` |

MP3 next to each WAV:

```
ffmpeg -y -i "{file}" -b:a 32k "{dir}/{stem}.mp3"
```

ffmpeg is not part of DotSIP; install it on the server. Because no shell runs it, a file name can never become part of a command: `a & b.wav` stays one argument. To delete the WAV after the conversion, call a small script of your own instead of ffmpeg.

## Disk space

A call recording in PCM 16 bit takes 32 KB a second. 300 calls recorded at once write about 10 MB a second, 35 GB an hour. On a normal SSD this is no load: the writing is done by a thread of its own in 100 ms batches and never holds up the audio of a call. Measured on the development machine: 300 recorded calls with prompts playing, no gap in any call over 40 ms.

Delete or move old recordings yourself. DotSIP does not delete recordings.

## Survives

| Event | The file |
| --- | --- |
| Normal stop of DotSIP | Every recording is closed properly (`reason: "shutdown"`). |
| Power loss, crash | The header is rewritten every second: the file plays up to its last second. |
| The call is on another SIP account than the room | It works the same way. The call is recorded by its own account. |
