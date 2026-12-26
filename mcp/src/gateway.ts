import { createHash, createPrivateKey, randomBytes, timingSafeEqual, X509Certificate } from 'node:crypto';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { createServer } from 'node:https';

export const protocol = '2025-11-25';
export const endpoint = 'https://127.0.0.1:9443/mcp';
export const fixture = 'https://fixture.invalid/title';
const tool = {
  name: 'fixture_title',
  description: 'Read the title of the built-in synthetic document.',
  inputSchema: {
    type: 'object', additionalProperties: false, required: ['url'],
    properties: { url: { type: 'string', enum: [fixture] } },
  },
  annotations: { readOnlyHint: true, openWorldHint: false },
};

type RecordValue = Record<string, unknown>;
function object(value: unknown): value is RecordValue {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function only(value: RecordValue, keys: string[]) {
  return Object.keys(value).every(key => keys.includes(key));
}

export function digest(token: string) {
  return createHash('sha256').update(token).digest('hex');
}

function credentials(raw: unknown) {
  if (!Array.isArray(raw) || !raw.length || raw.length > 16) throw Error();
  const seen = new Set<string>();
  return raw.map(item => {
    if (!object(item) || typeof item.hash !== 'string' || !/^[a-f0-9]{64}$/.test(item.hash)
        || seen.has(item.hash) || (item.scope !== 'list' && item.scope !== 'read')) throw Error();
    seen.add(item.hash);
    return { hash: Buffer.from(item.hash, 'hex'), read: item.scope === 'read', limit: budget(30) };
  });
}

function budget(max: number) {
  let start = -Infinity;
  let used = 0;
  return (time: number) => {
    if (time >= start + 60_000) {
      start = time;
      used = 0;
    }
    return ++used <= max;
  };
}

type Session = { owner: number; expires: number; ready: boolean };

export function gateway(config: unknown, readTitle: () => Promise<string>, now = () => performance.now()) {
  if (!object(config) || typeof config.cert !== 'string' || typeof config.key !== 'string')
    throw Error();
  const cert = new X509Certificate(config.cert);
  if (!cert.checkPrivateKey(createPrivateKey(config.key)) || !cert.checkIP('127.0.0.1')
      || Date.parse(cert.validTo) <= Date.now() || Date.parse(cert.validFrom) > Date.now()) throw Error();
  const clients = credentials(config.clients);
  const sessions = new Map<string, Session>();
  const globalLimit = budget(120);
  let busy = false;

  async function handle(req: IncomingMessage, res: ServerResponse) {
    const h = req.headers;
    res.setHeader('Cache-Control', 'no-store');
    res.setHeader('Connection', 'close');
    function send(status: number, body?: object) {
      if (body) res.setHeader('Content-Type', 'application/json');
      res.writeHead(status);
      res.end(body && JSON.stringify(body));
    }
    if (!globalLimit(now())) return send(429);
    if (h.host !== '127.0.0.1:9443' || h.origin !== undefined
        || Object.values(req.headersDistinct).some(values => values && values.length > 1))
      return send(403);
    const token = /^Bearer ([A-Za-z0-9_-]{43})$/.exec(h.authorization ?? '')?.[1];
    const hash = Buffer.from(digest(token ?? ''), 'hex');
    const owner = clients.findIndex(client => timingSafeEqual(hash, client.hash));
    const client = clients[owner];
    if (!token || !client) {
      res.setHeader('WWW-Authenticate', 'Bearer realm="fixture"');
      return send(401);
    }
    if (!client.limit(now())) return send(429);
    if (req.url !== '/mcp') return send(404);
    if (req.method !== 'POST' && req.method !== 'DELETE') {
      res.setHeader('Allow', 'POST, DELETE');
      return send(405);
    }
    const sid = h['mcp-session-id'];
    const version = h['mcp-protocol-version'];
    if ((version !== undefined || sid !== undefined) && version !== protocol) return send(400);
    if (sid !== undefined && typeof sid !== 'string') return send(400);
    if (h['transfer-encoding'] || h['content-encoding']) return send(400);
    const length = Number(h['content-length'] ?? 0);
    if (length > 8192) return send(413);
    for (const [id, session] of sessions) {
      if (session.expires <= now()) sessions.delete(id);
    }
    if (req.method === 'DELETE') {
      if (!sid || length) return send(400);
      if (sessions.get(sid)?.owner !== owner) return send(404);
      sessions.delete(sid);
      return send(204);
    }
    const accept = h.accept?.toLowerCase().split(',').map(item => item.trim());
    if (!accept?.includes('application/json') || !accept.includes('text/event-stream')) return send(406);
    if (!/^application\/json(?:;\s*charset=utf-8)?$/i.test(h['content-type'] ?? '')) return send(415);
    if (!length) return send(400);
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk);
    let msg: unknown;
    try {
      msg = JSON.parse(new TextDecoder('utf8', { fatal: true }).decode(Buffer.concat(chunks)));
    } catch {
      return send(400);
    }
    if (!object(msg) || msg.jsonrpc !== '2.0' || typeof msg.method !== 'string'
        || !only(msg, ['jsonrpc', 'id', 'method', 'params'])) return send(400);
    const { id, method, params = {} } = msg;
    const session = sid ? sessions.get(sid) : undefined;
    if (sid !== undefined && (!session || session.owner !== owner || session.expires <= now()))
      return send(404);
    if (method === 'notifications/initialized' && id === undefined) {
      if (!session || session.ready || !object(params) || !only(params, [])) return send(400);
      session.ready = true;
      return send(202);
    }
    if (!Number.isSafeInteger(id) && !(typeof id === 'string' && id.length <= 128)) return send(400);
    const result = (value: object) => send(200, { jsonrpc: '2.0', id, result: value });
    const error = (code: number, message: string) => send(200, { jsonrpc: '2.0', id, error: { code, message } });
    const invalid = () => error(-32602, 'Invalid parameters');
    if (!object(params)) return invalid();
    if (method === 'initialize') {
      if (sid !== undefined || params.protocolVersion !== protocol || !object(params.capabilities)
          || !object(params.clientInfo) || typeof params.clientInfo.name !== 'string'
          || typeof params.clientInfo.version !== 'string') return invalid();
      if ([...sessions.values()].filter(s => s.owner === owner).length >= 4) return send(429);
      const key = randomBytes(32).toString('base64url');
      sessions.set(key, { owner, expires: now() + 120_000, ready: false });
      res.setHeader('Mcp-Session-Id', key);
      return result({ protocolVersion: protocol, capabilities: { tools: {} },
        serverInfo: { name: 'fixture-gateway', version: '0.1.0' } });
    }
    if (!session?.ready) return send(400);
    if (method === 'ping') return result({});
    if (method === 'tools/list') return only(params, []) ? result({ tools: client.read ? [tool] : [] }) : invalid();
    if (method !== 'tools/call') return error(-32601, 'Method not found');
    if (!client.read) {
      res.setHeader('WWW-Authenticate', 'Bearer error="insufficient_scope", scope="read"');
      return send(403);
    }
    if (!only(params, ['name', 'arguments']) || params.name !== tool.name
        || !object(params.arguments) || !only(params.arguments, ['url'])
        || params.arguments.url !== fixture) return invalid();
    if (busy) return send(429);
    busy = true;
    try {
      const title = await readTitle();
      if (title !== 'Synthetic browser fixture' || session.expires <= now()
          || !sid || sessions.get(sid) !== session) throw Error();
      return result({ content: [{ type: 'text', text: title }] });
    } catch {
      return error(-32603, 'Fixture unavailable');
    } finally {
      busy = false;
    }
  }

  const server = createServer({
    cert: config.cert, key: config.key, minVersion: 'TLSv1.3',
    handshakeTimeout: 5000, headersTimeout: 5000, requestTimeout: 8000,
    connectionsCheckingInterval: 1000, maxHeaderSize: 8192,
  }, (req, res) => {
    handle(req, res).catch(() => res.destroy());
  });
  server.maxConnections = 32;
  server.maxRequestsPerSocket = 1;
  server.setTimeout(25_000);
  return server;
}
