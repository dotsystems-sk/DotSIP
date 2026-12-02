# SQLite for AI agents

This file is for an agent that configures DotSIP by writing rows. Use it only when no API key exists yet: the integration API checks every value, and these inserts check nothing. It is not a way to read secrets. How a live call uses those rows, which model sees the tool descriptions, and how to shape many tools, is in [call-flow.md](call-flow.md).

The database file is `data/dotsip.sqlite` in the application folder, beside the program. If `dotsip.sqlite-wal` sits beside it, leave that file in place while the program is running. Open the database with foreign keys on.

Do not `SELECT` or print these, and do not invent rows in them:

| Leave alone | Why |
| --- | --- |
| `secrets` | Encrypted. A plaintext password written here does not work. |
| `admin_users`, `admin_backup_codes` | Admin login. A SQL insert cannot create a working login. Use the admin UI, or put the first password on the first line of `password.set` beside the program. That file applies only until the admin finishes two-factor setup, and only for the user `admin`. |
| `api_keys.token_hash` | Not the token the client sends. Create keys in the admin UI. |
| `agents.token` | Not the OpenAI key. Leave it empty. The key is the encrypted secret on the model row; store it with `PATCH /v1/models/{id}` or in the admin. |

Routes, tools, agents, groups, and `phones.outbound_route` are read when a call starts. A new SIP channel registers when DotSIP starts, so restart after inserting or changing `sip_accounts`.

`extension_profile` is not the inbound or outbound route. Outbound route is `phones.outbound_route`. Inbound route is `sip_accounts.extras_json` key `inbound_route`. Do not insert `extension_profile`. A transfer looks there first: if a row matches, its `number` is dialed instead of `phones.user`.

Group `all` starts with no members. The seeded placeholder tools (`list_phones`, `get_phone`, `search_contacts`, `prepare_transfer`) are linked only to `right-5`. `end_call` is offered on every call, whatever its rights rows say. WAV files played by a route `play` live in `data/media/` next to this database. The OpenAI key is stored on the model, with `PATCH /v1/models/{id}` and `api_key` or in the admin. These tables cannot store it.

## Order

Write in this order so foreign keys succeed.

1. `rights` if you need a new right. `right-1` through `right-5` already exist. `right-1` is the default.
2. `call_routes`.
3. `sip_accounts`. Put `inbound_route` and `allowed_source_cidrs` inside `extras_json`. `sip_account_extras` and `sip_acl` are not read.
4. `phones`. Put `outbound_route` on the phone row. `phone_acl` is optional. With no allow rows, registration uses `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`.
5. `phone_groups`, then `phone_group_members`. `phone_id` in the member row is the extension user string, the same value as `phones.user`.
6. `catalog_tools`, then `catalog_tool_rights`.
7. `tool_routers` when you need an external router. Do not insert another row with `builtin` 1. `tool-router-builtin` already exists.
8. `agents`, then `agent_tools`. `agents.router_id` must already exist.
9. Optional `settings` rows for whole-call recording.

After the rows exist, set SIP and extension passwords with the integration API in [integration-api.md](integration-api.md). That is the only supported way to store a password.

An external application does not open this database to place calls or to read the API secret. It sends HTTP to the key port, as that document describes. `api_keys.token_hash` is not a token it can send.

## Rights

```sql
INSERT INTO rights(id, label, value, is_default)
VALUES ('right-staff', 'Staff', 'staff', 0);
```

| Column | Rule |
| --- | --- |
| `id` | Text id sent on the call, for example `right-3`. |
| `label` | Name shown in admin. |
| `value` | Extra text stored on the rights row. The call uses the rights `id`, not this column. |
| `is_default` | `1` on at most one row. Do not flip the seeded default unless the operator asked. |

A route response assigns a right with the agent command field `rights`. A tool result cannot change it.

## Call routes

```sql
INSERT INTO call_routes(id, scheme, url, verify_ssl, timeout_ms)
VALUES ('route-day', 'https', 'https://app.example.com/dotsip/route', 1, 5000);
```

| Column | Allowed |
| --- | --- |
| `id` | Text, max 64. `route-tools` is the fallback and already exists. |
| `scheme` | `https`, `http`, `wss`, `ws`. |
| `url` | Endpoint that receives [route-decision.md](route-decision.md). |
| `verify_ssl` | `1` or `0`. Use `0` for `http` and `ws`. |
| `timeout_ms` | Milliseconds. `5000` is the usual value. |

Which id is called is in [route-decision.md](route-decision.md). Point `phones.outbound_route` and `extras_json.inbound_route` at an id that exists in this table.

## SIP channel

