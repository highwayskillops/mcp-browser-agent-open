# Agent Browser

Agent Browser is an MIT-licensed, self-hosted workspace for a person and, in
future, their AI agents. This experimental release runs graphical Chromium
with a persistent personal profile and an authenticated noVNC viewer. Use
synthetic data for evaluation. It has not been audited for production.

## Start on a Linux VPS

Use a dedicated, patched host with Docker Engine 28 or later, Compose v2,
Python 3 and working unprivileged user namespaces. Run from the repository
root on the VPS. Keep the same project name and directory across upgrades.
Read [the security boundaries](SECURITY.md) before starting.

```sh
docker compose config --format json | python3 scripts/check_runtime_config.py
docker compose build
docker compose run --rm --no-deps viewer password
docker compose up -d --wait --wait-timeout 90
docker compose ps
```

Choose a unique password from a password manager (20–72 printable ASCII
characters without spaces). The setup command writes a bcrypt hash into
the viewer's named volume. No secret belongs in an environment file.
[.env.example](.env.example) documents the optional host port.

On your workstation, forward the viewer over SSH, replacing the example
destination with your VPS login. Only an SSH client and a browser are needed.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:6080:127.0.0.1:6080 user@vps
```

Visit [the local viewer](http://127.0.0.1:6080/vnc.html), sign in as
`viewer` and click **Connect**. Use the numeric loopback address. If you
exported another `VIEWER_PORT` on the VPS, use that port for the remote
end of the tunnel. Never publish the viewer through a public proxy.

```sh
docker compose restart
docker compose stop
docker compose up -d --wait
```

The `personal` named volume holds Chromium's user data, including extension
state and settings. Removing volumes destroys stored data. See the
[operations and test guide](docs/runtime-preflight.md) for password
rotation, sandbox checks, recovery and the synthetic Manifest V3 test.

## Verification

```sh
python3 scripts/check_bootstrap.py
python3 -B -m unittest discover -s tests -v
```

The offline tests require no Docker daemon. With the synthetic session
running, use `python3 -B tests/live_viewer.py -v` on the VPS to check
authentication and the WebSocket connection.

## Optional offline MCP experiment

Run the [HTTPS fixture check](docs/mcp.md) separately on a disposable
Linux test host. It starts a client and a gateway on container loopback,
reads one built-in title with a fresh Chromium and exits. No ports,
desktop volumes or live sites are involved. The Playwright MCP dependency
is blocked on bundled licenses. There is no client interoperability claim.

## Roadmap

Playwright MCP, remote access for agents, model adapters, approval flows,
scheduling, Telegram and a privacy broker remain future work. See
[privacy and extensions](docs/privacy-and-extensions.md) for the design.
Extension compatibility depends on the browser build and external services.

## Contributing and license

Read [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Original code uses the
[MIT license](LICENSE). [Third-party notices](THIRD_PARTY_NOTICES.md)
cover separately licensed components and the adapted seccomp policy.
