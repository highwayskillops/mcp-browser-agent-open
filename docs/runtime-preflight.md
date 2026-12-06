# Browser runtime preflight

Status: implementation preparation only. No browser image, Compose service,
remote viewer or runtime authentication is implemented by this change.

## Contract

The planned Compose browser service runs as a non-root numeric UID/GID,
with no added capabilities, no host namespace sharing and an enabled
health check. A named volume at /data/profile persists browser state.
Only a viewer port (6080) may be published, bound to loopback. Raw VNC
and CDP must not be published. Remote access must use a separately
authenticated and encrypted access path before production use. The
browser sandbox must remain enabled; do not fix container sandbox
issues by adding privileges or disabling the browser sandbox.

When a Compose implementation exists, run from the repository root:

```sh
docker compose config --format json | python3 scripts/check_runtime_config.py
```

This checks selected configuration invariants, not actual networking,
authentication, sandboxing, process health or secret isolation.
The checker intentionally rejects bind mounts and host namespaces for
this initial runtime contract. Revisit the contract explicitly if later
services require different controls.

## Extension fixture

The original MIT-licensed synthetic extension in
tests/fixtures/profile-counter requests only storage permission. After
the runtime is available, load the unpacked fixture in a dedicated test
profile using a supported developer installation mechanism. Open its
popup, increment the counter, restart the browser container without
deleting its profile volume, and verify the count survives. Remove the
fixture afterward. Do not use real account data. This is not a substitute
for testing Chrome Web Store installation, updates, permissions and
real extension compatibility.

## Dependency gate

The chosen graphical browser, display server, VNC server, viewer,
container base and transitive runtime components must be reviewed against
the project license policy before adoption. noVNC is primarily MPL-2.0
and x11vnc is GPL-2.0; neither is presently included. Chromium
distributions may include separately licensed third-party components.
Do not copy or install unapproved dependencies in the project.

Sources:
- https://novnc.com/info.html
- https://github.com/LibVNC/x11vnc
- https://chromium.googlesource.com/chromium/src/+/main/docs/adding_to_third_party.md

## Available checks

```sh
python3 scripts/check_bootstrap.py
python3 -m unittest discover -s tests -v
```

These execute only repository, configuration and fixture unit checks.
Real browser and restart tests remain pending.
