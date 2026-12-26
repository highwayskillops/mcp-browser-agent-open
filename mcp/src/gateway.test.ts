import assert from 'node:assert/strict';
import { test, type TestContext } from 'node:test';
import { once } from 'node:events';
import { gateway } from './gateway.js';
import { call, init, list, probe, ready, setup } from './client.js';

const { alice, bob, observer, config } = setup();

async function start(t: TestContext, title = 'Synthetic browser fixture') {
  let calls = 0;
  let clock = Date.now();
  const server = gateway(config, async () => { calls++; return title; }, () => clock);
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => { server.close(); });
  const address = server.address();
  assert(address && typeof address !== 'string');
  const client = (token: string) => probe(config.cert, token, address.port);
  const send = client(alice);
  const { session } = await send(init);
  assert(session);
  return { send, session, client, calls: () => calls, advance: (ms: number) => { clock += ms; } };
}

test('configuration is mandatory, unique and scoped', () => {
  for (const invalid of [undefined, {}, { ...config, key: '' }, { ...config, clients: [] },
    { ...config, clients: [...config.clients, ...config.clients] },
    { ...config, clients: [{ ...config.clients[0], scope: 'admin' }] }]) {
    assert.throws(() => gateway(invalid, async () => ''));
  }
});

test('authorization on every method and per-credential session binding', async t => {
  const { send, session, client } = await start(t);
  assert.equal((await send(list, session)).status, 400);
  assert.equal((await send(ready, session)).status, 202);
  for (const method of ['POST', 'GET', 'DELETE']) {
    for (const token of ['', 'x'.repeat(43)]) {
      assert.equal((await client(token)(list, session, {}, method)).status, 401);
    }
  }
  assert.equal((await client(bob)(list, session)).status, 404);
  assert.equal((await client(bob)(list, session, {}, 'DELETE')).status, 404);
  const other = client(observer);
  const sid = (await other(init)).session;
  assert(sid && sid !== session);
  await other(ready, sid);
  assert.deepEqual((await other(list, sid)).body.result.tools, []);
  assert.equal((await other(call, sid)).status, 403);
  assert.equal((await send(list, session, {}, 'GET')).status, 405);
  assert.equal((await send(list, session, {}, 'DELETE')).status, 204);
  assert.equal((await send(call, session)).status, 404);
});

test('only the fixed title operation reaches the reader', async t => {
  const { send, calls, session } = await start(t);
  await send(ready, session);
  for (const url of ['http://localhost', 'http://169.254.169.254/', 'file:///data/profile',
    'https://fixture.invalid/title?redirect=1', 'https://fixture.invalid@viewer/', 'data:,x', null]) {
    const params = { ...call.params, arguments: { url } };
    assert.equal((await send({ ...call, params }, session)).body.error.code, -32602);
  }
  for (const name of ['browser_evaluate', 'browser_navigate', 'browser_snapshot', 'browser_click',
    'browser_take_screenshot', 'browser_file_upload', 'browser_run_code']) {
    const params = { ...call.params, name };
    assert.equal((await send({ ...call, params }, session)).body.error.code, -32602);
  }
  const params = { ...call.params, arguments: { ...call.params.arguments, script: 'forbidden' } };
  assert.equal((await send({ ...call, params }, session)).body.error.code, -32602);
  assert.equal((await send({ ...list, method: 'resources/read' }, session)).body.error.code, -32601);
  assert.equal(calls(), 0);
  assert.equal((await send(call, session)).body.result.content[0].text, 'Synthetic browser fixture');
  assert.equal(calls(), 1);
});

test('unrecognized output is withheld', async t => {
  const { send, session } = await start(t, 'private-body-canary');
  await send(ready, session);
  assert.deepEqual((await send(call, session)).body.error, { code: -32603, message: 'Fixture unavailable' });
});

test('transport, version, body and session limits', async t => {
  const { send, session, advance } = await start(t);
  assert.equal((await send(list)).status, 400);
  assert.equal((await send(ready, session, { Origin: 'https://example.invalid' })).status, 403);
  assert.equal((await send(ready, session, { Host: '127.0.0.1:9444' })).status, 403);
  assert.equal((await send(ready, session, { 'MCP-Protocol-Version': '2026-07-28' })).status, 400);
  assert.equal((await send(ready, session, { Accept: 'application/json' })).status, 406);
  assert.equal((await send(ready, session, { 'Content-Type': 'text/plain' })).status, 415);
  assert.equal((await send('x'.repeat(8193), session)).status, 413);
  assert.equal((await send('{', session)).status, 400);
  assert.equal((await send([call], session)).status, 400);
  for (let i = 0; i < 3; i++) assert.equal((await send(init)).status, 200);
  assert.equal((await send(init)).status, 429);
  advance(120_000);
  assert.equal((await send(ready, session)).status, 404);
});

test('one credential cannot consume another credential’s budget', async t => {
  const { send, session, advance, client } = await start(t);
  await send(ready, session);
  for (let i = 0; i < 28; i++) assert.equal((await send(list, session)).status, 200);
  assert.equal((await send(list, session)).status, 429);
  assert.equal((await client(bob)(init)).status, 200);
  advance(60_000);
  assert.equal((await send(list, session)).status, 200);
});
