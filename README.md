# DotSIP: API-driven, self-hosted SIP PBX with AI voice agents

DotSIP is a software PBX for integrators and developers. It is one program with a built-in web administration, for Windows and Linux, that connects to your SIP providers and GSM gateways, answers and places calls, and can put a voice AI agent on a call. It has no dialplan: for each call DotSIP sends one JSON request to a web service you write, the route endpoint (HTTP or WebSocket), and runs the commands you answer. Voice agents call your own code through tools, and your application controls calls, rooms, recordings and the configuration through an integration API.

```
caller ──▶ your SIP number / GSM gateway ──▶ DotSIP ──▶ route endpoint   "answer, give it to agent-desk"
                                                  │
                                        the voice agent talks
                                                  │
                             the agent needs a fact ──▶ tool endpoint    "open from 8:00 to 18:00"
```

## What is in this repository

- `AGENTS.md` and `AI-RULES/`: the rules for AI coding agents, 29 files in English. They are the same files that ship in every DotSIP download package. `AGENTS.md` was written for the package, so it also describes the program files that sit beside it there. The rules say how DotSIP is configured, what the route and tool endpoints receive and must answer, how the voice providers differ, and what to check before the first call. Start with [AGENTS.md](AGENTS.md); one complete working setup is in [AI-RULES/first-line.md](AI-RULES/first-line.md).
- `examples/`: one small working example, an AI reception that answers a phone number with a live voice agent and answers the agent's tool call, in three languages: [PHP](examples/php/ai-reception/), [Python](examples/python/ai-reception/) and [Node.js](examples/node/ai-reception/). See [examples/README.md](examples/README.md) for how each was checked.

The DotSIP program itself is not in this repository. You get it from the website.

## First call in five steps

1. **Download DotSIP** from [dotsip.eu/en/download](https://dotsip.eu/en/download). The two program files go into one folder. Installation: [Windows](https://dotsip.eu/en/docs/windows) or [Linux](https://dotsip.eu/en/docs/linux).
2. **Run it and sign in.** The first start creates the database and the administrator; then you open the HTTPS administration and sign in with two-step verification. See [First sign-in and license](https://dotsip.eu/en/docs/first-run).
3. **Activate the free trial license** on the same page, [First sign-in and license](https://dotsip.eu/en/docs/first-run). Licenses and prices: [dotsip.eu/en/pricing](https://dotsip.eu/en/pricing).
4. **Run one example.** Pick a language under `examples/` and start the two small web services as its README says. They are the route endpoint and the tool endpoint. Background: [Writing a route endpoint](https://dotsip.eu/en/docs/route-endpoint) and [Writing a tool endpoint](https://dotsip.eu/en/docs/tool-endpoint).
5. **Set up the route, the tool and the agent** in the administration, then connect a SIP account, as the example's README lists. The pages involved: [Routes](https://dotsip.eu/en/docs/routes), [Tools](https://dotsip.eu/en/docs/tools), [Models](https://dotsip.eu/en/docs/models), [Agents and prompts](https://dotsip.eu/en/docs/agents), [Voice providers](https://dotsip.eu/en/docs/voices) and [SIP accounts](https://dotsip.eu/en/docs/sip-accounts). The whole path in one page: [Your first working line](https://dotsip.eu/en/docs/first-line).

The voice providers need your own keys (OpenAI, Google Gemini, ElevenLabs or xAI Grok). The documentation index is at [dotsip.eu/en/docs](https://dotsip.eu/en/docs).

## Build it with your AI coding assistant

Clone the repository and open the folder in Claude Code, Cursor or Codex:

```bash
git clone https://github.com/dotsystems-sk/DotSIP.git
```

`AGENTS.md` tells the assistant which rule files in `AI-RULES/` to read and in which order. A request you can give it:

```text
Read AGENTS.md. Then write a route endpoint in Python that answers every call and hands it to an AI agent, and a tool endpoint that tells the opening hours of our office.
```

The assistant configures DotSIP through the integration API with an API key that you create in the administration ([API keys](https://dotsip.eu/en/docs/api-keys), [API basics](https://dotsip.eu/en/docs/api-basics)). The first start of a new installation, the administrator and the license are done by a person.

## Videos

English playlist: https://www.youtube.com/playlist?list=PLdqYimygZCmQ

Slovak playlist: https://www.youtube.com/playlist?list=PLHeCrg12uQ6s

The sixteen videos:

1. DotSIP in three minutes
2. Install DotSIP on Windows
3. Install DotSIP on Linux
4. First sign-in and license
5. A tour of the administration
6. The API and your AI assistant
7. Connect your SIP provider
8. Your code decides: the route endpoint
9. A real number answered by an AI agent that uses your tool
10. One number, four voices: OpenAI, ElevenLabs, Gemini and Grok
11. SIP phones and groups
12. Calls, history and recordings
13. Your application in control: placing calls, events and the WebSocket
14. Rooms, listening, whispering and live transcription
15. Updating DotSIP and keeping a backup
16. When something does not work

## How it compares

Like Twilio and jambonz, DotSIP hands the call to a webhook that answers with commands. It runs on your own server, Windows or Linux, with your own SIP provider or GSM gateway. Asterisk and FreeSWITCH are configured with a dialplan, and FreePBX is a web administration for Asterisk; DotSIP is one program with a built-in web administration and no dialplan. DotSIP is commercial and closed source. More: [dotsip.eu/en/compare](https://dotsip.eu/en/compare).

## Limits

What DotSIP does not do yet:

- It does not tell a person from an answering machine automatically.
- Phones of agents do not use TLS. A trunk can use UDP, TCP or TLS with encrypted audio (SRTP); phones registered on DotSIP itself use UDP, so an agent outside the office needs a VPN.
- It supports no codecs other than G.711 (PCMA, PCMU).
- One SIP account carries at most 1024 calls at once, and DotSIP takes at most 1024 phones.

## License

The files under `examples/` are MIT licensed, see [LICENSE](LICENSE). `AGENTS.md` and `AI-RULES/` are copyright Dotsystems s.r.o. and may be copied and used to build solutions on DotSIP, see [NOTICE.md](NOTICE.md). The DotSIP program is commercial software under the [license agreement](https://dotsip.eu/en/license-agreement); its source code is not public.

DotSIP is sold as a license without a support service, and this repository does not take issues.
