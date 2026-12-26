# Security policy

This runtime is experimental. Test only with synthetic data on a trusted,
dedicated host. Use only authorized accounts and services. Report suspected
vulnerabilities privately through GitHub private vulnerability reporting if
enabled, or contact a maintainer to agree on a secure channel. Keep exploit
details, credentials, profiles, screenshots and logs out of public issues.

## Remote control

- Require Docker Engine 28+ to avoid older loopback publication behavior on
  shared networks. Keep the firewall closed to the viewer, VNC and CDP on
  IPv4 and IPv6. Use an authenticated SSH tunnel with host key verification.
  HTTP Basic and WebSockets use cleartext inside the tunnel endpoints.
  Protect both hosts. Never grant untrusted users access to the Docker daemon.
- nginx challenges requests for noVNC assets and WebSocket upgrades. It
  checks the numeric loopback Host and requires a matching Origin on upgrades.
  Only nginx is published, on host IPv4 loopback. websockify listens on the
  viewer container's loopback. The browser uses a different Docker network.
- TigerVNC accepts unauthenticated RFB **only over a private Unix socket**.
  The shared socket volume is mounted read-only by the viewer. A process
  with socket access has full desktop control. Never reuse this volume or
  attach other containers to the gateway network. X11 TCP is disabled.
  No remote debugging endpoint is configured.
- The viewer is a single-user desktop. Anyone with access can read pages,
  install extensions, change settings and interact with files. Treat both
  containers as trusted. Use a dedicated client browser session and close
  it and the tunnel when done. Basic credentials may remain cached.
  Restart the viewer on password rotation to disconnect existing clients.
- Only a bcrypt verifier is stored in the viewer volume. The supervisor
  suppresses child output and nginx access and error logs to avoid leaking
  URLs, headers and browser data. Do not enable tracing or put credentials
  into arguments, environment variables or query strings.

## Isolation and residual risk

Both services run as numeric UID/GID 10001, drop all capabilities and
set no-new-privileges. Docker's init process reaps children. The browser
uses an [adapted seccomp profile](runtime/chromium-seccomp.json). Relative
to the pinned Moby source it permits chroot, unshare(CLONE_NEWUSER) and
removes the user, PID and network namespace bits from both clone masks
(0x7e020000 to 0x0e020000). The kernel still enforces permissions. The
viewer uses Docker's default policy. User namespaces increase kernel attack
surface. Review profile drift and host AppArmor, SELinux and ptrace policies.
Keep the browser sandbox on. If sandbox startup fails, stop and diagnose
the host. Never grant capabilities or disable confinement to recover.

The personal volume is writable only within the browser service in this
stack. It may contain cookies, history and tokens in plaintext. Protect host
storage and backups with encryption. Browser downloads outside the profile
are ephemeral. There is no egress filter or privacy broker. Restrict cloud
metadata and private network access at the host boundary. Treat sites,
extensions and downloaded files as untrusted. Review permissions and use
supported installation paths. Disable developer mode after fixture tests.

Future agents and vaults must have separate services, identities, storage,
networks and access controls. Never share the personal profile, display,
RFB socket, credentials or debugging access with them. This deployment
provides no automated approval, redaction or multi-tenant isolation.
