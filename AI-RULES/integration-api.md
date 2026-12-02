# Integration API

An external program calls the port of an active API key. A complete client, with a body for every create, is in [api-client.md](api-client.md). The server DotSIP calls back is in [api-server.md](api-server.md). Select the transport in the API key editor: loopback HTTP behind an optional TLS proxy, direct HTTPS, or explicitly accepted trusted-network HTTP. The admin site on port 9080 is a browser UI and does not accept this token.

The operator creates the API key in the admin section API, turns it on, and copies the secret shown on that page. This API cannot create or change API keys, admin users, or the license. The operator does that in the admin UI. The full list of what the API can and cannot change is in [agent-handbook.md](agent-handbook.md). The secret stays on the page until the operator hides it. The external program stores that copy and sends it on every request. After it is hidden, the program cannot read it back. Do not try to recover it from the database. A new secret is the admin action **New secret**.

`127.0.0.1` accepts clients on this computer. `0.0.0.0` accepts clients that can reach the port. The firewall then filters those peers.

Each key has its own port, bind address, and firewall. Two active keys may share a bind and a port; both tokens work there. A key whose bind differs gets its own listener. Disabling the last key on a bind and port stops that listener.

Keys sharing a bind and port must select the same transport. `loopback` permits
HTTP only on `127.0.0.1`; a wildcard bind is blocked until the operator selects
`tls` or explicitly accepts `trusted-http`. TLS uses the administration
certificate in `config/tls`; clients must trust the correct certificate/CA,
not disable certificate verification. Direct TLS is
`https://<host>:<key port>`. Changing transport restarts that listener without
rotating its token. Legacy wildcard HTTP is not automatically approved.
Trusted HTTP is only for a protected network/tunnel and exposes reusable
credentials otherwise. Forwarded-IP headers are not implicitly trusted.

## Request an external program sends

`Content-Type` is `application/json` when the method has a JSON body: create, patch, the enabled switch, and originate. GET and DELETE send no body.

```http
POST /v1/calls/originate HTTP/1.1
Host: <host>:<key port>
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"to":"+421901234567","extension":"101","sip_account":"trunk","behavior":"incoming"}
```

The same token may be sent as `X-Api-Key: dsk_the-copied-secret` instead of the Bearer line. A list is `GET /v1/extensions` with the same header and no body. Create, patch, and the enabled switch send a JSON object. Delete sends no body.

A successful call returns JSON with `"ok": true`. Create returns `201` and `{ "ok": true, "item": { ... } }`. Originate returns `201` and `{ "ok": true, "call_id": "<id>" }`.

## Auth

Every path below requires one of:

| Header | Value |
| --- | --- |
| `Authorization` | `Bearer <token>` |
| `X-Api-Key` | `<token>` |

The token must belong to an enabled key whose port and bind are the listener that accepted the connection.

The peer address is checked against that key's firewall. The firewall is a comma-separated list of CIDR blocks. An address without a slash is one host (`/32` or `/128`). An empty firewall allows every peer that reached the port. `127.0.0.1/32` allows only this computer. An IPv4-mapped IPv6 address is compared as IPv4.

| Result | Body |
| --- | --- |
| Missing or unknown token, or token for another port or bind | `401` `{ "ok": false, "error": "unauthorized" }` |
| Token matches, peer is outside the firewall, or the key's scopes do not include this operation | `403` `{ "ok": false, "error": "forbidden" }` |
| Body is not a JSON object | `400` `{ "ok": false, "error": "json", "message": "The body must be one JSON object." }` |
| Unknown id | `404` `{ "ok": false, "error": "not found" }` |
| Runtime is not running, for originate | `503` `{ "ok": false, "error": "runtime" }` |

Success bodies are `{ "ok": true, ... }`. Create returns `201`. A duplicate id returns `409`.

The short codes (`unauthorized`, `forbidden`, `json`, `body`, `rate`, `not found`, `runtime`, `transport`) come with `message`, the same thing as a sentence. Other errors are a sentence in `error`; the paths in [system-api.md](system-api.md) add `field`, the name of the field that is wrong.

### Scopes

An empty scope list cannot call the API. `*` allows every operation on this port. A key with scopes listed can call only those operations:

| Scope | Paths |
| --- | --- |
| `config:read` | GET of extensions, SIP accounts, routes, groups, rights, agents, tools, routers, models, reasoning efforts and settings. Also the SIP account test and detect, and reading the paths of [system-api.md](system-api.md) |
| `config:write` | POST, PATCH, and DELETE of extensions, routes, groups, rights, agents, models and reasoning efforts, including the extension enabled switch, and `PATCH /v1/settings` |
| `tools:write` | POST, PATCH, and DELETE of tools and routers |
| `credentials:write` | POST, PATCH, and DELETE of SIP accounts, including the SIP enabled switch. Storing or removing a key also requires this scope in addition to `config:write`: `api_key` on a model, `voice_api_key` on an agent |
| `calls:originate` | `POST /v1/calls/originate` |
| `calls:control` | `GET /v1/callbacks` and `POST /v1/callbacks/{job_id}/cancel`. Also every path in [call-control.md](call-control.md): `/v1/calls`, `/v1/calls/{call_id}` and below, `/v1/rooms` and below, and `/v1/events` |

`system:write` is required to change the SIP settings, the firewalls, languages, built-in prompts and the program settings (`web_port`, `admin_bind`, `logging_*`); see [system-api.md](system-api.md). `config:write` does not include it.

