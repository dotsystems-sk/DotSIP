# System API: everything else the admin sets

With these paths and the ones in [integration-api.md](integration-api.md) and [call-control.md](call-control.md), a program can set up a whole DotSIP installation without opening the admin.

Three things stay with a person, in the admin, on purpose:

| Stays manual | Why |
| --- | --- |
| The first admin name and password, admin users and 2FA | Who may sign in is decided by a person. |
| API keys | A key that could create keys could give itself more rights. |
| The license | It is tied to the installation and bought by its owner. |

So the start is always: set the admin password, create one API key with the scopes you want, hand that key to the program or the AI agent.

## How every path here answers

Auth is the same as in [integration-api.md](integration-api.md) (`Authorization: Bearer <key>`).

| Situation | Answer |
| --- | --- |
| Success | `200` (or `201` on create) `{ "ok": true, "item": {...} }` or `{ "ok": true, "items": [...] }` |
| A field has a wrong type or value | `400` `{ "ok": false, "error": "<what is wrong, in a sentence>", "field": "<which field>" }` |
| A field that does not exist | `400`, `error` lists the allowed fields, `field` names the unknown one |
| The change is valid but dangerous without a confirmation | `409` with the field to send to confirm |
| The key has no scope for it | `403` `{ "ok": false, "error": "forbidden", "message": "..." }` |
| Nothing with that id | `404` |

**Nothing is stored when a request is refused.** The whole body is checked first. A `PATCH` with five good fields and one bad field changes none of them.

`PATCH` changes only the fields sent. `PUT` replaces the whole thing.

### Scopes

| Operation | Scope |
| --- | --- |
| Reading anything below | `config:read` |
| Changing SIP settings, firewalls, languages, built-in prompts, `web_port`, `admin_bind`, `logging_*` | `system:write` |
| Testing a SIP account | `config:read` |
| Listing and downloading recordings | `recordings:read` |

`system:write` is separate from `config:write` on purpose: a key that manages extensions and agents cannot open the firewall or move the web port unless the administrator ticked `system:write` for it.

## List of all endpoints

`GET /v1` returns every path of the API of this installation, generated from the running program, so it is never out of date.

```json
{ "ok": true, "items": [
  { "path": "/v1/firewall/web", "kind": "http", "methods": ["GET", "PUT"],
    "scopes": { "GET": "config:read", "PUT": "system:write" },
    "does": { "GET": "The rules that say who may open the admin web", "PUT": "Replaces the rules" },
    "summary": "The rules that say who may open the admin web" }
] }
```

`does` says in one sentence what each method does. `summary` is one sentence for the path. The WebSocket has `"kind": "websocket"`, no `methods`, and its sentence under `does.WebSocket`.

An AI agent should read this first: it tells which paths exist, what each does, and which scope each method needs.

## SIP settings

`GET /v1/sip-settings`, `PATCH /v1/sip-settings`. The page **SIP settings** of the admin.

| Field | Meaning |
| --- | --- |
| `incoming_account_ids` | List of SIP account ids that take incoming calls. Every id must exist. |
| `default_external_outgoing_account_id` | The SIP account used for calls to outside numbers. Must exist and have `outgoing` on. |
| `default_internal_outgoing_account_id` | The SIP account used for calls between extensions through a trunk. Must exist and have `outgoing` on. |
| `registrar_enabled` | Boolean. Extensions (SIP phones) may register to DotSIP. `false` on a new installation. What to enter in the phone: [integration-api.md](integration-api.md), section What to enter in a softphone. |
| `phones_port` | The UDP port phones (extensions) register on. `null`: the incoming SIP account's port, as before; `5060` when no SIP account is enabled (extensions alone, from 0.2.2). A port no SIP account uses gets a registrar of its own and the SIP accounts take no phones. 1024 to 65535; refused when the administration, an API key or a SIP account uses it. Applies when telephony restarts. |
| `rtp_port_start`, `rtp_port_end` | The UDP range every SIP process of this instance takes audio ports from; two ports a call. Default 40000 to 44095 (1024 calls). Even start, at least 100 ports, none of the ports above inside. Several instances on one server: give each its own range, for example 40000–44095, 44100–48195, 48200–52295. |
| `user_agent` | The `User-Agent` of every SIP message, as providers show it in their device lists. 1 to 80 printable ASCII characters; `null` returns to the default, given read-only in `user_agent_default` (`DotSIP/<version>`). A SIP account's own `user_agent` wins over this one. |
| `exchange_enabled` | Boolean. The telephone exchange as a whole: off stops SIP. |
| `accounts` | Read only: `id`, `name`, `incoming`, `outgoing`, `enabled` of every SIP account, to choose from. |

```http
PATCH /v1/sip-settings HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"incoming_account_ids": ["main", "gsm"], "default_external_outgoing_account_id": "main", "registrar_enabled": true}
```

