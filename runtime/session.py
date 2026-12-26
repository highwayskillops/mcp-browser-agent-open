"""Supervise one graphical desktop or its authenticated noVNC gateway."""

import getpass
import http.client
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import time

AUTH = Path("/data/auth/viewer")
RFB = Path("/data/rfb/desktop.sock")
PROFILE = Path("/data/profile")
QUIET = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


def set_password(path):
    if sys.stdin.isatty():
        password = getpass.getpass("New viewer password: ")
        if password != getpass.getpass("Confirm password: "):
            raise ValueError("Passwords differ")
    else:
        password = sys.stdin.readline().removesuffix("\n")
    if not 20 <= len(password) <= 72 or not re.fullmatch(r"[!-~]+", password):
        raise ValueError("Use 20 to 72 printable ASCII characters without spaces")
    result = subprocess.run(
        ["htpasswd", "-niBC", "10", "viewer"], input=password + "\n",
        text=True, capture_output=True, check=True,
    )
    temporary = path.with_suffix(".new")
    temporary.write_text(result.stdout.strip() + "\n")
    if not valid_auth(temporary):
        raise RuntimeError("Invalid password hash format")
    temporary.replace(path)


def valid_auth(path):
    return path.is_file() and bool(re.fullmatch(
        rb"viewer:\$2[aby]\$10\$[./a-zA-Z0-9]{53}\n", path.read_bytes()
    ))


def display_ready():
    return subprocess.run(["xdpyinfo"], timeout=2, **QUIET).returncode == 0


def rfb_ready():
    deadline = time.monotonic() + 2

    def remaining():
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise TimeoutError
        return seconds

    def expect(expected):
        data = bytearray()
        while len(data) < len(expected):
            connection.settimeout(remaining())
            chunk = connection.recv(len(expected) - len(data))
            if not chunk:
                return False
            data.extend(chunk)
        return data == expected

    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(remaining())
            connection.connect(str(RFB))
            # Negotiate RFB 3.8 with the socket-only server under one deadline.
            version = b"RFB 003.008\n"
            if not expect(version):
                return False
            connection.settimeout(remaining())
            connection.sendall(version)
            if not expect(b"\x01\x01"):
                return False
            connection.settimeout(remaining())
            connection.sendall(b"\x01")
            return expect(bytes(4)) and time.monotonic() < deadline
    except OSError:
        return False


def check_browser():
    if not display_ready() or not rfb_ready():
        return False
    windows = subprocess.check_output(["xwininfo", "-root", "-tree"],
                                      timeout=2, stderr=subprocess.DEVNULL)
    return b'"chromium (/data/profile)" "Chromium"' in windows


def check_viewer():
    client = http.client.HTTPConnection("127.0.0.1", 6080, timeout=2)
    try:
        client.request("GET", "/vnc.html")
        response = client.getresponse()
        if response.status != 401 or not response.getheader("WWW-Authenticate"):
            return False
    finally:
        client.close()
    with socket.create_connection(("127.0.0.1", 6081), timeout=2):
        return valid_auth(AUTH) and rfb_ready()


def stop(children):
    # Keep the window manager and display alive while Chromium flushes its profile.
    for child in reversed(children):
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=30 if child.args[0] == "chromium" else 3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def supervise(mode):
    children = []
    stopping = False

    def request_stop(*_):
        nonlocal stopping
        stopping = True

    def start(*command):
        # Child diagnostics can include URLs, clipboard data or request headers.
        children.append(subprocess.Popen(command, stdin=subprocess.DEVNULL, **QUIET))

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    try:
        if mode == "browser":
            if not os.access(PROFILE, os.W_OK):
                raise RuntimeError("Profile is not writable")
            RFB.unlink(missing_ok=True)
            # Only the gateway and browser share the private RFB socket.
            start("Xtigervnc", ":1", "-geometry", "1440x900", "-depth", "24",
                  "-nolisten", "tcp", "-rfbport", "-1", "-rfbunixpath", str(RFB),
                  "-rfbunixmode", "0600", "-SecurityTypes", "None",
                  "-AcceptCutText=0", "-SendCutText=0")
            deadline = time.monotonic() + 15
            while not display_ready():
                if stopping:
                    return 0
                if children[0].poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Display failed to start")
                time.sleep(0.2)
            start("openbox", "--sm-disable")
            start("chromium", f"--user-data-dir={PROFILE}", "--no-first-run",
                  "--no-default-browser-check", "--start-maximized")
        elif mode == "viewer":
            if not valid_auth(AUTH):
                raise RuntimeError("Initialize the viewer password before startup")
            start("websockify", f"--unix-target={RFB}", "127.0.0.1:6081")
            start("nginx", "-c", "/opt/runtime/nginx.conf", "-e", "/dev/null")
        else:
            raise ValueError("Unknown service")
        while not stopping:
            for child in children:
                if child.poll() is not None:
                    raise RuntimeError(f"{child.args[0]} exited ({child.returncode})")
            time.sleep(0.25)
        return 0
    finally:
        stop(children)


def main(mode):
    os.umask(0o077)
    if mode == "password":
        set_password(AUTH)
        return 0
    if mode == "check-browser":
        return int(not check_browser())
    if mode == "check-viewer":
        return int(not check_viewer())
    return supervise(mode)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except (ValueError, RuntimeError) as error:
        sys.exit(str(error))
    except (OSError, subprocess.SubprocessError, http.client.HTTPException) as error:
        sys.exit(type(error).__name__)
