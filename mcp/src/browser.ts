import { spawn } from 'node:child_process';
import { mkdtemp, rm } from 'node:fs/promises';
import type { Readable, Writable } from 'node:stream';
import { setTimeout as delay } from 'node:timers/promises';

// No user input enters this document, browser arguments or pipe protocol.
const documentURL = 'data:text/html;charset=utf-8,' + encodeURIComponent(
  `<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'">` +
  '<title>Synthetic browser fixture</title><p>private-body-canary</p>',
);

export async function chromiumTitle(): Promise<string> {
  const home = await mkdtemp('/tmp/fixture-');
  const browser = spawn('/usr/lib/chromium/chromium', [
    '--headless', '--remote-debugging-pipe', '--user-data-dir=' + home + '/profile',
    '--no-first-run', '--disable-extensions', '--disable-background-networking',
    '--disable-sync', '--disable-component-update', '--disable-breakpad', 'about:blank',
  ], {
    env: { HOME: home, PATH: '/usr/bin:/bin' },
    stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'],
    detached: true,
  });
  const closed = new Promise<void>(resolve => browser.once('close', () => resolve()));
  const input = browser.stdio[3] as Writable;
  const output = browser.stdio[4] as Readable;
  function stop() {
    if (browser.pid) {
      try { process.kill(-browser.pid, 'SIGKILL'); } catch { /* already exited */ }
    }
  }
  browser.on('error', stop);
  input.on('error', stop);
  const timeout = setTimeout(stop, 15_000);
  // Chromium's pipe uses NUL-delimited JSON. Only poll the new target's metadata.
  try {
    input.write(JSON.stringify({ id: 1, method: 'Target.createTarget', params: { url: documentURL } }) + '\0');
    let buffer = '';
    let targetId: string | undefined;
    let id = 1;
    output.setEncoding('utf8');
    for await (const chunk of output) {
      buffer += chunk;
      if (buffer.length > 65536) throw Error();
      let end: number;
      while ((end = buffer.indexOf('\0')) >= 0) {
        const msg = JSON.parse(buffer.slice(0, end));
        buffer = buffer.slice(end + 1);
        if (msg.id !== id) continue;
        if (msg.error) throw Error();
        if (id === 1) {
          targetId = msg.result.targetId;
          if (!targetId) throw Error();
        } else {
          const page = msg.result.targetInfo;
          if (page.type !== 'page' || page.targetId !== targetId) throw Error();
          if (page.url === documentURL && page.title === 'Synthetic browser fixture') return page.title;
          await delay(50);
        }
        input.write(JSON.stringify({ id: ++id, method: 'Target.getTargetInfo', params: { targetId } }) + '\0');
      }
    }
    throw Error();
  } finally {
    clearTimeout(timeout);
    stop();
    await closed;
    await rm(home, { recursive: true, force: true, maxRetries: 3 });
  }
}