`200` `{ "ok": true, "item": {...}, "sip_apply": "applied" }`. `sip_apply` is `applied` (SIP re-registered now), `pending_drain` (it will when the running calls end) or `restart_required`.

### Registration state and a connection test

`GET /v1/sip-accounts` and `GET /v1/sip-accounts/{id}` carry `registration`: the live state of the account as the running program sees it (`registered`, `registering`, `failed`, ...; `unknown` when telephony is not running). This holds also for an installation with a single SIP account; the admin page **SIP accounts** shows the same state in the column **Registration**.

`POST /v1/sip-accounts/{id}/test` (empty body `{}`) tries one REGISTER with the stored password and removes the test registration again. Nothing is changed.

Run the test after every create or change of a SIP account, and read `registered` in the answer. It is the proof that the provider accepts the login. A `201` on the create, `sip_apply` `applied`, `enabled` true, or one read of `registration` (which is `registering` right after a create) is not that proof. The test always answers `200`.

`POST /v1/sip-accounts/{id}/detect` (empty body `{}`) and `POST /v1/sip-accounts/detect` (with `host`, `username`, `password`) find the transport, port and realm a provider wants and answer suggested settings. See [integration-api.md](integration-api.md), *Detect a provider's settings before creating the account*.

```json
{ "ok": true, "item": { "account_id": "main", "registered": true, "result": "registered",
  "summary": "Registration succeeded.", "lines": ["..."] } }
```

| `result` | Meaning |
| --- | --- |
| `registered` | The server accepted the registration. |
| `wrong_password` | The server refused the stored password. |
| `no_password` | No password is stored for the account. |
| `dns_failed` | The server name could not be resolved. |
| `connect_failed` | No connection to the server. |
| `no_answer` | The server did not answer in time. |
| `refused` | The server refused the registration; `summary` carries the SIP status. |
| `unsupported_auth`, `no_server`, `failed` | Other reasons; read `summary`. |

`lines` is the step-by-step trace (what was sent, what came back) for a person to read; it is written in the language of the admin and never contains the password. An unknown id is `404`.

## Web firewall

Who may open the admin web. `GET /v1/firewall/web`, `PUT /v1/firewall/web`, `POST /v1/firewall/web/test`.

Rules are checked in order; the first **enabled** rule that contains the address decides. With no enabled rule, everyone is allowed (`empty_allows_all` true). With rules, an address that matches none is refused.

`PUT` replaces the whole list:

| Field | Meaning |
| --- | --- |
| `rules` | Required. List in order, at most 256. Each: `cidr` (required, `192.168.1.0/24`; one address is `/32`), `action` `allow` (default) or `deny`, `enabled` boolean (default `true`). |
| `keep_admin_ip` | Optional IP address. When the new rules would lock this address out of the admin, the answer is `409` and nothing changes. Send the address of the administrator's computer. |

```http
PUT /v1/firewall/web HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"rules": [{"cidr": "192.168.1.0/24", "action": "allow"}, {"cidr": "10.8.0.0/24", "action": "allow"}],
 "keep_admin_ip": "192.168.1.50"}
```

A wrong rule is `400` with `field` like `rules[1]`. `{"rules": []}` removes every rule (everyone allowed).

`POST /v1/firewall/web/test` `{"ip": "192.168.1.7"}` answers `{ "ok": true, "item": { "ip": "192.168.1.7", "allowed": true } }` for the stored rules.

The web firewall guards the admin pages. The API itself is guarded per key (its own firewall, set where the key is created).

## SIP firewall

From which networks extensions may register, and the automatic ban. `GET /v1/firewall/sip`, `PATCH /v1/firewall/sip`.

| Field | Meaning |
| --- | --- |
| `allow_cidrs` | List of networks that may register. Replaces the stored list. |
| `deny_cidrs` | List of networks that never may. Replaces the stored list. |
| `fail_limit` | Whole number 1 to 1000: failed attempts before an address is banned. |
| `ban_seconds` | Whole number 10 to 31536000: how long a ban lasts. |
| `confirm_open_to_internet` | `true` is required when `allow_cidrs` contains `0.0.0.0/0` (or `::/0`). Without it the answer is `409`. |

Bans:

| Path | Meaning |
| --- | --- |
| `GET /v1/firewall/sip/bans` | Banned addresses: `ip`, `reason`, `expires_at`, `created_at`. |
| `POST /v1/firewall/sip/bans` | `{"ip": "203.0.113.9", "seconds": 3600}` bans one address by hand. `seconds` is optional (the default is `ban_seconds`). `201`. |
| `DELETE /v1/firewall/sip/bans/{ip}` | Lifts the ban. `404` when the address is not banned. |
| `GET /v1/firewall/sip/events?limit=40` | The newest decisions of the SIP firewall (1 to 200): `at`, `ip`, `user`, `method`, `verdict`, `reason`. |

## Languages

`GET /v1/languages` lists the installed languages and the two defaults. `PATCH /v1/languages` changes the defaults.