`recordings:read` is required by `GET /v1/history`, `GET /v1/history/{call_id}`, `GET /v1/recordings/files`, `GET /v1/recordings/file` and `GET /v1/calls/{call_id}/transcript`: what was said on a call is as private as its recording. Without it the event `call.transcript` arrives with `"text": null` and `"redacted": true` ([call-transcription.md](call-transcription.md)). A body larger than 64 KB returns `413` `{ "ok": false, "error": "body" }`. More than 120 requests from one key in 60 seconds returns `429` `{ "ok": false, "error": "rate" }`. Originate and the paths in [call-control.md](call-control.md) do not count against that limit. They share their own allowance of 6000 requests from one key in 60 seconds. The same originate idempotency key with a different body returns `409`.

## Callbacks

`GET /v1/callbacks` returns the open callback jobs as `items`. Each item has `job_id`, `parent_call_id`, `state`, `dial`, `attempts`, `max_attempts`, `delay_seconds`, `route_id`, and `sip_account_id`. Finished jobs are not listed.

`POST /v1/callbacks/{job_id}/cancel` marks that job `cancelled` and hangs up a leg that is already dialing. The body is empty. An unknown or already finished job is `404` `{ "ok": false, "error": "not found" }`. A second cancel of the same job is the same 404.

## Originate

`POST /v1/calls/originate`

| Field | Aliases | Required | Meaning |
| --- | --- | --- | --- |
| `to` | `number` | yes | Destination: a number, or the `user` of an extension. DotSIP removes every character that is not a digit or `+`, without an error; at least 3 characters must remain, otherwise `400`. So an extension whose `user` has letters cannot be called with originate: `desk7` becomes `7` and is refused, `agent101` becomes `101` and calls whatever answers to `101`. Give a phone you want to ring from a program a `user` of 3 to 16 digits. |
| `extension` | `from` | one of extension or `sip_account` | Extension user. No handset has to be registered. It is the SIP From user. To ring one of DotSIP's own phones, send its `user` as `to` and as `extension`, with `behavior` `none` (as in [call-transcription.md](call-transcription.md), section Recipe). |
| `sip_account` | `sip` | one of extension or `sip_account` | Outgoing SIP channel id. Omitted uses the first enabled outgoing channel. |
| `caller` |  | when there is no extension | Number placed in SIP From. Same digit rules as `to`. |
| `caller_id` |  | no | Display name in SIP From, max 80 printable characters. Quotes and brackets are removed. Empty uses the extension's display name, then the From user. |
| `behavior` | `as` | no | `incoming` (default), `outbound`, or `none`. `bypass`, `skip`, and `off` mean `none`. |
| `route` | `router` | no | Call-route id. When set, it replaces the default route for the behaviour. |
| `recording` |  | no | Object from [recording.md](recording.md). |
| `transcribe`, `room_transcribe` |  | no | `true` or `{ "language": "sk" }`: transcribe what this call says, or everyone who talks in its room. See [call-transcription.md](call-transcription.md). |
| `idempotency_key` | `invocation_id` | no | Same key and the same body returns the first call. The same key with a different body returns `409`. This JSON field is not the `Idempotency-Key` header DotSIP sends to a tool endpoint. |

`outbound` without an extension is rejected. Identifiers must be non-empty, at most 64 characters, and contain no spaces.

After the far end answers, DotSIP POSTs [route-decision.md](route-decision.md) unless the chosen route id is empty.

| `behavior` | `route` | Route that runs | Direction in that POST |
| --- | --- | --- | --- |
| `incoming` | set | That id | `inbound`. `caller.number` is `to`. `dialed` is the extension or `caller`. |
| `incoming` | omitted | SIP channel inbound route, else `route-tools` if that row exists | same |
| `outbound` | set | That id | `outbound`. `caller.number` is the extension. `dialed` is `to`. Groups are the extension's groups. |
| `outbound` | omitted | The extension's outbound route. If that is empty, the call is not placed | same |
| `none` | omitted | No route POST. The answered call stays up |  |
| `none` | set | That id, direction `inbound` | `incoming` shape |

`incoming` with no inbound route and no `route-tools` row is rejected before dialing. An explicit `route` that does not exist is rejected before dialing. A SIP channel that is missing, disabled, or not outgoing is rejected before dialing.

```json
{
  "to": "+421901234567",
  "extension": "101",
  "sip_account": "trunk",
  "caller_id": "Front desk",
  "behavior": "incoming"
}
```

```json
{
  "to": "+421901234567",
  "extension": "101",
  "behavior": "outbound"
}
```

```json
{
  "to": "+421901234567",
  "sip_account": "trunk",
  "caller": "0902123456",
  "behavior": "none"
}
```

`201` body: `{ "ok": true, "call_id": "<id>" }`.

## Extensions

Passwords are never returned. `has_password` is a boolean. A change answers `sip_apply` `applied`; what that does to the running SIP side is in the section What a change of extensions or SIP settings does, below.

`GET /v1/extensions` returns `{ "ok": true, "items": [ ... ] }`.

`GET /v1/extensions/{user}` returns `{ "ok": true, "item": { ... } }`.

Item fields: `user`, `display_name`, `enabled`, `outbound_route`, `caller_id_name`, `caller_id_number`, `has_password`, and `acl`. `acl` is the effective allow and deny list. It contains no password.

`POST /v1/extensions` creates. `user` is required: 1 to 64 characters from letters, digits, `.`, `_` and `-`. Use 3 to 16 digits: the admin accepts only digits (1 to 16), and an originate can ring only a `user` of digits (`to` in Originate). A duplicate is `409`.

