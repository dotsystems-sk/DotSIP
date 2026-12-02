// route.mjs: DotSIP asks this endpoint what to do with each call.
// Every incoming call is answered and handed to one agent, with the right "right-1".
//
// Run:  node route.mjs        listens on http://127.0.0.1:8099/
//       PORT=9001 node route.mjs

import { createServer } from 'node:http';

// Who answers. This one line is the whole choice of the voice:
//   'agent-desk'    OpenAI
//   'agent-eleven'  ElevenLabs
//   'agent-gemini'  Google Gemini
//   'agent-grok'    xAI Grok
const AGENT = 'agent-desk';

const HOST = process.env.HOST || '127.0.0.1';
const PORT = Number(process.env.PORT || 8099);

function decide(ask) {
  // The call is over. DotSIP only reports it; the answer is discarded.
  if (ask?.event === 'ended') {
    return { format_version: 1, action: 'reject' };
  }

  // A new call: answer it and hand it to the agent.
  return {
    format_version: 2,
    commands: [
      { do: 'answer' },
      { do: 'agent', agent: AGENT, rights: 'right-1' },
    ],
  };
}

// A body that is not JSON is treated as an empty request.
function readJson(req) {
  return new Promise((resolve) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('error', () => resolve({}));
    req.on('end', () => {
      try {
        const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(Buffer.concat(chunks));
        resolve(JSON.parse(text));
      } catch {
        resolve({});
      }
    });
  });
}

createServer(async (req, res) => {
  const body = JSON.stringify(decide(await readJson(req)));
  res.writeHead(200, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}).listen(PORT, HOST, () => {
  console.log(`route endpoint: http://${HOST}:${PORT}/`);
});
