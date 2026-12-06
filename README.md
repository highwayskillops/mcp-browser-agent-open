# Agent Browser

An MIT-licensed, self-hosted browser workspace for people and their AI agents. Delegate everyday web tasks, choose your model, and retain control of your browser and personal data.

**Status: bootstrap only.** Browser runtime, Docker Compose deployment, MCP connectivity, extensions, model adapters and privacy controls are planned, not implemented. No production deployment is available.

## Project goals

- A full graphical Chromium browser with persistent profiles, remote manual control, and support for compatible Chrome Web Store extensions.
- A secure MCP gateway for authorized browser tasks and multiple AI clients.
- A privacy broker that lets agents request scoped operations without receiving raw personal data by default.
- Human approval of consequential actions; live task view, pause and stop.
- Optional autonomous jobs, scheduling, Telegram control and model adapters.
- Everyday no-code workflows such as comparison and form preparation.

## Quick start (development checks only)

Requires Git and Python 3. Clone this repository, change into its directory, and run:

```sh
python3 scripts/check_bootstrap.py
python3 -m unittest discover -s tests -v
```

A five-minute Docker Compose quick start is a future runtime milestone; there is no compose file yet.

## Design boundaries

See [privacy and extensions design](docs/privacy-and-extensions.md). Browser compatibility and privacy controls require end-to-end verification; no claim of universal extension support or zero disclosure is made. Use only authorized accounts and services.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE). Third-party components retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
