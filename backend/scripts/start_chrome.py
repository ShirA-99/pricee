"""Start a normal Google Chrome for Pricee, with no automation switches, so you can log in as usual.

Chrome opens Pricee's own profile (Chrome doesn't allow debugging your everyday profile) with a local
debugging port. Log in to your spare Shopee/Taobao accounts in it and leave the window open (minimise
it if you like); the backend attaches to it when PRICEE_BROWSER_CDP_URL is set:

    python scripts/start_chrome.py
    $env:PRICEE_BROWSER_CDP_URL="http://127.0.0.1:9222"; uvicorn app.main:app

The port only listens on this computer (127.0.0.1).
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from app.config import settings

START_PAGES = [
    "https://shopee.com.my/buyer/login",
    "https://login.taobao.com/",
    "https://www.tiktok.com/login",
]

CANDIDATES = [
    Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
]


def find_chrome() -> str:
    for path in CANDIDATES:
        if path.is_file():
            return str(path)
    found = shutil.which("chrome") or shutil.which("google-chrome")
    if not found:
        sys.exit("Google Chrome not found. Install it or add chrome.exe to PATH.")
    return found


def main() -> None:
    profile = settings.data_dir / "chrome-profile"
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        find_chrome(),
        f"--user-data-dir={profile.resolve()}",
        f"--remote-debugging-port={settings.chrome_debug_port}",
        "--remote-debugging-address=127.0.0.1",
        "--no-first-run",
        "--no-default-browser-check",
        # Pricee's tabs open in the background; don't let Chrome slow them down.
        "--disable-background-timer-throttling",
        "--disable-backgrounding-occluded-windows",
        "--disable-renderer-backgrounding",
        *START_PAGES,
    ]
    subprocess.Popen(args, close_fds=True, creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
    print(f"Chrome started with Pricee's profile ({profile.resolve()}).")
    print(f"Log in, keep the window open, then run the backend with "
          f"PRICEE_BROWSER_CDP_URL=http://127.0.0.1:{settings.chrome_debug_port}")


if __name__ == "__main__":
    main()
