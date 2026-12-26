# Runtime operations and verification

Follow the [VPS quick start](../README.md) in a clean checkout. The
[security policy](../SECURITY.md) describes the trust boundary.

## Before startup

```bash
set -euo pipefail
docker --version
docker compose version
timeout 15s docker info
python3 -B scripts/check_bootstrap.py
python3 -B -m unittest discover -s tests -v
docker compose config --format json | python3 -B scripts/check_runtime_config.py
VIEWER_PORT=16080 docker compose config --format json | python3 -B scripts/check_runtime_config.py
```

Run the preflight from the repository root after every override. It requires
both services, non-root numeric identities, dropped capabilities,
no-new-privileges, no host namespaces and enabled health checks. It compares
the browser's seccomp option to the project path. Inspect the policy file and
verify the running sandbox separately. Never mount the Docker socket.

The browser and viewer must use separate networks, including the implicit
default network. Only the viewer may publish one TCP mapping from
`127.0.0.1:${VIEWER_PORT:-6080}` to port 6080. Use the project volume keys.
Only the browser mounts `personal` at `/data/profile`. Only the viewer mounts
`viewer_auth` at `/data/auth`. Both mounts are writable. Both services mount
`rfb` at `/data/rfb`, writable for the browser and read-only for the viewer.
The preflight rejects reuse of these volumes at other paths, including
aliases with the same Docker name. Never scale either service or start two
browsers on one volume.

The browser needs kernel support and local policy permission for
unprivileged user namespaces. Use a maintained VPS kernel and verify
the host permits nesting. The included seccomp policy is read by Compose
when creating the container. Recreate it after changing that file.
Check available memory and disk space. The browser has a 1 GiB shared
memory limit. Docker health checks alone do not restart unhealthy services.

## Live checks

Use a disposable deployment for testing. For example, export
`COMPOSE_PROJECT_NAME=agent-browser-test` and `VIEWER_PORT=16080` **before**
the quick start and keep both exported for every test command. Adjust
the remote tunnel port. Choose a new synthetic password.

```sh
docker compose ps
docker compose port viewer 6080
python3 -B tests/live_viewer.py -v
docker compose exec browser id
docker compose exec browser cat /proc/net/tcp /proc/net/tcp6
docker compose exec viewer cat /proc/net/tcp /proc/net/tcp6
```

The live tests prompt for the password and check denied requests,
authenticated resources and cross-origin rejection. The WebSocket test
completes RFB 3.8 negotiation, requires a successful SecurityResult, sends
a shared ClientInit and reads ServerInit with nonzero dimensions. A separate
test repeats this exchange on three fresh connections. Repeat the suite
after `docker compose restart` and `docker compose up -d --wait`.
Run on the VPS with the same host port as Compose. Never pass the password
in arguments. Check from a second host that the viewer is unreachable
without SSH. Expect no TCP listener for
VNC, X11 or CDP. Container DNS may use a loopback listener. Inside the
viewer, nginx listens on 6080 and websockify on 127.0.0.1:6081.

Open `chrome://sandbox` in the remote desktop. Verify namespace, PID and
network isolation and Seccomp-BPF. Investigate any missing protection
before using the deployment. Check `chrome://version` for the personal
profile path. The health checks probe X11, the Chromium profile window,
RFB security negotiation, a Basic challenge, the verifier and websockify.
The socket probe accepts partial reads within one two-second deadline.
These checks cannot establish renderer confinement or end-to-end UI behavior.

## Synthetic Manifest V3 persistence test

1. In the disposable profile, open `chrome://extensions`. Enable Developer
   mode, choose **Load unpacked**, select the directory
   `/opt/profile-counter` and click **Open**. This is the repository's
   original storage-only fixture. The runtime never auto-installs it.
2. Pin **Agent Browser Profile Counter** to the toolbar. Open the popup,
   click **Increment** and record the value.
3. Run `docker compose restart` and then `docker compose up -d --wait`.
   Reconnect using noVNC. Check the pin and counter. Repeat with
   `docker compose up -d --force-recreate --wait` to test volume reuse.
4. Remove the fixture and disable Developer mode. Separately verify store
   installation, permission prompts, enable/disable, updates and removal
   on the exact browser build using an authorized extension. Respect all
   signature checks and store policies.

## Stop, rotate or recover

```sh
docker compose stop
docker compose ps -a
docker compose up -d --wait
```

On SIGTERM the supervisor allows Chromium up to 30 seconds to save state
before stopping Openbox and TigerVNC. Docker allows 45 seconds overall.
Closing the last browser window may trigger the restart policy. Use
Compose to stop the session. A restart drops the WebSocket. Reconnect
once both services are healthy.

To rotate credentials, stop the viewer, run the initialization command
again and start the service. Close cached client sessions.

```sh
docker compose stop viewer
docker compose run --rm --no-deps viewer password
docker compose up -d --wait
```

Inspect `docker compose ps -a` and `docker compose logs --tail 20` locally.
Child output is suppressed. Check for an uninitialized verifier, ownership
of the volumes, host namespace restrictions or a profile held by another
process. After a shutdown Chromium can leave a SingletonLock symlink.
The browser hostname stays stable across recreations. Never delete locks
blindly. Stop all writers and back up the volume before manual recovery.

Rebuild regularly using `docker compose build --no-cache` for updated
Debian packages. Review the pinned base image and seccomp source separately.
Use `docker compose down` to remove containers while retaining volumes.
Never use the volume removal option on data you need.