| Field | Meaning |
| --- | --- |
| `ui_language` | Language of the admin for a new visitor. Must be an installed code. |
| `voice_language` | Default language of the voice texts. Must be an installed code. |
| `installed` | Read only: `code`, `native_name`, `builtin`. |

One language pack ([language-pack.md](language-pack.md)):

| Path | Meaning |
| --- | --- |
| `GET /v1/languages/{code}` | The pack as a JSON document: download `en`, translate it, upload it under a new code. |
| `PUT /v1/languages/{code}` | Installs or replaces the pack. The body is the pack document. It may be up to 1 MB (every other body: 64 KB). Its `language.code`, when present, must equal `{code}`; `language.native_name` is required. A wrong key or value is `400`. |
| `DELETE /v1/languages/{code}` | Removes an uploaded pack. A built-in language is `409`. A default that used it returns to `en`. |

## Built-in prompts

The two texts every agent starts with, before its own prompt. `GET /v1/builtin-prompts` (scope `config:read`), `PATCH /v1/builtin-prompts` (scope `system:write`). The admin page is **Built-in prompts**, in the left menu in the group Agent, between **Agents** and **Models**.

| Field | Meaning |
| --- | --- |
| `voice` | The text for the OpenAI voice model. A string (at most 60000 characters) sets it; `null` restores the factory text. |
| `backend` | The text for the model that calls the tools: the text model of an OpenAI voice and of ElevenLabs delegate, or the one model of ElevenLabs direct, Gemini and Grok. Same rules. |
| `voice_custom`, `backend_custom` | Read only: `true` when the text differs from the factory text. |

`GET` always returns the text in use, factory or custom. A change applies to the next call: each agent call reads the saved texts when it starts, and a call already in progress keeps the texts it started with. The answer to the `PATCH` carries `"applies": "next call"`. The one exception is a voice session that starts without an agent; a route answer cannot start one, it happens only when DotSIP could not open its database when it started, and it uses the texts read at program start. An empty string is refused with `400`; send `null` to restore. Sending the factory text itself is the same as `null`.

The factory texts are neutral English sample texts about DotSIP, for you to adapt. They hold only the mechanics every agent shares: how work is handed over, how a tool result is spoken, how a call ends. They name no business and none of your tools; the language of the call is filled in from the agent. In this version they carry the ending rule for every voice arrangement ([ending-a-call.md](ending-a-call.md) quotes it). With the factory texts an agent prompt without any sentence about the end ends the call: verified on real phone calls with DotSIP 0.2.0 on every voice arrangement. A rewrite that drops the ending rule needs the ending in every agent prompt ([agent-prompt.md](agent-prompt.md), the longer prompts). They are defaults: an installation may rewrite them for its own conditions. Keep the placeholders in double braces (`{{AGENT_NAME}}`, `{{GREETING}}`, `{{ENABLED_TOOLS}}` and the others) exactly as they are; the program fills them on every call. Change these texts only when every agent of the installation needs the change. What one agent needs goes into its own prompt ([agent-prompt.md](agent-prompt.md)). More in [call-flow.md](call-flow.md), section Built-in prompts.

## Program settings

In `GET /v1/settings` and `PATCH /v1/settings` ([integration-api.md](integration-api.md)), four more fields. Changing them needs `system:write`.

| Field | Meaning |
| --- | --- |
| `web_port` | Whole number 1 to 65535: the port of the admin web. |
| `admin_bind` | IP address the admin web listens on: `0.0.0.0` (every interface) or `127.0.0.1` (this computer only). |
| `logging_enabled` | Boolean. |
| `logging_dir` | Folder for logs, inside the program folder (`logs`, `logs/site-a`). An absolute path or `..` is `400`. |

They apply after DotSIP restarts; the answer says so in `applies`. Every refusal of `PATCH /v1/settings` carries `field`, and an unknown field lists the allowed ones.

## Recordings as files

`GET /v1/recordings` ([call-control.md](call-control.md)) lists recordings that are running now. Finished recordings are files:

| Path | Meaning |
| --- | --- |
| `GET /v1/recordings/files` | Finished recordings, newest first. `?source=calls` (default; recordings started over the API, folder `recordings_root`) or `?source=agent` (recordings of AI agent calls, folder `agent_recording_folder`; `404` when none is set). `?folder=2026-11-17` narrows to one folder. `?limit=` 1 to 2000, default 200. |
| `GET /v1/recordings/file?path=...` | Downloads one file (`audio/wav`). `path` is exactly the `path` from the list. `?source=` as above. |

```json
{ "ok": true, "source": "calls", "items": [
  { "path": "2026-11-17/call-101530-a1b2c3d4.wav", "bytes": 1843244, "modified_at": "2026-11-17T10:16:02Z" }
] }
```

Only `.wav` files inside the recordings folder can be read: a `path` with `..`, a drive letter or a leading `/` is `400`, a file that does not exist is `404`.
