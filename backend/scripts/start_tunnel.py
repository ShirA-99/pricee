"""Expose the local backend through a free Cloudflare quick tunnel, for phones on any network.

    .venv/Scripts/python.exe scripts/start_tunnel.py

- downloads Cloudflare's official cloudflared once (into .data/bin, which git ignores);
- makes sure backend/.env has PRICEE_ACCESS_KEY (creates a random one the first time), because a
  tunnel address is public: without the key, anyone who learns it could use this backend;
- starts the tunnel to http://127.0.0.1:8000 and prints the https address and the key to enter in
  the app's Settings. The address changes every time the tunnel restarts; the key does not.

Restart the backend after the key is first created so it picks it up. Stop the tunnel with Ctrl+C.
"""

import re
import secrets
import subprocess
import sys
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
BIN = BACKEND / ".data" / "bin" / "cloudflared.exe"
ENV = BACKEND / ".env"
RELEASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
TARGET = "http://127.0.0.1:8000"


def ensure_cloudflared() -> Path:
    if not BIN.exists():
        BIN.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading cloudflared from {RELEASE} ...", flush=True)
        urllib.request.urlretrieve(RELEASE, BIN)
    return BIN


def ensure_access_key() -> tuple[str, bool]:
    text = ENV.read_text(encoding="utf-8") if ENV.exists() else ""
    found = re.search(r"^PRICEE_ACCESS_KEY=(\S+)", text, re.MULTILINE)
    if found:
        return found.group(1), False
    key = secrets.token_urlsafe(9)  # 12 characters, easy enough to type on a phone
    with ENV.open("a", encoding="utf-8") as env:
        env.write(("" if text.endswith("\n") or not text else "\n") + f"PRICEE_ACCESS_KEY={key}\n")
    return key, True


def main() -> None:
    exe = ensure_cloudflared()
    key, created = ensure_access_key()
    if created:
        print("Created PRICEE_ACCESS_KEY in backend/.env: restart the backend so it requires the key.", flush=True)
    process = subprocess.Popen([str(exe), "tunnel", "--no-autoupdate", "--url", TARGET],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    shown = False
    try:
        for line in process.stdout:  # cloudflared logs the address once it is ready
            match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
            if match and not shown:
                shown = True
                print("\n" + "=" * 64)
                print(f"  Server address: {match.group(0)}")
                print(f"  Access key:     {key}")
                print("  Enter both in the Pricee app: Settings > Pricee server.")
                print("=" * 64 + "\n", flush=True)
            elif re.search(r"\b(ERR|error)\b", line):
                print(line.rstrip(), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        process.terminate()
    sys.exit(process.wait())


if __name__ == "__main__":
    main()
