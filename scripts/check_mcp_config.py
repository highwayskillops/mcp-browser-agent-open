"""Accept only the standalone, disconnected fixture service in Compose JSON."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(config):
    if not isinstance(config, dict) or set(config) - {"name", "services"}:
        return ["Unexpected project resources"]
    services = config.get("services")
    if not isinstance(services, dict) or set(services) != {"mcp"}:
        return ["Expected only mcp"]
    service = services["mcp"]
    if not isinstance(service, dict):
        return ["Invalid service"]
    # A positive list excludes all mounts, namespaces, port publications,
    # added capabilities, environment overrides, secrets and extra build inputs.
    expected = {
        "build": {"context": str(ROOT / "mcp"), "dockerfile": "Dockerfile"},
        "cap_drop": ["ALL"],
        "init": True,
        "mem_limit": "1073741824",
        "network_mode": "none",
        "pids_limit": 192,
        "read_only": True,
        "security_opt": ["no-new-privileges:true", "seccomp=./runtime/chromium-seccomp.json"],
        "shm_size": "268435456",
        "tmpfs": ["/tmp:rw,nosuid,nodev,noexec,size=256m,mode=1777"],
        "ulimits": {"core": {}},
        "user": "12001:12001",
    }
    normalized = dict(service)
    for key in ("command", "entrypoint"):
        if normalized.get(key) is None:
            normalized.pop(key, None)
    if json.dumps(normalized, sort_keys=True) != json.dumps(expected, sort_keys=True):
        return ["Unexpected MCP service configuration"]
    return []


if __name__ == "__main__":
    try:
        errors = check(json.load(sys.stdin))
    except (ValueError, RecursionError):
        errors = ["Invalid Compose JSON"]
    for error in errors:
        print(error, file=sys.stderr)
    sys.exit(bool(errors))
