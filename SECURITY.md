# Security policy

This project is in bootstrap and is not suitable for production use.

Report suspected vulnerabilities privately through GitHub private vulnerability reporting if enabled, or contact a maintainer privately to arrange a secure channel. Do not post exploit details, credentials, user data or access tokens in public issues.

Planned security boundaries include isolated browser profiles, authenticated TLS, restricted MCP capabilities, explicit approvals, privacy-aware outputs, and protected local storage. No raw CDP or VNC endpoint may be exposed publicly. Browser extensions are untrusted unless explicitly approved; privileged profiles must not load arbitrary extensions. These controls are design requirements, not implemented guarantees.

Do not use the project to access accounts or systems without authorization.
