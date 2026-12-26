"""Check selected runtime invariants in normalized Compose JSON.

Diagnostics use fixed labels and never include supplied configuration values.
"""
import json
from pathlib import Path
import re
import sys


POLICY = "runtime/chromium-seccomp.json"
ROOT = Path(__file__).resolve().parents[1]
MOUNTS = {
    "browser": {"/data/profile": ("personal", False), "/data/rfb": ("rfb", False)},
    "viewer": {"/data/auth": ("viewer_auth", False), "/data/rfb": ("rfb", True)},
}


def check_service(name, service):
    if not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", str(service.get("user", ""))):
        yield f"{name}: non-root numeric UID:GID required"
    if service.get("privileged"):
        yield f"{name}: privileged mode forbidden"
    if service.get("network_mode"):
        yield f"{name}: network_mode forbidden"
    for key in ("pid", "ipc"):
        if service.get(key) == "host":
            yield f"{name}: host {key.upper()} forbidden"
    if service.get("cap_add"):
        yield f"{name}: cap_add forbidden"
    drops = service.get("cap_drop")
    if not isinstance(drops, list) or "ALL" not in drops:
        yield f"{name}: cap_drop ALL required"

    options = service.get("security_opt", [])
    privileges = [opt for opt in options if opt.startswith("no-new-privileges")]
    if not privileges or any(opt not in ("no-new-privileges", "no-new-privileges:true",
                                         "no-new-privileges=true") for opt in privileges):
        yield f"{name}: no-new-privileges required"
    if name == "browser":
        policies = [opt for opt in options if opt.startswith("seccomp")]
        if len(policies) != 1 or policies[0] not in (
            f"seccomp=./{POLICY}", f"seccomp={POLICY}", f"seccomp={ROOT / POLICY}"
        ):
            yield "browser: project seccomp profile required"

    health = service.get("healthcheck") or {}
    test = health.get("test")
    if (health.get("disable") or not isinstance(test, list) or len(test) < 2
            or test[0] not in ("CMD", "CMD-SHELL") or not str(test[1] or "").strip()):
        yield f"{name}: enabled healthcheck required"


def resource_name(declarations, key):
    # Compose keys may be aliases of the same Docker volume or network.
    return (declarations.get(key) or {}).get("name") or key


def check_mounts(services, volumes):
    for volume in volumes.values():
        options = (volume or {}).get("driver_opts") or {}
        if {"bind", "rbind"}.intersection(options.get("o", "").split(",")):
            yield "Bind or unnormalized mount forbidden"
    reserved = set(MOUNTS["browser"]) | set(MOUNTS["viewer"])
    protected = {resource_name(volumes, key): key
                 for key in ("personal", "viewer_auth", "rfb")}
    if len(protected) != 3:
        yield "Protected volumes must be distinct"

    for name, service in services.items():
        expected = MOUNTS.get(name, {})
        mounts = service.get("volumes", [])
        if service.get("volumes_from"):
            yield "Inherited mounts forbidden"
        for mount in mounts:
            if not isinstance(mount, dict) or mount.get("type") == "bind":
                yield "Bind or unnormalized mount forbidden"
                continue
            source = resource_name(volumes, mount.get("source"))
            role = protected.get(source)
            target = mount.get("target")
            if target in reserved and target not in expected:
                yield "Reserved volume path on wrong service"
            if role and (target not in expected or expected[target][0] != role):
                yield f"Unauthorized use of {role} volume"

        for target, (source, read_only) in expected.items():
            matches = [m for m in mounts if isinstance(m, dict) and m.get("target") == target]
            if (len(matches) != 1 or matches[0].get("type") != "volume"
                    or source not in volumes or matches[0].get("source") != source
                    or matches[0].get("read_only", False) is not read_only):
                yield f"{name}: invalid mount at {target}"


def check_networks(services, networks):
    def attached(service):
        keys = service.get("networks") or ["default"]
        return {resource_name(networks, key) for key in keys}

    if attached(services["browser"]) & attached(services["viewer"]):
        yield "Browser and viewer networks must be separate"
    if any(s.get("ports") for name, s in services.items() if name != "viewer"):
        yield "Only viewer may publish ports"
    ports = services["viewer"].get("ports")
    if not isinstance(ports, list) or len(ports) != 1:
        yield "viewer: exactly one published port required"
        return
    port = ports[0]
    if (not isinstance(port, dict) or port.get("host_ip") != "127.0.0.1"
            or port.get("protocol") != "tcp" or str(port.get("target")) != "6080"
            or not re.fullmatch(r"[1-9][0-9]{0,4}", str(port.get("published")))
            or int(port["published"]) > 65535):
        yield "viewer: expected TCP 127.0.0.1:<port> to 6080"


def check(config):
    services = config.get("services", {})
    errors = [f"Missing {name} service" for name in MOUNTS
              if not isinstance(services.get(name), dict)]
    if errors:
        return errors
    for name in MOUNTS:
        errors.extend(check_service(name, services[name]))
    errors.extend(check_mounts(services, config.get("volumes", {})))
    errors.extend(check_networks(services, config.get("networks", {})))
    return errors


def main():
    try:
        errors = check(json.load(sys.stdin))
    except (ValueError, TypeError, AttributeError):
        print("Invalid Compose JSON", file=sys.stderr)
        return 1
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
