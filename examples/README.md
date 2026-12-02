# Examples

One example in three languages: an AI reception. A real phone number is answered by a live AI voice agent. The agent calls your own code through a tool to get the opening hours, and hangs up when the caller is finished. Each example is two small HTTP servers: the route endpoint, which tells DotSIP what to do with each call, and the tool endpoint, which answers the agent's tool call. The DotSIP setup (route, tool, agent, SIP account) is described in each README and is the same for all three.

| Language | Folder | Run | How it was checked |
| --- | --- | --- | --- |
| PHP | [php/ai-reception](php/ai-reception/) | `php -S 127.0.0.1:8099 -t .` | Verified on real phone calls, with DotSIP 0.2.0 |
| Python 3.8 or newer | [python/ai-reception](python/ai-reception/) | `python route.py` and `python tool.py` | Returns the same answers as the PHP example for the requests in the documentation, checked by a contract test. Not verified by a phone call |
| Node.js 18 or newer | [node/ai-reception](node/ai-reception/) | `node route.mjs` and `node tool.mjs` | Returns the same answers as the PHP example for the requests in the documentation, checked by a contract test. Not verified by a phone call |

The Python and Node.js examples have no dependencies. The files under `examples/` are MIT licensed, see [../LICENSE](../LICENSE). The contract each endpoint must follow is in [../AI-RULES/first-line.md](../AI-RULES/first-line.md).
