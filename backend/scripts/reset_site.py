"""Reset one marketplace in the Pricee Chrome: clear its cookies and site data, then reopen its login page.

    .venv/Scripts/python.exe scripts/reset_site.py shopee      (or lazada, taobao, aliexpress, tiktok)

Use it when a marketplace keeps asking for checks or its login looks stuck. Only that marketplace's data is
cleared; other logins in the Pricee Chrome (e.g. Taobao) stay. Stop the backend first so it doesn't send
requests meanwhile. Afterwards, sign in again by hand in the tab this opens, then start the backend.
"""

import asyncio
import os
import sys

from app.adapters.driver import async_playwright

SITES = {
    "shopee": (["shopee.com.my", "shopee.com", "shp.ee"], "https://shopee.com.my/buyer/login"),
    "lazada": (["lazada.com.my", "lazada.com"], "https://member.lazada.com.my/user/login"),
    "taobao": (["taobao.com", "tmall.com"], "https://login.taobao.com/"),
    "aliexpress": (["aliexpress.com", "aliexpress.us"], "https://login.aliexpress.com/"),
    "tiktok": (["tiktok.com", "tiktokshop.com"], "https://www.tiktok.com/login"),
}

# Run inside the marketplace's own page: browsers only let a site's own pages clear its storage reliably.
CLEAR_STORAGE = """async () => {
  const out = {local: localStorage.length, session: sessionStorage.length};
  localStorage.clear(); sessionStorage.clear();
  if (indexedDB.databases) {
    const dbs = await indexedDB.databases();
    out.indexeddb = dbs.length;
    await Promise.all(dbs.map(d => new Promise(r => {
      const q = indexedDB.deleteDatabase(d.name); q.onsuccess = q.onerror = q.onblocked = r; })));
  }
  if (window.caches) {
    const k = await caches.keys(); out.caches = k.length; await Promise.all(k.map(x => caches.delete(x)));
  }
  if (navigator.serviceWorker) {
    const regs = await navigator.serviceWorker.getRegistrations(); out.workers = regs.length;
    await Promise.all(regs.map(r => r.unregister()));
  }
  return out;
}"""


async def clear_cookies(context, domains: list[str]) -> None:
    for domain in domains:
        await context.clear_cookies(domain=domain)
        await context.clear_cookies(domain=f".{domain}")


async def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] not in SITES:
        print(f"usage: reset_site.py {{{'|'.join(SITES)}}}")
        return 2
    name = sys.argv[1]
    domains, login_url = SITES[name]
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(os.environ.get("PRICEE_BROWSER_CDP_URL", "http://127.0.0.1:9222"))
        context = browser.contexts[0]
        old_pages = list(context.pages)
        await clear_cookies(context, domains)

        page = await context.new_page()
        await page.goto(login_url, wait_until="domcontentloaded")
        print(f"{name}: site data cleared: {await page.evaluate(CLEAR_STORAGE)}")
        await clear_cookies(context, domains)  # the page set fresh ones while loading
        await page.goto(login_url, wait_until="domcontentloaded")

        closed = 0
        for old in old_pages:  # Pricee's leftover search and check tabs
            try:
                await old.close()
                closed += 1
            except Exception:
                pass
        await page.bring_to_front()
        print(f"closed {closed} old tabs; {login_url} is open - sign in there by hand")
        await browser.close()  # disconnects only; the Chrome window stays open
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
