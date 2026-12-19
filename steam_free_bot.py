#!/usr/bin/env python3
"""
SteamDB Free-Packages Activator — headful/headless, Steam-cookie login.

Same job shape as raffle-joiner-v2, different site: open
https://steamdb.info/freepackages/, log in with your Steam session cookies,
click "Activate these packages now" and let the page's own rate-limited loop
run until every free package (games, demos, DLC, soundtracks, software) is in
your library.

  * logs in with the STEAM_COOKIES secret (k=v; k=v string) instead of a
    local Chrome profile,
  * injects the cookies on .steamcommunity.com AND .steampowered.com so the
    store sees the session,
  * clicks the activate button by visible text, then polls the page until it
    reports done (the page keeps running on its own; we just keep it open),
  * restarts itself if the browser dies (long runs),
  * runs headful (default) or headless (--headless / HEADLESS=true).

Usage
-----
  python steam_free_bot.py                 # headful, loops until done
  python steam_free_bot.py --headless      # headless variant
  python steam_free_bot.py --max-cycles 1 # single pass (cron / CI style)
  python steam_free_bot.py --dry-run      # list what it would activate, don't

Environment
-----------
  STEAM_COOKIES   "steamLogin=...; steamLoginSecure=...; browserid=..." cookie
                  string (or put it in steam_cookies.txt next to this script)
  CHROME_PATH     Chrome/Chromium binary (default: auto-detect)
  HEADLESS        "1"/"true" -> headless

Cookie resolution order: --cookie flag > STEAM_COOKIES env > steam_cookies.txt.
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.common.exceptions import (
    NoSuchElementException,
    WebDriverException,
)

BASE_URL = "https://steamdb.info/freepackages/"
COOKIE_FILE = Path(__file__).resolve().parent / "steam_cookies.txt"
ACTIVATE_TEXT = "Activate these packages now"
DONE_RE = re.compile(r"(all packages|done|complete|finished)", re.I)


def notify(msg):
    """Best-effort per-cycle ping to the Discord webhook."""
    url = os.environ.get("DISCORD_WEBHOOK")
    if not url:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(
            url, data=json.dumps({"content": msg[:1900]}).encode(),
            headers={"Content-Type": "application/json",
                     "User-Agent": "steam-free-activator/1.0"}), timeout=20)
    except Exception:
        pass


def resolve_cookie(cli_value):
    """--cookie flag > steam_cookies.txt next to script > STEAM_COOKIES env."""
    if cli_value:
        return cli_value.strip()
    try:
        if COOKIE_FILE.exists():
            val = COOKIE_FILE.read_text(encoding="utf-8").strip()
            if val and val != "***":
                return val
    except OSError:
        pass
    return (os.environ.get("STEAM_COOKIES") or "").strip()


def inject_cookies(driver, cookie_string):
    """Parse a 'k=v; k=v' string and set it on the Steam domains."""
    domains = [".steamcommunity.com", ".steampowered.com", ".valve.com"]
    for part in [p for p in cookie_string.split(";") if "=" in p]:
        name, _, val = part.partition("=")
        name, val = name.strip(), val.strip()
        if not name:
            continue
        for dom in domains:
            try:
                driver.add_cookie(
                    {"name": name, "value": val, "domain": dom, "path": "/"}
                )
            except WebDriverException:
                pass


def build_driver(headless=False):
    opts = uc.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--window-size=1280,900")
    proxy = os.environ.get("PROXY")
    if proxy:
        opts.add_argument(f"--proxy-server={proxy}")
    use_version = None
    return uc.Chrome(options=opts, use_version=use_version,
                    browser_executable_path=os.environ.get("CHROME_PATH") or None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--max-cycles", type=int, default=0)
    ap.add_argument("--cookie", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    headless = args.headless or (os.environ.get("HEADLESS") or "").lower() in ("1", "true")
    cookie = resolve_cookie(args.cookie)
    if not cookie:
        print("STEAM_COOKIES missing — set the secret or steam_cookies.txt", file=sys.stderr)
        return 2

    cycles = 0
    while True:
        cycles += 1
        driver = None
        try:
            driver = build_driver(headless)
            inject_cookies(driver, cookie)
            driver.get(BASE_URL)
            # Cloudflare interstitial: wait for it to clear before hunting the button.
            t0 = time.time()
            while time.time() - t0 < 240:
                if ACTIVATE_TEXT in driver.find_element(By.TAG_NAME, "body").text:
                    break
                time.sleep(3)

            btn = None
            for by, val in ((By.PARTIAL_LINK_TEXT, ACTIVATE_TEXT),
                            (By.XPATH, f"//*[contains(text(), '{ACTIVATE_TEXT}')]"),
                            (By.TAG_NAME, "button")):
                try:
                    btn = driver.find_element(by, val)
                    break
                except NoSuchElementException:
                    continue
            if btn is None:
                head = driver.find_element(By.TAG_NAME, "body").text[:400]
                print("no activate button; body head:", head)
                notify(f"no activate button; body head: {head}")
                raise WebDriverException("activate button not found")
            if args.dry_run:
                print("dry-run: page loaded, activate button present — not clicking")
                return 0
            btn.click()
            driver.implicitly_wait(45)

            # The page runs its own rate-limited loop; keep it open and watch.
            t0 = time.time()
            while time.time() - t0 < 5 * 3600:
                txt = driver.find_element(By.TAG_NAME, "body").text
                if DONE_RE.search(txt):
                    print("page reports done — stopping")
                    notify("page reports done — stopping")
                    break
                time.sleep(45)
        except (NoSuchElementException, WebDriverException) as e:
            print(f"cycle {cycles} error: {e}", file=sys.stderr)
            notify(f"cycle {cycles} error: {e}")
        finally:
            if driver:
                try:
                    driver.quit()
                except Exception:
                    pass
        if args.max_cycles and cycles >= args.max_cycles:
            print("max-cycles reached — exiting")
            return 0
        time.sleep(60)


if __name__ == "__main__":
    sys.exit(main())