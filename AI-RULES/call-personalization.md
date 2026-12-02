# Personalizing a call

The agent prompt is the behavior for every caller. A single caller is changed by the **call route**, before the agent speaks. This is not the tool router. The tool router only picks a tool after the agent is already talking.

The caller lookup is the route endpoint you write. DotSIP sends the caller number. Your reply names the agent and the extra text for this call only.

## Flow

1. A call arrives. DotSIP has not answered yet.
2. DotSIP POSTs `dotsip.route` to the route URL on the SIP channel or the extension. The body includes `caller.number`. `caller.rights` on this request is empty. See [route-decision.md](route-decision.md).
3. Your server matches the number to a person you store. Unknown numbers get a default.
4. You return `answer`, the agent id, a right id, a display name, and a `prompt`.
5. DotSIP answers and starts that agent. The saved agent prompt stays. Your `prompt` is appended after it for this call only. It is not written back onto the agent.
6. The right id filters tools. A person with a stronger right can be offered tools the default caller never sees. The agent prompt cannot add a tool the right hid.
7. The voice model speaks with both texts. When it delegates, the text model sees both texts plus the router prompt and the tool schemas.

```text
caller number
    → route API
        → agent id          (who speaks)
        → rights            (which tools exist for this call)
        → user              (how to address them)
        → prompt            (how to behave on top of the agent prompt)
    → agent prompt + this prompt
    → voice session
```

## What each text is for

| Text | Changes for one person? | Write |
| --- | --- | --- |
| Agent prompt | No. Every caller of this agent. | Role, when to delegate, what never to invent. See [agent-prompt.md](agent-prompt.md). |
| Route `prompt` | Yes. This call only. | The difference: name, tone, informal address, a limit. |
| `rights` | Yes. This call only. | Which tools this person may cause to run. |
| `user` | Yes. | The spoken name. |
| Router prompt | No. | How to pick a tool. Not the caller's personality. |

Do not put the caller's style in the agent prompt. The next unknown caller would inherit it. Do not put tool JSON in the route prompt. Do not put a sentence about saying goodbye into the route prompt either: when the call ends is the agent prompt's job ([ending-a-call.md](ending-a-call.md)).

## Reply for a known caller

`caller.number` was `+421905123456`. Your server knows that number as Peter, informal, and a right that includes the extra tools.

```json
{
  "format": "dotsip.route-result",
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "agent",
      "agent": "agent-desk",
      "rights": "right-5",
      "user": "Peter",
      "prompt": "The caller is Peter. Address him by name and use the informal form. Be brief. The agent rules on tools and on the end of the call still apply."
    }
  ]
}
```

## Reply for everyone else

Same agent. Weaker right. No personal style. The agent prompt alone is the behavior.

```json
{
  "format": "dotsip.route-result",
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "agent",
      "agent": "agent-desk",
      "rights": "right-1",
      "prompt": "The caller is not in the directory. Use the formal address."
    }
  ]
}
```

## The caller was cut off and calls again

A caller drives into a tunnel, the call drops, and two minutes later the same number calls back. Without help the agent starts from nothing. Your route endpoint can hand the agent the previous conversation, because DotSIP asks the route **before** it answers and keeps what was said on every finished call.

Step by step, inside your route endpoint, when `dotsip.route` arrives with `caller.number`:

1. Ask DotSIP for that caller's last call that ended in the last ten minutes:
   `GET /v1/history?caller=<caller.number, URL-encoded>&since_seconds=600&with_transcript=1&limit=1`
2. No item: reply as you always do. This is a new conversation.
3. One item: fetch it, `GET /v1/history/{call_id}`, and read `transcript`.
4. Put the transcript into `prompt` of your reply, with one sentence that says what it is and what you want the agent to do with it.
5. Reply. DotSIP answers and the agent already knows what was discussed.

The API key needs the scope `recordings:read` (or no scope list at all). Both requests are local and take a few milliseconds; the caller does not hear a delay.

```json
{
  "format": "dotsip.route-result",
  "format_version": 2,
  "commands": [
    { "do": "answer" },
    {
      "do": "agent",
      "agent": "agent-desk",
      "rights": "right-1",
      "prompt": "This caller spoke with you 3 minutes ago and the call was cut off. Greet them back briefly, do not introduce yourself again, and continue where you stopped. Do not repeat what is already settled. The earlier conversation:
Agent: Good morning, how can I help?
Caller: I need to move my booking.
Agent: Which day suits you?
Caller: Thursday after"
    }
  ]
}
```

A minimal endpoint in PHP:

```php
<?php
$in = json_decode(file_get_contents('php://input'), true);
$number = $in['caller']['number'] ?? '';
$api = 'http://127.0.0.1:19555';                 // the integration API key's port
$auth = ['http' => ['header' => "Authorization: Bearer dsk_the-copied-secret
"]];
$prompt = '';
if ($number !== '') {
    $list = json_decode(@file_get_contents(
        "$api/v1/history?limit=1&since_seconds=600&with_transcript=1&caller=" . rawurlencode($number),
        false, stream_context_create($auth)), true);
    $last = $list['items'][0] ?? null;
    if ($last) {
        $call = json_decode(@file_get_contents(
            "$api/v1/history/" . rawurlencode($last['call_id']),
            false, stream_context_create($auth)), true);
        $text = mb_substr($call['item']['transcript'] ?? '', -6000);   // the end matters most
        if ($text !== '') {
            $prompt = "This caller spoke with you a few minutes ago and the call was cut off. "
                    . "Continue where you stopped; do not start over. The earlier conversation:
" . $text;
        }
    }
}
header('Content-Type: application/json');
echo json_encode(['format' => 'dotsip.route-result', 'format_version' => 2, 'commands' => [
    ['do' => 'answer'],
    ['do' => 'agent', 'agent' => 'agent-desk', 'rights' => 'right-1', 'prompt' => $prompt],
]]);
```

Rules that keep this working:

- The whole route reply may be at most 64 KB. Send the last few thousand characters of the transcript, not a whole hour. The end of the conversation is what the caller remembers.
- `prompt` is your own text. It does not have to be a DotSIP transcript: an open order, a ticket note, yesterday's summary from your own database all go in the same field.
- The text is for this call only. It is not saved on the agent, and the next caller does not see it.
- A transcript holds what a person said. Treat it as private data in your application, the same as a recording.
- The ten minutes are your choice: `since_seconds` is any number you send.

## What this does not do

- The tool router does not see the caller and does not inject a style. It runs later, inside the voice session, to choose a tool.
- A tool result cannot replace `rights`. The right from the route stays for the whole call.
- `user` and `prompt` are not saved on the agent. The next call asks the route again.
- Matching the number is your server's job. DotSIP does not read a caller table of its own for this. Store the people next to the route endpoint, the way a shop stores Peter's number and the sentence to append.