| Field | On create | On `PATCH /v1/extensions/{user}` |
| --- | --- | --- |
| `display_name` | Defaults to `user` | Omitted keeps the current name |
| `password` | Required when `enabled` is true | Omitted keeps the stored secret |
| `enabled` | Defaults to true | Omitted keeps the current flag |
| `outbound_route` | Omitted leaves it empty | Omitted leaves it unchanged. Empty string clears it |
| `ua_allow` | Optional | Omitted keeps the current value |
| `caller_id_name` | Optional. Name the called party sees when this extension calls, at most 80 characters; quotes and angle brackets are removed | Omitted keeps it. Empty clears it |
| `caller_id_number` | Optional. Number shown when this extension calls out through a SIP channel: digits, optional leading `+`, at most 20. Anything else is `400` | Omitted keeps it. Empty clears it |
| `expires_min`, `expires_max` | Optional positive range | Omitted keeps the current range |
| `acl` | Optional list of `{ "cidr", "action", "enabled" }` | Omitted keeps the current allow and deny rules. An empty list clears them. `POST /v1/extensions/{user}/enabled` changes only `enabled` |

`GET /v1/extensions/{user}` sends `ETag`. `PATCH`, `DELETE`, and `POST /v1/extensions/{user}/enabled` require that value in `If-Match`. The value is in double quotes, for example `ETag: "7001:2:2026-12-01T17:25:29+00:00"`; send it back exactly as received, quotes included: `If-Match: "7001:2:2026-12-01T17:25:29+00:00"`. The value without its quotes does not match and is `412`. A missing header is `428` with `if-match`. A stale header is `412` with `conflict` and the extension stays as it was. Both carry `message`. Read the header from a `GET`; `HEAD` is not served. The answers to `POST /v1/extensions`, `PATCH` and the enabled switch carry the new `ETag` too.

`POST /v1/extensions/{user}/enabled` body `{ "enabled": true }` or `{ "enabled": false }`.

`DELETE /v1/extensions/{user}` removes the extension. `{ "ok": true }`.

To pause an extension without deleting it, `POST /v1/extensions/{user}/enabled` with `{ "enabled": false }`. Its phone can no longer register or call; every setting stays. `{ "enabled": true }` brings it back.

### What to enter in a softphone

A softphone (Zoiper, MicroSIP) or a desk phone registers to DotSIP as one extension. Verified on 1 December 2026 with DotSIP 0.2.0: a Zoiper softphone on another computer of the same network registered as extension `7001` and took calls; the installation had one SIP account on UDP port 5060 and `phones_port` `null`.

| Softphone field | Value |
| --- | --- |
| Domain, server or host | The LAN address of the computer DotSIP runs on, for example `192.168.1.20`. A softphone on that same computer may use `127.0.0.1` ([call-control.md](call-control.md), What the SIP side does) |
| Port | `phones_port` of `GET /v1/sip-settings`. When it is `null`: the `local_port` of the SIP account that takes incoming calls, `5060` unless it was changed; `5060` on an installation with no SIP account. With several incoming SIP accounts, set `phones_port`, so the port is one you know |
| Transport | UDP. A `phones_port` of its own takes UDP only |
| User name, authentication user | The extension's `user`, for example `7001` |
| Password | The extension's `password` |
| Realm, authentication realm | `avs`, when the phone asks for one. That is the realm in the `401` answer of DotSIP's registrar on the tested installation, and the tested Zoiper had it entered |

Before the phone can register:

1. `registrar_enabled` is `true` in `GET /v1/sip-settings`. It is `false` on a new installation; set it with `PATCH /v1/sip-settings` (scope `system:write`).
2. The extension exists, `enabled` is `true`, and it has a password.
3. The SIP firewall lets the phone's address in, when it has an allow list (`GET /v1/firewall/sip`, [system-api.md](system-api.md)).

A SIP account is not needed for extensions alone. From version 0.2.2, with the registrar on and no enabled SIP account, DotSIP runs as an internal exchange: the phones register on `phones_port`, UDP `5060` when it is `null`. Never create a made-up SIP account only to get phones registered. `POST /v1/calls/originate` with an extension in `to` reaches the phone without a SIP account; with an outside number in `to` it answers `400` and `"error": "Nie je zapnutý odchádzajúci SIP kanál."` (no outgoing SIP account is on), because calls to outside numbers need a SIP account. Verified on 2 December 2026 with 0.2.2: registration, `GET /v1/phones/{user}`, and both originate requests; a conversation between two phones on such an installation was not part of that test.

The phones' registrar listens to the sources of the SIP firewall's allow list (`GET /v1/firewall/sip`) as it was when telephony started; after a change of that list, restart telephony (a change of `registrar_enabled` or `phones_port` does it).

Then `GET /v1/phones/{user}` ([call-control.md](call-control.md), section Is a phone registered) answers `"registered": true`.

### What a change of extensions or SIP settings does

A change of an extension (create, change, enable or disable, delete, clone) is handed to the running SIP side, and calls that are up stay up. When that cannot be done, DotSIP restarts its SIP side instead. A change of the SIP settings (`registrar_enabled`, `phones_port`, the incoming accounts) reloads the SIP side; on an installation with one SIP account that is a restart of the SIP helper. When a call is up, the answer says `pending_drain` and the reload waits until the calls end.

