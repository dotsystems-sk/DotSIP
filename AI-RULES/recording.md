# Call recording JSON

**For a call center, read [call-recording.md](call-recording.md) instead.** It records hundreds of calls at once, one file per customer or a room as one file. This page is the older recording made for an AI agent's call; it passes all audio through the program.

Two different recordings exist.

The command `record` inside a route plan captures one slice of caller audio and posts `dotsip.recording`. That contract is in [route-decision.md](route-decision.md).

This file is the recording of the whole call. It is decided when the call is accepted, from the global setting and from an optional `recording` object on the route response or on an originate body.

## Global setting

In admin **Settings**, **Call recording**:

| Control | Effect |
| --- | --- |
| Off, or on with an empty folder | No global recording. |
| On, with a folder | Every accepted call is written there as `call-<id>.wav`. |

The folder may be absolute. A path that contains `..` is rejected and treated as empty.

## `recording` object

Put it on the route response, next to `commands` or `action`, or on `POST /v1/calls/originate`.

| Field | Meaning |
| --- | --- |
| `record` | Whether this call should be recorded. Booleans and `1` / `true` / `yes` / `on` are true. Anything else is false. |
| `name` | File name. Directory characters are stripped. Characters other than letters, digits, `.`, `_`, and `-` are removed. `.wav` is added if missing. Empty becomes `call-<id>.wav`. |
| `path` or `folder` | Directory. A `..` segment rejects the path. |
| `overwriteglobal` | Required to override a turned-on global setting. Only an explicit true counts. |

## What is used

| Global | Object | `overwriteglobal` | `record` | Result |
| --- | --- | --- | --- | --- |
| off | absent |  |  | No file. |
| off | present | ignored | false or omitted | No file. |
| off | present | ignored | true, with `path` | `path` / `name`. Missing `name` becomes `call-<id>.wav`. Missing `path` means no file. |
| on | absent |  |  | Global folder / `call-<id>.wav`. |
| on | present | false or omitted | any | Global folder / `call-<id>.wav`. The object's name and path are ignored. |
| on | present | true | false | No file. This call is excluded. |
| on | present | true | true | Object `path` if set, otherwise the global folder. Object `name` if set, otherwise `call-<id>.wav`. An empty path and an empty global folder means no file. |

The file is mono PCM16 WAV, mixed from the caller and from what DotSIP plays.
