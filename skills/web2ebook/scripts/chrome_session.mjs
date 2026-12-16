// Keep one approved Chrome connection for successive JSON-lines commands.
import fs from 'node:fs/promises';
import path from 'node:path';
import readline from 'node:readline';
import { pathToFileURL } from 'node:url';

export function serveChrome({ endpoint, input = process.stdin, output = process.stdout,
  Socket = WebSocket, approvalMs = 300000, requestMs = 30000 }) {
  const socket = new Socket(endpoint);
  const lines = readline.createInterface({ input, terminal: false });
  const pending = new Map();
  let sequence = 0, ready = false, closed = false;
  const emit = value => output.write(`${JSON.stringify(value)}\n`);
  const approvalTimer = setTimeout(() => finish('approval_timeout'), approvalMs);
  function finish(reason) {
    if (closed) return;
    closed = true;
    clearTimeout(approvalTimer);
    for (const { id, timer } of pending.values()) {
      clearTimeout(timer);
      emit({ id, error: `Chrome connection ended: ${reason}` });
    }
    pending.clear();
    lines.close();
    input.pause();
    socket.close();
    emit({ event: 'closed', reason, reconnect: false });
  }
  socket.addEventListener('open', () => {
    if (closed) return;
    ready = true;
    clearTimeout(approvalTimer);
    emit({ event: 'ready', connections: 1 });
  });
  socket.addEventListener('error', () => finish('connection_error'));
  socket.addEventListener('close', () => finish('chrome_disconnected'));
  socket.addEventListener('message', event => {
    let message;
    try { message = JSON.parse(event.data); } catch { return; }
    const request = pending.get(message.id);
    if (!request) return;
    pending.delete(message.id);
    clearTimeout(request.timer);
    emit({ id: request.id, ...(message.error ? { error: message.error } : { result: message.result }) });
  });
  lines.on('line', line => {
    if (!line.trim() || closed) return;
    let request;
    try { request = JSON.parse(line); }
    catch { emit({ error: 'Expected one JSON object per line' }); return; }
    if (!request || typeof request !== 'object') { emit({ error: 'Expected a command object' }); return; }
    const { id, method, params = {}, sessionId, action } = request;
    if (action === 'close') { emit({ id, result: { closing: true } }); finish('requested'); return; }
    if (action === 'status') { emit({ id, result: { ready, connections: 1, pending: pending.size } }); return; }
    if (!ready) { emit({ id, error: 'Awaiting Chrome approval; reuse this process, do not reconnect' }); return; }
    if (typeof method !== 'string' || !method) { emit({ id, error: 'A CDP method is required' }); return; }
    const protocolId = ++sequence;
    const timer = setTimeout(() => {
      pending.delete(protocolId);
      emit({ id, error: `CDP timeout: ${method}; inspect state before retrying` });
    }, requestMs);
    pending.set(protocolId, { id, timer });
    try { socket.send(JSON.stringify({ id: protocolId, method, params, ...(sessionId ? { sessionId } : {}) })); }
    catch (error) { clearTimeout(timer); pending.delete(protocolId); emit({ id, error: error.message }); }
  });
  lines.on('close', () => finish('input_closed'));
  return { close: () => finish('requested') };
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  try {
    const portFile = process.argv[2] || path.join(process.env.LOCALAPPDATA,
      'Google/Chrome/User Data/DevToolsActivePort');
    const [port, endpoint] = (await fs.readFile(portFile, 'utf8')).trim().split(/\r?\n/);
    if (!/^\d+$/.test(port) || !endpoint?.startsWith('/devtools/browser/')) throw new Error('Invalid DevToolsActivePort');
    const server = serveChrome({ endpoint: `ws://127.0.0.1:${port}${endpoint}` });
    process.once('SIGINT', () => server.close());
    process.once('SIGTERM', () => server.close());
  } catch (error) { console.error(error.message); process.exitCode = 1; }
}