Seen on the tested installation (one SIP account, 1 December 2026): creating the extension `7001` and switching `registrar_enabled` on each restarted the SIP helper, a new process, although the answers said `sip_apply` `applied`. After such a restart:

- the event log starts again at `seq` 1: a reader of `GET /v1/events` gets `"lost": true` and reads `GET /v1/calls` and `GET /v1/rooms` again ([call-control.md](call-control.md), section Events);
- `GET /v1/phones/{user}` can answer `502` `status_unavailable` for a moment, while the SIP side starts: ask again after a second;
- phones that were registered stay registered ([call-control.md](call-control.md), section After a restart or a crash).

So create extensions and switch the registrar when no call is up, before the first call of the day, and wait until `GET /v1/phones/{user}` answers `200` before you place calls.

### Clone an extension

`POST /v1/extensions/{user}/clone` creates a new extension with every setting of `{user}`: outbound route, caller ID name and number, allowed user agents, codecs, registration times, the allow and deny list, and its groups. The body names the new extension and may override any field:

```http
POST /v1/extensions/101/clone HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"user": "102", "display_name": "Desk 2", "password": "a-new-strong-password"}
```

`201` with the new `item`. The password is never copied: without `password` the clone is created with `enabled` false, ready to get one. `409` when the new `user` exists, `404` when `{user}` does not. No `If-Match` is needed.

An enabled extension with no password is `400`.

## SIP channels

`GET /v1/sip-accounts` and `GET /v1/sip-accounts/{account_id}`.

Creating, changing, enabling, or deleting a SIP channel reloads registration. `sip_apply` is `applied` when no call is up, and `pending_drain` when a call must finish on the current registration first.

Item fields: `account_id`, `display_name`, `enabled`, `incoming`, `outgoing`, `registrar_uri`, `account_uri`, `username`, `realm`, `transport`, `srtp`, `tls` (`verify_hostname`, `server_name`, `ca_file`), `local_port`, `transfer_uri_template`, `inbound_route`, `has_password`. The password is not returned.

`POST /v1/sip-accounts` creates. `account_id` is lowercase letters, digits, and hyphens, max 64. A duplicate is `409`.

Required on create: `account_id`, `display_name`, `registrar_uri`, `account_uri`, `username`, `realm`, `transfer_uri_template`. URIs start with `sip:` or `sips:`. The transfer template contains only the placeholder `{extension}`.

Optional, with these defaults when omitted: `enabled` true, `incoming` true, `outgoing` true, `transport` `udp`, `srtp` `optional`, `tls` `{"verify_hostname": true, "server_name": null, "ca_file": null}`, `local_port` `5060`, `inbound_route` empty, `proxy_uri` null, `password` empty.

`user_agent` (optional) is what the account calls itself in SIP (`User-Agent`), 1 to 80 printable ASCII characters; `null` uses the global one from `/v1/sip-settings`, by default `DotSIP/<version>`.

`transport` is `udp`, `tcp` or `tls`. With `tls` and no port in `registrar_uri` DotSIP connects to 5061. `srtp`: `optional` uses encrypted audio when the provider offers it, `required` offers only encrypted audio and refuses a provider call without it, `disabled` never encrypts. `tls` may hold only `verify_hostname`, `server_name` and `ca_file`; send only the keys you change. A TLS client certificate is not supported. Codecs default to `PCMA/8000` and `PCMU/8000`. RTP defaults to 40000–40100.

`PATCH /v1/sip-accounts/{account_id}` accepts the same fields. Omitted fields stay as stored. `account_id` in the body does not rename the row. A new non-empty `password` replaces the secret. An empty `password` keeps it.

`POST /v1/sip-accounts/{account_id}/enabled` body `{ "enabled": true }` or `{ "enabled": false }`.

`DELETE /v1/sip-accounts/{account_id}` removes the channel.

Creating, changing, enabling, or deleting a SIP channel through this API reloads registration. The external program does not restart DotSIP for that.

A validation failure is `400` with the field and the validator message in `error`, for example `"realm: Field required"`.

### Detect a provider's settings before creating the account

`POST /v1/sip-accounts/detect` finds what a provider wants before you create the account. `POST /v1/sip-accounts/{id}/detect` does the same for a saved account with its stored password; send `{}`. Both need `config:read`, store nothing and change nothing.

| Field | Required | Meaning |
| --- | --- | --- |
| `host` | yes | The provider's server: `sips.provider.example`, `sip:sips.provider.example:5061` or `host:port` |
| `username` | yes | The login name |
| `password` | | Without it only the transports are found, no login is tried |
| `port` | | A port to try first on every transport, besides 5060 and 5061 |
| `account_uri` | | Defaults to `sip:<username>@<host>` |

DotSIP knocks on TLS 5061, UDP 5060 and TCP 5060 (and the given port) with a REGISTER that carries no password. That tells which transport answers, the realm, the server software, whether the TLS certificate is trusted, and the public address the provider sees. Then it tries one login on the best transport: trusted TLS first, then UDP, then TCP. After a refused password it stops, so the provider does not lock the account. A successful test login is removed again.

```bash
curl -s -X POST http://127.0.0.1:19555/v1/sip-accounts/detect \
  -H "Authorization: Bearer dsk_your_key" -H "Content-Type: application/json" \
  -d '{"host": "sip.provider.example", "username": "0212345678", "password": "provider-password"}'
```