`account_id` is lowercase letters, digits, and single hyphens. No leading or trailing hyphen. Max 64. Example: `trunk-main`.

`transfer_uri_template` must start with `sip:` or `sips:` and contain only the placeholder `{extension}`.

`extras_json` must be one JSON object. The live inbound route is the string `inbound_route` inside it. Empty string means "no inbound override", so the call uses `route-tools`.

```sql
INSERT INTO sip_accounts(
  account_id, display_name, enabled, incoming, outgoing, mode,
  registrar_uri, account_uri, username, password_env, realm, proxy_uri,
  transport, local_port, transfer_uri_template, extras_json, revision, updated_at
) VALUES (
  'trunk-main', 'Main trunk', 1, 1, 1, 'register',
  'sip:pbx.example', 'sip:trunk@pbx.example', 'trunk', NULL, 'pbx.example', NULL,
  'udp', 5060, 'sip:{extension}@pbx.example',
  '{"inbound_route":"route-day","tls":{"verify_hostname":false,"ca_file":null,"server_name":null,"client_certificate_file":null,"client_key_env":null},"srtp":"optional","stun_servers":[],"turn_servers":[],"rtp_port_range":{"from":40000,"to":40100},"advertised_media_address":null,"ice_policy":"disabled","dtmf_mode":"rfc2833","allowed_source_cidrs":["0.0.0.0/0"],"allowed_called_uris":[],"codec_preference":["PCMA/8000","PCMU/8000"],"registration_retry_seconds":{"min":2,"max":60}}',
  1, '2026-09-27T14:00:00+00:00'
);

```

`sip_account_extras` and `sip_acl` are not read. Allow networks belong in `extras_json` as `allowed_source_cidrs`.

| `extras_json` key | Values the program accepts |
| --- | --- |
| `inbound_route` | Route id or `""`. |
| `srtp` | `required`, `optional`, `disabled`. |
| `ice_policy` | `disabled` or `ice`. |
| `dtmf_mode` | `rfc2833`, `info`, `inband`. |
| `codec_preference` | Non-empty list. Use `PCMA/8000` and `PCMU/8000`. |
| `rtp_port_range` | `{"from":40000,"to":40100}`. `from` must be less than `to`. |
| `registration_retry_seconds` | `{"min":2,"max":60}`. |
| `transport` on the row, not in JSON | `udp`, `tcp`, or `tls`. With `tls` the `tls` object in JSON holds `verify_hostname`, `server_name` and `ca_file`; `client_certificate_file` must stay `null`. |
| `incoming`, `outgoing`, `enabled` | `1` or `0`. |

`registrar_uri` and `account_uri` start with `sip:` or `sips:` and contain no spaces. `password_env` stays `NULL`. Set the password with the integration API.

Change the inbound route later:

```sql
UPDATE sip_accounts
SET extras_json = json_set(extras_json, '$.inbound_route', 'route-day')
WHERE account_id = 'trunk-main';
```

## Extension

`id` and `user` should be the same extension number, for example `101`. `user` is unique.

`codec_preference_json` is a JSON array. `expires_min` and `expires_max` exist on current databases (`60` and `3600`). `outbound_route` is a `call_routes.id` that already exists, or `NULL`. The sample below uses `route-out`; insert that route before the phone.

```sql
INSERT INTO phones(
  id, user, display_name, enabled, max_bindings, ua_allow,
  codec_preference_json, revision, updated_at, expires_min, expires_max, outbound_route
) VALUES (
  '101', '101', 'Reception', 1, 1, NULL,
  '["PCMA/8000","PCMU/8000"]', 1, '2026-09-27T14:00:00+00:00', 60, 3600, 'route-out'
);

INSERT INTO phone_acl(id, phone_id, action, cidr, enabled, ordering) VALUES
  ('101:a:0', '101', 'allow', '127.0.0.0/8', 1, 0),
  ('101:a:1', '101', 'allow', '10.0.0.0/8', 1, 1),
  ('101:a:2', '101', 'allow', '172.16.0.0/12', 1, 2),
  ('101:a:3', '101', 'allow', '192.168.0.0/16', 1, 3);
```

`phone_acl.phone_id` is `phones.id`. `action` is `allow` or `deny`. Add rows only to change the default private ranges. With no allow rows, registration uses `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16`.

A virtual extension used only as originate caller-id still needs this row if you refer to it as `extension`. It does not need a registered handset. It still needs a password only if a real phone will register to it. Set that password with `POST /v1/extensions`.

Clear the outbound route:

```sql
UPDATE phones SET outbound_route = NULL WHERE user = '101';
```

## Groups

Group `all` has `builtin` 1. Do not delete it and do not change its id.

