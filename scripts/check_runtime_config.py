"""Check selected browser runtime invariants in normalized Compose JSON.

This is a preflight check, not a security audit or a running-browser test.
"""
import json
import re
import sys


def check(config):
    errors = []
    services = config.get("services", {})
    browser = services.get("browser")
    if not isinstance(browser, dict):
        return ["Missing browser service"]
    if not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", str(browser.get("user", ""))):
        errors.append("Browser must specify a non-root numeric UID:GID")
    if browser.get("privileged") or browser.get("network_mode") == "host":
        errors.append("Privileged and host networking are forbidden")
    if browser.get("pid") == "host" or browser.get("ipc") == "host":
        errors.append("Host PID/IPC sharing is forbidden")
    if browser.get("cap_add"):
        errors.append("Browser must not add Linux capabilities")
    if "ALL" not in browser.get("cap_drop", []):
        errors.append("Browser must drop all capabilities")
    if any(str(x) in ("no-new-privileges:false", "no-new-privileges=false")
           for x in browser.get("security_opt", [])) or not any(str(x) in ("no-new-privileges", "no-new-privileges:true",
                          "no-new-privileges=true")
               for x in browser.get("security_opt", [])):
        errors.append("Browser must set no-new-privileges")
    mounts = browser.get("volumes", [])
    profile = [m for m in mounts if isinstance(m, dict)
               and m.get("target") == "/data/profile"]
    if (len(profile) != 1 or profile[0].get("type") != "volume"
            or not profile[0].get("source")
            or profile[0].get("source") not in config.get("volumes", {})
            or profile[0].get("read_only")):
        errors.append("Browser must mount a declared writable profile volume")
    for name, service in services.items():
        for mount in service.get("volumes", []):
            if not isinstance(mount, dict) or mount.get("type") == "bind":
                errors.append(f"{name}: bind or unnormalized mount is forbidden")
        for port in service.get("ports", []):
            if not isinstance(port, dict):
                errors.append(f"{name}: use normalized Compose port objects")
                continue
            if port.get("host_ip") not in ("127.0.0.1", "::1"):
                errors.append(f"{name}: published port must bind to loopback")
            if str(port.get("target")) not in ("6080",):
                errors.append(f"{name}: only the viewer port may be published")
    health = browser.get("healthcheck", {})
    test = health.get("test", [])
    if health.get("disable") or not isinstance(test, list) or not test or test[0] == "NONE":
        errors.append("Browser requires an enabled healthcheck")
    return errors


def main():
    try:
        config = json.load(sys.stdin)
        errors = check(config)
    except (ValueError, TypeError, AttributeError) as exc:
        print(f"Invalid Compose JSON: {type(exc).__name__}", file=sys.stderr)
        return 1
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