```json
{"ok": true, "item": {
  "host": "sip.provider.example", "address": "198.51.100.10", "result": "registered",
  "summary": "Registration succeeded over TLS on port 5061. The suggested settings work.",
  "attempts": [
    {"transport": "tls", "port": 5061, "reachable": true, "answer": 401, "realm": "sip.provider.example",
     "server": "Kamailio", "tls_certificate": "trusted", "detail": "",
     "public_address": "203.0.113.7:60857", "local_address": "192.168.1.20:60857"},
    {"transport": "udp", "port": 5060, "reachable": true, "answer": 401, "realm": "sip.provider.example",
     "server": "Kamailio", "tls_certificate": "", "detail": "", "public_address": "203.0.113.7:58658",
     "local_address": "192.168.1.20:58658"}],
  "registration": {"transport": "tls", "port": 5061, "registered": true, "result": "registered",
                   "summary": "Registration succeeded."},
  "suggested": {"registrar_uri": "sip:sip.provider.example:5061", "transport": "tls",
                "account_uri": "sip:0212345678@sip.provider.example", "username": "0212345678",
                "realm": "sip.provider.example", "srtp": "optional",
                "tls": {"verify_hostname": true, "server_name": null, "ca_file": null}},
  "notes": [{"code": "nat", "text": "This machine is behind NAT; ..."}],
  "behind_nat": true, "public_address": "203.0.113.7:60857"}}
```

`suggested` can be sent as it is, with `account_id`, `display_name`, `password` and `transfer_uri_template` added, to `POST /v1/sip-accounts`.

| `result` | Meaning |
| --- | --- |
| `registered` | The login worked with the suggested settings |
| `reachable` | The provider answers; no password was given |
| `wrong_password` | The provider answers but refused the password; no further login was tried |
| `unsupported_auth`, `refused`, `no_answer`, `failed` | The login on the best transport failed for that reason; `registration.summary` says more |
| `unreachable` | Nothing answered on UDP, TCP or TLS |
| `dns_failed` | The server name does not resolve |

`400` with `field` when `host` or `username` is missing or `port` is not a number from 1 to 65535. `404` for an unknown account id. The answer comes within about 30 seconds; `504` after 60.

`notes` hold `code` and an English `text`: `nat` (this machine is behind NAT; usually nothing to do), `tls_untrusted` (TLS answers but its certificate is not trusted here or names another server), `ip_authentication` (the provider accepted a registration without a password).


## Routes

`GET /v1/routes`, `GET /v1/routes/{id}`, `POST /v1/routes`, `PATCH /v1/routes/{id}`, `DELETE /v1/routes/{id}`.

| Field | Meaning |
| --- | --- |
| `id` | Required on create. On patch the path id wins. |
| `scheme` | `https`, `http`, `wss`, or `ws`. Anything else becomes `https`. |
| `url` | Required. The route endpoint. |
| `verify_ssl` | Boolean. Omitted on create means true. |
| `timeout_ms` | Integer. A non-digit becomes 5000. |
| `failover_action` | Empty, `hangup`, or `answer`. Omitted on patch keeps the stored value. Anything else is stored as empty. |
| `failover_agent` | Agent id opened when the route request fails and `failover_action` is `answer`. Cleared unless the action is `answer`. Omitted on patch keeps the stored value. |

## Groups

`GET /v1/groups`, `GET /v1/groups/{id}`, `POST /v1/groups`, `PATCH /v1/groups/{id}`, `DELETE /v1/groups/{id}`.

| Field | Meaning |
| --- | --- |
| `id` | Required on create. `all` cannot be changed or deleted. |
| `label` | Name. Omitted on create becomes the id. Omitted on patch keeps the stored name. |
| `members` or `phones` | Array of extension users (`["101", "102"]`), or one comma-separated string. Replaces the membership; an empty list empties the group. Omitted on patch keeps the members. A user that is not an extension is `400` with `field` `members` and nothing is stored. GET returns extension users. |

A built-in group (`builtin` true) cannot be deleted. The response includes `builtin` and `members`.

## Rights

`GET /v1/rights`, `GET /v1/rights/{id}`, `POST /v1/rights`, `PATCH /v1/rights/{id}`, `DELETE /v1/rights/{id}`.

| Field | Meaning |
| --- | --- |
| `id` | Required on create. |
| `label` | Name. |
| `value` | Extra text stored on the rights row. The call uses the right `id`, not this column. |

`is_default` is returned and is not changed by this API.

## Tools

`GET /v1/tools`, `GET /v1/tools/{id}`, `POST /v1/tools`, `PATCH /v1/tools/{id}`, `DELETE /v1/tools/{id}`.

| Field | Meaning |
| --- | --- |
| `id` | Required on create. This is the name the model calls and your server reads in `tool`. |
| `endpoint` | Required. `http://`, `https://`, `ws://`, `wss://`, or `builtin://`. Anything else is `400` with `{"ok": false, "error": "endpoint"}` and the row is not written. `builtin://` marks a tool that DotSIP runs itself; your own tools use the other four. |
| `description` | The text the model that calls the tools reads to decide when to use this tool. Say when to call it, what it does, and what the model says or must not invent afterwards. |
| `parameters` | JSON object or a JSON string. Omitted on create becomes `{}`. A schema the model cannot use is `400` with `{"ok": false, "error": "schema"}` and the row is not written. May contain `x-dotsip-wait`. See [tool-call.md](tool-call.md). |
| `rights` | Array of right ids, or a comma-separated string. Replaces the tool's rights. An id that does not exist is skipped. Create that right first. |

Deleting a tool removes it from agents.

