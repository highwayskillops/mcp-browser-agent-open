import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { networkInterfaces } from 'node:os';
import { test } from 'node:test';
import { call, init, list, probe, ready, setup } from './client.js';

test('disconnected container, no personal storage, capabilities or configuration defaults', () => {
  assert.equal(process.getuid?.(), 12001);
  assert.deepEqual(Object.keys(networkInterfaces()), ['lo']);
  for (const path of ['/data', '/var/run/docker.sock', '/tmp/.X11-unix']) assert(!existsSync(path));
  const status = readFileSync('/proc/self/status', 'utf8');
  assert.match(status, /NoNewPrivs:\s+1/);
  assert.match(status, /CapEff:\s+0+\n/);
  assert.match(status, /Seccomp:\s+2/);
  const child = spawnSync(process.execPath, ['dist/main.js'], { input: '', timeout: 5000 });
  assert.equal(child.status, 1);
  assert.equal(child.stderr.toString(), 'Gateway unavailable\n');
});

test('verified HTTPS session reads only the sandboxed Chromium title', { timeout: 35_000 }, async t => {
  const { config, alice, bob } = setup();
  const child = spawn(process.execPath, ['dist/main.js']);
  const exit = once(child, 'exit');
  t.after(() => { child.kill('SIGKILL'); });
  let logged = false;
  child.stderr.on('data', () => { logged = true; });
  child.stdin.end(JSON.stringify(config));
  const started = await Promise.race([once(child.stdout, 'data'), exit.then(() => [])]);
  assert(started[0]?.toString() === 'Ready\n');
  child.stdout.on('data', () => { logged = true; });
  await assert.rejects(probe(setup().config.cert, alice)(init), { code: 'DEPTH_ZERO_SELF_SIGNED_CERT' });
  const send = probe(config.cert, alice);
  const hello = await send(init);
  assert.equal(hello.status, 200);
  assert.equal(hello.body.result.protocolVersion, '2025-11-25');
  const session = hello.session;
  assert(session && /^[\w-]{43}$/.test(session));
  assert.equal((await send(ready, session)).status, 202);
  assert.equal((await probe(config.cert, bob)(call, session)).status, 404);
  const tools = (await send(list, session)).body.result.tools;
  assert.equal(tools.length, 1);
  assert.equal(tools[0].name, 'fixture_title');
  assert.deepEqual((await send(call, session)).body, {
    jsonrpc: '2.0', id: 3, result: { content: [{ type: 'text', text: 'Synthetic browser fixture' }] },
  });
  assert.equal((await send(list, session, {}, 'DELETE')).status, 204);
  assert.equal((await send(list, session)).status, 404);
  child.kill('SIGTERM');
  assert.equal((await exit)[0], 0);
  assert(!logged);
  assert(!readdirSync('/tmp').some(entry => entry.startsWith('fixture-')));
});
