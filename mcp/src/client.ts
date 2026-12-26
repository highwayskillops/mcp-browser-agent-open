// Test-only client. Certificate and tokens never leave this disposable run.
import { randomBytes } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { request } from 'node:https';
import { tmpdir } from 'node:os';
import { digest, endpoint } from './gateway.js';

export function setup() {
  const directory = mkdtempSync(tmpdir() + '/test-tls-');
  const token = () => randomBytes(32).toString('base64url');
  const alice = token(), bob = token(), observer = token();
  try {
    execFileSync('openssl', [
      'req', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:P-256', '-nodes',
      '-x509', '-days', '1', '-subj', '/CN=fixture', '-addext', 'subjectAltName=IP:127.0.0.1',
      '-keyout', 'key', '-out', 'cert',
    ], { cwd: directory, stdio: 'ignore' });
    const cert = readFileSync(directory + '/cert', 'utf8');
    const key = readFileSync(directory + '/key', 'utf8');
    const clients = [alice, bob, observer].map(token => ({
      hash: digest(token), scope: token === observer ? 'list' : 'read',
    }));
    return { alice, bob, observer, config: { cert, key, clients } };
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}

export const init = {
  jsonrpc: '2.0', id: 1, method: 'initialize',
  params: { protocolVersion: '2025-11-25', capabilities: {}, clientInfo: { name: 'probe', version: '1' } },
};
export const ready = { jsonrpc: '2.0', method: 'notifications/initialized' };
export const list = { jsonrpc: '2.0', id: 2, method: 'tools/list' };
export const call = { jsonrpc: '2.0', id: 3, method: 'tools/call',
  params: { name: 'fixture_title', arguments: { url: 'https://fixture.invalid/title' } } };

export function probe(ca: string, token: string, port = 9443) {
  return (message: object | string, session?: string, extra: Record<string, string> = {}, method = 'POST') =>
    new Promise<{ status: number; session?: string; body: any }>((resolve, reject) => {
      const data = method !== 'POST' ? '' : typeof message === 'string' ? message : JSON.stringify(message);
      const req = request(endpoint, {
        port, ca, rejectUnauthorized: true, agent: false, method, signal: AbortSignal.timeout(22_000),
        headers: {
          Host: '127.0.0.1:9443', Accept: 'application/json, text/event-stream',
          'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(data),
          ...(token && { Authorization: 'Bearer ' + token }),
          ...(session && { 'Mcp-Session-Id': session, 'MCP-Protocol-Version': '2025-11-25' }),
          ...extra,
        },
      }, response => {
        let text = '';
        response.on('error', reject);
        response.on('data', chunk => { text += chunk; });
        response.on('end', () => {
          try {
            resolve({ status: response.statusCode!, session: response.headers['mcp-session-id'] as string,
              body: text ? JSON.parse(text) : undefined });
          } catch { reject(Error('Invalid response')); }
        });
      });
      req.on('error', reject);
      req.end(data);
    });
}
