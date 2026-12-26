import { gateway } from './gateway.js';
import { chromiumTitle } from './browser.js';

function fail(): never {
  console.error('Gateway unavailable');
  process.exit(1);
}

try {
  let config = '';
  process.stdin.setEncoding('utf8');
  for await (const chunk of process.stdin) {
    config += chunk;
    if (config.length > 32_768) fail();
  }
  const server = gateway(JSON.parse(config), chromiumTitle);
  config = '';
  server.on('error', fail);
  server.listen(9443, '127.0.0.1', () => console.log('Ready'));
  process.on('SIGTERM', () => server.close());
} catch {
  fail();
}
