"""Dependency-free checks for the repository foundation."""
from pathlib import Path
import sys

REQUIRED = (
    "LICENSE", "README.md", ".gitignore", ".env.example",
    "CONTRIBUTING.md", "SECURITY.md", "CODE_OF_CONDUCT.md",
    "CHANGELOG.md", "THIRD_PARTY_NOTICES.md",
    "docs/privacy-and-extensions.md", ".github/workflows/ci.yml",
)


def check(root: Path) -> list[str]:
    errors = []
    for name in REQUIRED:
        path = root / name
        if not path.is_file():
            errors.append(f"Missing {name}")
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            errors.append(f"Unreadable {name}")
            continue
        if not content.strip():
            errors.append(f"Empty {name}")
        if not content.endswith("\n"):
            errors.append(f"Missing final newline: {name}")
        if any(line.rstrip() != line for line in content.splitlines()):
            errors.append(f"Trailing whitespace: {name}")
    if (root / ".env").exists():
        errors.append("Local .env must not be in a clean checkout")
    return errors


if __name__ == "__main__":
    issues = check(Path(__file__).resolve().parents[1])
    for issue in issues:
        print(issue, file=sys.stderr)
    sys.exit(bool(issues))
