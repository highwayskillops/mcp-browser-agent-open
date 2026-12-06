# Contributing

Use one task per branch (`task/NNN-short-slug`) and open a pull request against main. Do not commit directly to main. Describe changes, exact verification commands, limitations and security implications. Include tests and lint for new code. Maintainers review and merge only after required checks pass.

Run the current bootstrap checks:

```sh
python3 scripts/check_bootstrap.py
python3 -m unittest discover -s tests -v
```

Use English for code, comments, documentation and commits. Do not include credentials, private infrastructure details, browser profiles or personal information. Verify dependencies and reused code have approved permissive licenses (MIT, Apache-2.0 or BSD), preserve notices, and document them in THIRD_PARTY_NOTICES.md. Do not copy GPL or AGPL code. Discuss exceptions before adoption.
