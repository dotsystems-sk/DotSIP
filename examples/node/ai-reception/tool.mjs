// tool.mjs: DotSIP POSTs here each time the agent uses a tool.
// "tool" says which tool, "arguments" holds what the model filled in.
// Hanging up needs nothing here: DotSIP confirms end_call itself.
//
// Run:  node tool.mjs         listens on http://127.0.0.1:8098/
//       PORT=9002 node tool.mjs

import { createServer } from 'node:http';

const HOST = process.env.HOST || '127.0.0.1';
const PORT = Number(process.env.PORT || 8098);

// In a real system these come from your database.
const HOURS = new Map([
  ['monday', '8:00 to 16:00'], ['tuesday', '8:00 to 16:00'], ['wednesday', '8:00 to 18:00'],
  ['thursday', '8:00 to 16:00'], ['friday', '8:00 to 14:00'],
  ['saturday', 'closed'], ['sunday', 'closed'],
]);

const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);

function answer(call) {
  const tool = isObject(call) ? call.tool : undefined;
  const args = isObject(call) && isObject(call.arguments) ? call.arguments : {};

  if (tool === 'check_opening_hours') {
    const day = typeof args.day === 'string'
      ? args.day.replace(/^[ \n\r\t\v\0]+|[ \n\r\t\v\0]+$/g, '').toLowerCase()
      : '';

    // Never trust the arguments: the model filled them from what a stranger said.
    if (!HOURS.has(day)) {
      return {
        ok: false,
        message: 'I can tell you the opening hours for any day of the week, Monday to Sunday. Which day do you mean?',
      };
    }

    const hours = HOURS.get(day);
    return {
      ok: true,
      result: { day, hours },
      message: hours === 'closed' ? `On ${day} we are closed.` : `On ${day} we are open from ${hours}.`,
    };
  }

  // A tool this endpoint does not know.
  return { ok: false, error: 'unknown tool' };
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
  const body = JSON.stringify(answer(await readJson(req)));
  res.writeHead(200, { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body) });
  res.end(body);
}).listen(PORT, HOST, () => {
  console.log(`tool endpoint: http://${HOST}:${PORT}/`);
});