A new installation already has some tools. `end_call` hangs up and is offered on every call; see the end of the section Agents. `escalate`, `send_dtmf` and `transfer_to_phone` are run by DotSIP and have a `builtin://` endpoint ([tools-for-agents.md](tools-for-agents.md)). `list_phones`, `get_phone`, `search_contacts` and `prepare_transfer` are placeholders that point at `http://127.0.0.1:9099/tool`, where nothing listens, and are linked only to `right-5`: do not put them on an agent.

## Tool routers

`GET /v1/routers`, `GET /v1/routers/{id}`, `POST /v1/routers`, `PATCH /v1/routers/{id}`, `DELETE /v1/routers/{id}`.

A router created here is external. `tool-router-builtin` cannot be created, changed, or deleted. Any other built-in row cannot be deleted.

| Field | Meaning |
| --- | --- |
| `id` | Required on create. Not `tool-router-builtin`. |
| `prompt` | Text sent as `prompt` on [tool-router.md](tool-router.md). |
| `model_id` | Optional. Integer `id` of an `openai_models` row with `role` `responses`, or that row's `model_alias`. Stored as the integer when the row exists. Empty is stored as null. The live call uses the row's alias. With an OpenAI voice the call uses the live model's key; ElevenLabs in delegate mode uses the key stored on this model. Store the OpenAI key on both models. |
| `scheme` | `https`, `http`, `wss`, or `ws`. Anything else is stored empty. On a live call DotSIP uses the router's prompt and text model inside the voice session. Do not expect a live call to POST the router URL. |
| `url` | Router URL. |
| `verify_ssl` | Boolean. Omitted means false. |

The response also has `kind` (`external` or `builtin`) and `builtin`.

## Agents

`GET /v1/agents`, `GET /v1/agents/{id}`, `POST /v1/agents`, `PATCH /v1/agents/{id}`, `DELETE /v1/agents/{id}`.

The agent token is never returned.

| Field | Meaning |
| --- | --- |
| `id` | Required on create. |
| `live_model` | The OpenAI live model: integer `id` of an `openai_models` row with `role` `live`, or that row's `model_alias`. Stored as the integer when the row exists. An OpenAI voice uses that row's alias and API key. An ElevenLabs, Gemini or Grok agent does not use it and can be created without it. |
| `router_id` | Tool router id. Defaults to `tool-router-builtin`. |
| `prompt` | Saved agent prompt. An omitted PATCH keeps it. A changed prompt applies to the next call. What to write: [agent-prompt.md](agent-prompt.md); the short prompt there serves every voice provider. |
| `tool_delivery` | `all` or `open`. Omitted on create is `all`. An omitted PATCH keeps the stored value. |
| `end_call_seconds` | Farewell cap in seconds. Default `4`. A value below 1 is stored as 1, above 30 as 30. An omitted PATCH keeps the stored value. Counted from the confirmed `end_call`: how long the farewell may take to begin. A farewell that has begun plays to its end; 30 seconds after `end_call` DotSIP hangs up in any case. See [ending-a-call.md](ending-a-call.md). |
| `payload` | Extra JSON object or JSON string. Empty becomes `{}`. GET returns it. An omitted PATCH keeps the stored payload. An omitted `live_model` or `router_id` on PATCH also keeps the stored value. |
| `token` | Ignored by the voice session. The OpenAI key is stored on the model. Empty on patch keeps the stored column. |
| `tools` | Array of tool ids, or a comma-separated string. On patch, omitted keeps the current tools. Present, even empty, replaces them. `end_call` does not have to be listed. |
| `voice_provider` | `openai` (default), `elevenlabs`, `gemini` or `grok`. Who hears and speaks on the call. See [voice-providers.md](voice-providers.md). Set when the agent is created. Sending a different value for an existing agent is `409`: create a new agent for another provider. |
| `voice_config` | Object with the provider's settings. OpenAI: `first_message`, `language`. ElevenLabs: `mode` (`delegate` or `direct`), `agent_id`, `voice_id`, `first_message`, `language` and more. Gemini: `model`, `voice`, `language`, `first_message`, `temperature`, `timeout_seconds`. Grok: `model`, `voice`, `language`, `first_message`, `reasoning_effort`, `vad_threshold`, `silence_duration_ms`, `prefix_padding_ms`, `speed`, `timeout_seconds`. A key the provider does not have is `400`, for example `voice_config has keys the openai voice does not accept: voice. Accepted keys: first_message, language.`: `error` names the unknown keys and the accepted ones, and nothing is stored. A PATCH replaces the whole object. Every field is in [voice-providers.md](voice-providers.md). |
| `voice_api_key` | The API key of the voice provider (ElevenLabs, Google or xAI). Write-only; needs the scope `credentials:write`. GET returns `has_voice_api_key` instead. `delete_voice_api_key` `true` removes it. |

Saving an ElevenLabs agent also sets up the agent in the ElevenLabs account, and the answer carries `voice_setup` with the result. `POST /v1/agents/{id}/voice-setup` runs that set-up by itself. Both are described in [voice-providers.md](voice-providers.md).

Every agent can hang up. `end_call` is offered on every call, whatever the agent's `tools` list and whatever right the route gave. DotSIP confirms it itself and nothing is sent to your server: the model calls `end_call`, the farewell is played, and DotSIP hangs up, at the latest `end_call_seconds` after the tool. A spoken goodbye alone does not end a call. You may point the tool `end_call` at an endpoint of your own (`PATCH /v1/tools/end_call` with `endpoint`, and `end_call` in the agent's `tools`); DotSIP then POSTs the tool call there and hangs up only when the endpoint answers `{"ok": true, "result": {"reason": "goodbye"}}`. The whole subject is [ending-a-call.md](ending-a-call.md).