```sql
INSERT INTO phone_groups(id, label, builtin) VALUES ('reception', 'Reception', 0);

INSERT INTO phone_group_members(phone_id, group_id) VALUES
  ('101', 'reception'),
  ('102', 'reception');
```

`phone_id` here is the extension user (`101`), not a different internal id. Replace members by deleting the group's rows and inserting the new list.

The route request then contains `caller.groups[].phones` for every group that contains the caller.

## Tools

`catalog_tools.id` is the name the tool router must return.

```sql
INSERT INTO catalog_tools(id, description, parameters, endpoint) VALUES (
  'book_slot',
  'Books a time for the caller. Call it when the caller agreed on a day and a time. Do not invent a time.',
  '{"type":"object","properties":{"when":{"type":"string"}},"required":["when"],"x-dotsip-wait":true}',
  'https://app.example.com/dotsip/tool'
);

INSERT INTO catalog_tool_rights(tool_id, right_id) VALUES ('book_slot', 'right-3');
```

`parameters` is a JSON string. `x-dotsip-wait` false means the agent is told the tool started and hears the result later. See [tool-call.md](tool-call.md).

A tool is visible to an agent only when both are true: the pair is in `agent_tools`, and one of the tool's rights is the right stored on that call.

`description` is what tells the model when to call the tool. Write when to call it, what it does, and what the model says or must not invent afterwards.

The seeded row `end_call` is built in. DotSIP confirms it itself, and it is offered on every call, whatever `agent_tools` and `catalog_tool_rights` hold. Do not delete the row and do not insert rights for it. Its `description` tells the model when to end the call; leave it. Its `endpoint` is `builtin://end_call`. DotSIP posts `end_call` to an endpoint of yours only when the row's `endpoint` is yours **and** `agent_tools` has the pair of that agent and `end_call`; otherwise DotSIP confirms it itself. On a database from an older version, a row `end_call` that still had the factory endpoint `http://127.0.0.1:9099/tool` is switched to the built-in one when the new program starts. A row that was pointed at another endpoint stays as it was. How a call ends is in [ending-a-call.md](ending-a-call.md).

The seeded rows `list_phones`, `get_phone`, `search_contacts` and `prepare_transfer` are placeholders that point at `http://127.0.0.1:9099/tool`, where nothing listens. Do not put them on an agent; insert your own tools. The rows `escalate`, `send_dtmf` and `transfer_to_phone` have a `builtin://` endpoint and are run by DotSIP ([tools-for-agents.md](tools-for-agents.md)).

## Tool routers

```sql
INSERT INTO tool_routers(id, kind, prompt, model_id, scheme, url, verify_ssl, builtin)
SELECT
  'router-billing', 'external',
  'Pick one tool that matches what the caller just asked. If none fits, pick none.',
  CAST(id AS TEXT), 'https', 'https://app.example.com/dotsip/router', 1, 0
FROM openai_models
WHERE role = 'responses' AND enabled = 1
ORDER BY id
LIMIT 1;
```

If that query inserts nothing, there is no enabled text model. Create one in the admin before attaching this router to an agent. An empty `model_id` leaves the text model unset.

| Column | Rule |
| --- | --- |
| `kind` | `external` for every row you insert. |
| `builtin` | `0`. |
| `scheme` | `https` or `wss` if DotSIP should call it. `http` and `ws` are stored and not called. |
| `id` | Never `tool-router-builtin`. |

The live call uses the prompt and `model_id` on the agent's router. It does not POST the router URL. How to create tools, when a second router is worth a row, and how a tool result runs `transfer`, `queue`, or `callback`, is in [tools-for-agents.md](tools-for-agents.md).

## Agents

A fresh database has no agent row. Create one here or in the admin.

```sql
INSERT INTO agents(id, token, live_model, router_id, prompt, payload, tool_delivery)
SELECT
  'agent-desk', '', CAST(id AS TEXT), 'tool-router-builtin',
  'You are the desk. You book times for callers. You never invent a time.',
  '{}',
  'all'
FROM openai_models
WHERE role = 'live' AND enabled = 1
ORDER BY id
LIMIT 1;

INSERT INTO agent_tools(agent_id, tool_id) VALUES
  ('agent-desk', 'book_slot');
```

The prompt above is the short form of [agent-prompt.md](agent-prompt.md): the job, and what must never be invented. It serves every voice provider; the end of the call is carried by the built-in prompts. `end_call` is not inserted into `agent_tools`: every call has it.

`router_id` must exist. `live_model` is the integer id of an enabled row with `role` `live`, or that row's `model_alias` (for example `gpt-live-1`). Do not assume the id is `1`. If the insert above adds no row, create the live model in the admin first. `payload` is a JSON object string.

