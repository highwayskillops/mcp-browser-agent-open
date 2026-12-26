# Offline MCP session check

This is a disposable integration test for a single synthetic document.
It uses an original, fixed Chromium pipe reader. Integrating Microsoft's
Playwright MCP is blocked by [bundled license terms](../THIRD_PARTY_NOTICES.md#excluded-dependency).
There is no MCP endpoint on the host. Keep the [desktop setup](../README.md)
unchanged. Never combine the two Compose files or reuse project names.

## Run and stop

Use a disposable Linux Docker Engine 28+ host with user namespaces,
Compose v2 (normalized JSON tested with 2.40.3) and Python 3. From the root
of a clean checkout, run the following in Bash. Choose an unused project name.
A network connection is needed during build only.

```bash
set -euo pipefail
python3 -B scripts/check_bootstrap.py
python3 -B -m unittest discover -s tests -v
git diff --check
docker compose config --format json | python3 -B scripts/check_runtime_config.py
fixture=(docker compose -p offline-fixture -f compose.mcp.yaml)
"${fixture[@]}" config --format json | python3 -B scripts/check_mcp_config.py
"${fixture[@]}" build
"${fixture[@]}" run --rm -T mcp --test dist/gateway.test.js dist/live.test.js
"${fixture[@]}" down
```

The test command starts and stops the server as a child. It removes the
container on exit. On interruption use the same project name and run
`docker compose -p offline-fixture -f compose.mcp.yaml down`. Never target
the personal project. The separate preflight rejects any unexpected
service, mount, publication, network or change to hardening. Review
normalized JSON differences on other Compose versions before use.

If a build proxy uses a private CA, supply its trusted public CA file as
a BuildKit secret. Replace the build command with
`docker build --secret id=proxy_ca,src="$BUILD_CA_FILE" -t offline-fixture-mcp mcp`.
Keep TLS verification enabled. No build secret is needed at runtime.

For faster checks using Node.js 24.22.3, npm 11.19.1 and OpenSSL 3 on
the development host, run the following. These tests inject a title reader.
Only the container live tests prove that Chromium actually starts.

```bash
cd mcp
npm ci --ignore-scripts --no-audit
npm run lint
npm run build
npm test
```

## What a pass establishes

- The live probe runs inside the offline service. It verifies the UID,
  loopback-only interfaces, absence of desktop paths, seccomp mode,
  effective capabilities and failure without configuration.
- It generates a one-day test certificate for 127.0.0.1 and three random
  256-bit bearer tokens. It passes the certificate, key and scoped SHA-256
  verifiers to the child over stdin. The child checks the IP, dates, key
  pair and verifier configuration before listening. No credential files
  persist. See [.env.example](../.env.example) for the configuration boundary.
- The client rejects an unrelated certificate, pins the trusted test
  certificate, checks the IP and uses TLS 1.3 at
  `https://127.0.0.1:9443/mcp`. It performs initialize, initialized,
  tools/list, tools/call and DELETE, and confirms session invalidation.
  A connection or HTTP 200 alone cannot pass. Test failures print no
  browser output. The gateway logs only readiness or a generic failure.
- Only the read scope can see and invoke `fixture_title`. List scope
  sees an empty tool set. The only argument is the exact identifier
  `https://fixture.invalid/title`. It never reaches DNS, the browser
  or a URL parser. Chromium loads a constant data document with
  default-src 'none', no scripts, redirects, forms or subresources.
  A private pipe creates one target and checks its ID, URL and title.
  Only an exact expected title can leave the gateway. The test checks
  that the body canary is absent. No page content can select a tool.
- A fresh temporary home and profile are removed after each call.
  The runner has no network route to the desktop, metadata service or
  Internet, no desktop volumes and no TCP debugging listener. All
  processes inside the fixture share one trust boundary. The checks do
  not attest the entire browser sandbox. See [SECURITY](../SECURITY.md).

## Transport and client limits

This is a restricted subset of the [2025-11-25 Streamable HTTP
transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
and [lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle).
The [2026-07-28 version](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
uses per-request metadata and removes the initialization handshake.
The probe deliberately exercises the earlier stateful protocol only.
It requires a single UTF-8 JSON POST with Content-Length, both standard
Accept types, no Origin, the fixed Host, and the negotiated version and
session headers after initialization. GET returns 405. No SSE, batch,
stream resumption, chunked uploads or unsolicited client messages.

Each credential owns up to four sessions with two-minute absolute
lifetimes. Budgets are fixed windows of 30 requests per credential and
120 total per minute. These include denied requests at their respective
checks. Limits include 32 connections, 8 KiB each for headers and body,
five seconds for TLS and headers, eight seconds for request receipt,
25 seconds for socket inactivity and one browser at a time with a
15-second deadline. This small shared test budget cannot prevent denial
of service by a malicious local process.

The probe uses its own test bearer scheme. For authenticated remote use,
implement [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
including OAuth 2.1, protected-resource metadata, audience validation,
scopes, expiry and discovery before exposing a service.
[ChatGPT protected tools](https://github.com/openai/openai-apps-sdk-examples/tree/18cc38e78a968712c357bacdc3c79fead5bfc6b4/authenticated_server_python)
use OAuth and authentication challenges. Plan OAuth for protected Claude
remote connectors. [Claude Code](https://github.com/anthropics/claude-code/blob/12922d7e5f82e34763a16a680690f654dc9ac214/CHANGELOG.md)
also supports configured headers and OAuth sign-in. These modes are
client-specific. No ChatGPT or Claude compatibility was tested.

[Playwright MCP documentation](https://github.com/microsoft/playwright-mcp#readme)
warns that origin lists do not cover redirects and the server does not
provide a security boundary. Any future adapter must keep the sandbox,
network isolation and exact tool and output restrictions. Do not forward
model parameters to a general-purpose MCP server.