## Call history and transcripts

`GET /v1/history` lists finished calls, newest first. `GET /v1/history/{call_id}` returns one of them with the text of the conversation. Both need the scope `recordings:read` when the key lists scopes.

| Query on the list | Meaning |
| --- | --- |
| `caller` | Only calls from this number. Digits and `+`. The number is matched as it was received, so send it the way `caller.number` arrived in the route request. |
| `since_seconds` | Only calls that **ended** within this many seconds. `600` is the last ten minutes. |
| `with_transcript` | `1` lists only calls where something was said. A call that rang and was hung up at once is skipped. |
| `limit` | 1 to 100. Default 20. |

Each item has `call_id`, `started_at`, `ended_at` (UTC, cut to the whole second), `direction` (`inbound` or `outbound`), `caller`, `target`, `extension`, `sip_account`, `result`, and `has_transcript`. The list does not carry the steps.

The single call adds `transcript` and `steps`. `transcript` is plain text, one line per turn, each line starting with `Caller:` or `Agent:`, whatever the voice provider and the language of the call. It is empty when transcripts are switched off in the admin under call history, or when nobody spoke. `steps` is the list of tools the call used, in order, each tool call once. Each step is `{ "ts", "kind", "payload" }`: `ts` is the time in UTC, cut to the whole second, and `kind` is the tool id. For a time to a tenth of a second, read `dotsip.log`. An unknown id is `404`.

`result` says how an AI agent's call ended:

| `result` | Meaning |
| --- | --- |
| `hangup` | DotSIP ended the call; the admin's **Call history** shows "DotSIP hung up". When the last step has `kind` `end_call`, the agent ended it. `hangup` also covers other endings by DotSIP, so read the last step |
| `ended` | The other side, usually the caller, hung up |
| `failed` | The agent did not start, for example because the key of the voice provider is missing. `started_at` equals `ended_at` |
| `ringing` | The call was cut before it was answered or finished, for example by a reload of SIP. There is no `ended_at` |

Reading these two fields after a test call is the way to check a setup: [agent-handbook.md](agent-handbook.md), section After the first call.

```http
GET /v1/history?caller=%2B421905123456&since_seconds=600&with_transcript=1&limit=1 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
```

```json
{"ok": true, "items": [{"call_id": "0bc0acc2c46a0f91", "started_at": "2026-11-16T18:23:53+00:00", "ended_at": "2026-11-16T18:24:51+00:00", "direction": "inbound", "caller": "+421905123456", "target": null, "extension": null, "sip_account": "trunk", "result": "ended", "has_transcript": true}]}
```

The transcript is written when the call ends. A call that is still open is in `GET /v1/calls`, not here. The recipe that uses this to continue a dropped call is in [call-personalization.md](call-personalization.md).

## Models

`GET /v1/models`, `POST /v1/models`, `GET /v1/models/{id}`, `PATCH /v1/models/{id}`, `DELETE /v1/models/{id}`. `{id}` is the integer `id` or the `model_alias`.

Every model belongs to one provider. OpenAI: a `live` model speaks on an OpenAI voice, a `responses` model is the text model of a tool router and of ElevenLabs in delegate mode. Gemini: the `live` model of a Gemini agent (`voice_config.model`). ElevenLabs: the conversation model of an ElevenLabs agent (`voice_config.conversation_llm`). Grok: the `live` model of a Grok agent (`voice_config.model`); a new installation has `grok-voice-3.0`. `GET /v1/models?provider=gemini` lists the models of one provider: exactly what the admin offers an agent with that voice provider.

| Field | Meaning |
| --- | --- |
| `provider` | `openai` (default), `gemini`, `elevenlabs` or `grok`. Another value is `400`: `provider must be openai, gemini, elevenlabs or grok.` |
| `model_alias` | The model name at the provider, for example `gpt-live-1`, `gemini-3.8-live`, `gpt-4o-mini`. Letters, digits and `. _ - : /`, at most 100. Required on create. |
| `display_name` | Name shown in the admin. Defaults to `model_alias`. |
| `role` | OpenAI: `live`, `responses` or `transcribe`. Gemini, ElevenLabs and Grok: only `live`. Required on create. |
| `enabled` | Boolean. A disabled model is not offered to agents. Default `true`. |
| `supports_tools`, `supports_reasoning`, `supports_temperature`, `supports_top_p`, `supports_frequency_penalty`, `supports_presence_penalty` | Booleans: what DotSIP may send to this model. A `responses` model used by a tool router needs `supports_tools` true. |
| `reasoning_efforts` | List of the effort names this model accepts, for example `["none", "low", "medium", "high"]`, at most 16. Every name must be in the shared list `/v1/reasoning-efforts`, otherwise `400`. Empty: the model has no reasoning. When sent without `supports_reasoning`, `supports_reasoning` becomes true exactly when the list is not empty. |
| `default_reasoning_effort` | One of `reasoning_efforts`, or `null` to send none. A value that is not in the list is `400`. Sent to OpenAI only when `supports_reasoning` is true. |
| `extra_json` | Object with extra sampling values; only keys the flags above allow are kept. |
| `sort_order` | Integer, order in lists. |
| `api_key` | The OpenAI key of this model. Write-only. Needs the scope `credentials:write`. GET returns `has_api_key` instead. Gemini, ElevenLabs and Grok keys are on the agent (`voice_api_key`), not on the model. |
| `delete_api_key` | `true` removes the stored key. Needs `credentials:write`. |