`tool_delivery` is `all` or `open`. Omit it, or use `all`, and the text model receives every allowed tool schema when the call starts. `open` sends an index and the function `open_tools` instead; the model then opens at most 8 full schemas. The meaning of each value is in [call-flow.md](call-flow.md). An existing row with no value behaves as `all`.

`end_call_seconds` is the emergency farewell cap. The program first plays the goodbye and waits for the helper playout mark. It hangs up at this cap only if that mark never arrives. The default is `4`. The admin field is **Farewell cap (s)** on the agent. Allowed values are `1` to `30`. Omit the column and an existing row behaves as `4`. A longer goodbye needs a higher number.

The voice prompt and the text-model prompt that ship with the program can be replaced from the admin page **Built-in prompts**. They can also be read and changed with `GET /v1/builtin-prompts` and `PATCH /v1/builtin-prompts`; prefer the page or the API. The stored keys are `builtin.voice_prompt` and `builtin.backend_prompt` in `settings`. Delete the row to restore the factory text. A change applies to the next call. Keep the placeholders in double braces as they are. Do not edit those keys unless you know the call flow. The factory text stays in the program.

The OpenAI key is stored on that live model, with `PATCH /v1/models/{id}` and `api_key` or in the admin. It is not `agents.token` and there is no application-wide OpenAI key. Leave `token` as `''`. Do not `SELECT` it. A call whose live model has no key does not open the voice session.

A tool router's `model_id` is the same kind of integer, for a row with `role` `responses`. The live call sends that row's `model_alias` as the text model. With an OpenAI voice the call uses the live model's key; ElevenLabs in delegate mode uses the key stored on this text model. Store the OpenAI key on both rows.

A route starts this agent with `{ "do": "agent", "agent": "agent-desk", "rights": "right-3", "prompt": "..." }`.

The voice of the agent is in two columns. `voice_provider` is `openai` (default), `elevenlabs`, `gemini` or `grok`. `voice_config` is a JSON object with that provider's settings, for example `{"first_message": "Good morning, how can I help?"}` for OpenAI or `{"mode": "direct", "voice_id": "...", "language": "sk", "first_message": "..."}` for ElevenLabs; every field is in [voice-providers.md](voice-providers.md). The API refuses a key of `voice_config` that the provider does not have; SQL does not check it, so write only the fields of that provider. The ElevenLabs or Google key is an encrypted secret: it cannot be written here. Set it with `voice_api_key` through the API, or in the admin. An ElevenLabs agent written here without its remote agent id is set up at the first `PATCH /v1/agents/{id}` or admin **Save**, not by SQL.

## Whole-call recording

```sql
INSERT INTO settings(key, value) VALUES ('recording.enabled', '1')
ON CONFLICT(key) DO UPDATE SET value = excluded.value;

INSERT INTO settings(key, value) VALUES ('recording.folder', 'D:/recordings')
ON CONFLICT(key) DO UPDATE SET value = excluded.value;
```

`recording.enabled` is `1` or `0`. The folder must not contain a `..` segment. Per-call override is the `recording` object in [recording.md](recording.md), not another table.

## One office, end to end

The operator wants: trunk `trunk-main`, extensions `101` and `102`, group `reception`, inbound route `route-day` on the trunk, outbound route `route-out` on `101` only, tool `book_slot` on `agent-desk` for right `right-3`.

1. Insert `route-day` and `route-out` into `call_routes`.
2. Insert `trunk-main` with `extras_json.inbound_route` = `route-day` and `allowed_source_cidrs` in that same JSON. Do not insert `sip_account_extras` or `sip_acl`.
3. Insert phones `101` (`outbound_route` `route-out`) and `102` (`outbound_route` NULL). Add `phone_acl` only when the default private ranges are wrong.
4. Insert group `reception` and members `101`, `102`.
5. Link `book_slot` to the existing right `right-3`. Do not insert `right-3`. Insert `book_slot`, `agent-desk` on `tool-router-builtin`, and `agent_tools`.
6. Set passwords with `POST /v1/sip-accounts` or `PATCH`, and `POST /v1/extensions`. Store the OpenAI key with `PATCH /v1/models/{id}`.
7. Restart DotSIP so `trunk-main` registers.
8. Run the checklist in [agent-handbook.md](agent-handbook.md), section Before the first call.

The day route then returns a plan such as:

```json
{
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    { "do": "agent", "agent": "agent-desk", "rights": "right-3" }
  ]
}
```

`101` dialing out asks `route-out`. A call that arrives on `trunk-main` asks `route-day`. `102` has no outbound route, so an outbound call from `102` uses the trunk inbound route if that is the selected account, otherwise `route-tools`.
