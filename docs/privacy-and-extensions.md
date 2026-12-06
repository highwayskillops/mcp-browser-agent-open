# Privacy broker and browser compatibility

Status: design proposal, not implemented.

## Privacy broker

Store personal data and provider credentials in a separate trusted local service, encrypted at rest with keys separate from stored ciphertext. In self-hosted mode, local means the trusted deployment, not necessarily the user's physical device. Keep provider credentials in scoped adapters, never in prompts or model-readable tools.

Models request restricted operations using opaque, task-scoped references (for example a form field reference). The broker evaluates user, task, origin, action, field, recipient, expiry and approval policy. The trusted executor resolves values only at the approved destination. Models receive a minimal result or safe derived answer, not raw values. References must be unguessable, non-reusable across tasks, and revocable. Avoid equality or query oracles, arbitrary expressions and unrestricted decryption.

Treat web content, model output and extensions as untrusted. Mask or deny sensitive DOM, screenshots, accessibility trees, downloads, clipboard, URLs, error messages, logs and tool responses before model egress. Raw browser control cannot coexist with a promise of confidential operation; isolate secret-bearing flows and fail closed when safe redaction cannot be established. Deny untrusted extensions and arbitrary network access in sensitive contexts. Verify exact destination and action at execution time. Do not promise anonymity or zero disclosure: sites receive values needed for the task, derived information can identify a person, and a compromised trusted host can expose data. Direct messages to external models are outside this guarantee unless routed through the broker. Offer local-model or manual completion when raw data is required; explicit consent is required for external disclosure.

Acceptance tests should use synthetic canary secrets and inspect all model-bound payloads, screenshots, logs, tool outputs and extension/network paths. Test cross-task reference abuse, prompt injection, permission denial, and recovery. Never test with real personal data.

## Browser compatibility

Use a full graphical Chromium runtime with a persistent profile, regular browser UI and supported Manifest V3 extensions. Direct install from Chrome Web Store, enable/disable, toolbar or popup behavior, updates, and persistence across restart are acceptance goals to verify on the exact browser build. Do not assume Playwright's bundled Chromium supports every store workflow. Prefer supported installation mechanisms; do not bypass signatures, policies or store terms. Evaluate browser distributions and extension licensing before adoption. Legacy Chrome Apps and extensions requiring unavailable OS or Google-specific services are not guaranteed.

Separate extension-enabled personal profiles from restricted agent and vault contexts; no untrusted extension may observe secrets or act as a bypass around approval controls. Use explicit permission review and allowlists in agent profiles. An extension's own external data transfers are not controlled merely by masking model inputs.

References:
- https://playwright.dev/docs/chrome-extensions
- https://support.google.com/chrome/answer/2664769
- https://developer.chrome.com/docs/extensions/develop/migrate/mv2-deprecation-timeline