GET also returns `id` and `builtin`. A built-in model cannot be deleted, only disabled. A model that an agent uses as `live_model` cannot be deleted: `409` names the agents.

```http
POST /v1/models HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"model_alias": "gpt-live-1", "display_name": "Live", "role": "live", "api_key": "sk-..."}
```

`201` `{ "ok": true, "item": { "id": 3, "model_alias": "gpt-live-1", "role": "live", "has_api_key": true, ... } }`. Use `"live_model": "3"` on an agent.

Store the key on a model that exists, with its numeric `id` in the path:

```http
PATCH /v1/models/3 HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"api_key": "sk-..."}
```

`200` with the item and `"has_api_key": true`. An OpenAI agent needs the key on its `live` model and on the `responses` model of its tool router. An agent whose model has no key is not refused when it is created: the call rings and drops, and the log has `model.account agent=<id> missing_key` (from version 0.2.1 written only for an agent with `voice_provider` `openai`). Check `has_api_key` before the first call. An ElevenLabs, Gemini or Grok agent has its key on the agent: check `has_voice_api_key`.

## Reasoning efforts

`GET /v1/reasoning-efforts`, `POST /v1/reasoning-efforts`, `GET /v1/reasoning-efforts/{name}`, `PATCH /v1/reasoning-efforts/{name}`, `DELETE /v1/reasoning-efforts/{name}`. Scopes: `config:read`, `config:write` to change.

One shared list of effort names for every model and provider. Built in: `none`, `minimal`, `low`, `medium`, `high`.

| Field | Meaning |
| --- | --- |
| `name` | The name sent to the provider. Lower-case letters, digits, `-` and `_`, at most 32. Set on create, never changed. |
| `label` | Text shown in the admin. Optional, at most 80. The only field `PATCH` changes. |
| `builtin` | Read only. A built-in effort cannot be deleted. |
| `used_by` | Read only. Display names of the models that list this effort or have it as `default_reasoning_effort`. |
| `sort_order` | Read only. Order in lists. |

```http
POST /v1/reasoning-efforts HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"name": "xhigh", "label": "Extra high"}
```

`201` with the item. The same name again is `409`. `DELETE` is `409` for a built-in effort and for an effort a model uses; the error names the models. Remove the effort from those models (`PATCH /v1/models/{id}`), then delete it.

## Settings

`GET /v1/settings` returns the settings an integration may change. `PATCH /v1/settings` changes only the fields sent. An unknown field, a wrong type or a refused value is `400`, and nothing is changed then, not even the valid fields of the same request. The program settings `web_port`, `admin_bind`, `logging_enabled` and `logging_dir` are described in [system-api.md](system-api.md).

| Field | Meaning | When it applies |
| --- | --- | --- |
| `rtp_follow_source` | Boolean, default `true`. Send call audio to where it really comes from (NAT). | After a DotSIP restart |
| `loopback_is_local` | Boolean, default `true`. `127.0.0.1` and this computer's own LAN address are one peer. | After a DotSIP restart |
| `recordings_root` | Absolute folder for call-center recordings ([call-recording.md](call-recording.md)). Empty is the default folder. | Next recording |
| `recordings_format` | `pcm16` or `alaw`. | Next recording |
| `recordings_after_command_set` | Read only. `true` when the admin has set a command to run after each recording. The command itself is set only in the admin: it runs a program on the DotSIP computer, so no API key may set it. Sending `recordings_after_command` is `403`. | |
| `agent_recording_enabled` | Boolean. Record every AI agent call ([recording.md](recording.md)). | Next call |
| `agent_recording_folder` | Folder for those recordings. | Next call |
| `history_transcripts` | Boolean. Store what was said in the call history. | Next call |
| `history_retention` | `keep` (keep all) or `n` (keep the newest `history_retention_n` calls). | Next call |
| `history_retention_n` | Whole number from 1, with `history_retention` `n`. | Next call |
| `transcription_model` | Alias of an enabled OpenAI model with `role` `transcribe`, for [call-transcription.md](call-transcription.md). Empty: the first such model. | Next transcription |
| `transcription_language` | Language code of the calls, for example `sk`. Empty: the model detects it. | Next transcription |
| `transcription_max_streams` | Whole number 1 to 500: transcriptions that may run at once. Default `20`. | Next transcription |
| `transcription_delay` | Empty, `minimal`, `low`, `medium`, `high` or `xhigh`. | Next transcription |
| `transcription_ready` | Read only. `true` when the transcription model has an API key. | |

```http
PATCH /v1/settings HTTP/1.1
Authorization: Bearer dsk_the-copied-secret
Content-Type: application/json

{"recordings_format": "alaw", "history_retention": "n", "history_retention_n": 5000}
```

`200` `{ "ok": true, "item": { ...all settings after the change... } }`. The admin's port and bind and its logging are the four program settings of [system-api.md](system-api.md) and need the scope `system:write`. The web firewall is `/v1/firewall/web`, in the same document.

## Ids in paths

`user`, route id, group id, right id, tool id, router id, and agent id are 1 to 64 characters from `A-Z`, `a-z`, `0-9`, `.`, `_`, `-`. SIP channel ids follow the stricter lowercase rule above.
