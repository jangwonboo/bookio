import assert from 'node:assert/strict';
import { PassThrough } from 'node:stream';
import { setTimeout as delay } from 'node:timers/promises';
import { serveChrome } from '../skills/web2ebook/scripts/chrome_session.mjs';

class FakeSocket extends EventTarget {
  static instances = [];
  constructor() { super(); FakeSocket.instances.push(this); this.sent = []; }
  send(raw) { this.sent.push(JSON.parse(raw)); }
  close() { this.dispatchEvent(new Event('close')); }
  reply(message) { this.dispatchEvent(new MessageEvent('message', { data: JSON.stringify(message) })); }
}
const input = new PassThrough(), output = new PassThrough(), results = [];
output.on('data', chunk => results.push(...chunk.toString().trim().split('\n').map(JSON.parse)));
serveChrome({ endpoint: 'ws://example', input, output, Socket: FakeSocket, requestMs: 15 });
const socket = FakeSocket.instances[0];
input.write('{"id":"waiting","method":"Target.getTargets"}\n');
assert.match(results.at(-1).error, /Awaiting Chrome approval/);
socket.dispatchEvent(new Event('open'));
input.write('{"id":"tabs","method":"Target.getTargets"}\n');
input.write('{"id":"read","method":"Runtime.evaluate","sessionId":"s1","params":{"expression":"document.title"}}\n');
assert.equal(FakeSocket.instances.length, 1);
assert.equal(socket.sent.length, 2);
assert.equal(socket.sent[1].sessionId, 's1');
socket.reply({ id: 2, result: { title: 'Library' } });
socket.reply({ id: 1, result: { targetInfos: [] } });
assert.deepEqual(results.slice(-2).map(r => r.id), ['read', 'tabs']);
input.write('{"id":"slow","method":"Runtime.evaluate"}\n');
await delay(30);
assert.match(results.at(-1).error, /CDP timeout/);
input.write('{"id":"again","method":"Target.getTargets"}\n');
socket.reply({ id: 4, result: {} });
assert.equal(FakeSocket.instances.length, 1);
input.write('{"id":"pending","method":"Target.getTargets"}\n');
socket.close();
assert.equal(results.at(-1).event, 'closed');
assert.equal(results.at(-1).reconnect, false);
assert.match(results.at(-2).error, /connection ended/);
assert.equal(FakeSocket.instances.length, 1);
const in2 = new PassThrough(), out2 = new PassThrough(), events2 = [];
out2.on('data', b => events2.push(JSON.parse(b.toString())));
serveChrome({ endpoint: 'ws://example', input: in2, output: out2, Socket: FakeSocket, approvalMs: 15 });
await delay(30);
assert.equal(events2.at(-1).reason, 'approval_timeout');
assert.equal(FakeSocket.instances.length, 2);
console.log('PASS: single connection, approval wait, command timeout, disconnect; no automatic reconnect');
