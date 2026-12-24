"""Screenshots for the README (assets/screenshots/*.png), taken from a running `make up`.

Playwright is not a project dependency; it is pulled in only for this command
(`playwright install chromium` once, or point CHROME_PATH at any Chrome):

    uv run --no-project --with playwright python assets/src/screenshots.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

OUT = Path(__file__).resolve().parent.parent / "screenshots"
VIEWPORT = {"width": 1440, "height": 900}
PORTAL = "http://localhost:7007"

SHOTS = [
    # (file, url, text that shows the page is ready)
    ("catalogue", f"{PORTAL}/?filters%5Bkind%5D=component&filters%5Buser%5D=all", "All Components"),
    ("techdocs", f"{PORTAL}/docs/default/component/payments-api", "Runbook"),
    ("kubernetes", f"{PORTAL}/catalog/default/component/pricing-api/kubernetes", "pricing-api"),
    ("scaffolder", f"{PORTAL}/create/templates/default/python-service", "Create a new Python service"),
    ("argocd", "http://localhost:8080/applications", "wayfinder-root"),
    ("grafana", "http://localhost:3000/d/wayfinder-adoption?kiosk", "Catalogue coverage"),
    ("gitea", "http://gitea.127.0.0.1.nip.io:3001/payments/pricing-api/actions", "ci.yml"),
    # the merge request the test environment template opened, on its Files tab
    ("merge-request", "http://gitea.127.0.0.1.nip.io:3001/platform/gitops/pulls/1/files", "ttlMinutes"),
]


def guest_sign_in(page: Page) -> None:
    page.goto(PORTAL)
    page.get_by_role("button", name="Enter").click()
    page.get_by_text("All Components").first.wait_for(timeout=60_000)


def main(only: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        # Any Chrome works: CHROME_PATH=/path/to/chrome, else Playwright's own download.
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None)
        page = browser.new_page(viewport=VIEWPORT, color_scheme="light")
        guest_sign_in(page)
        for name, url, ready in SHOTS:
            if only and name not in only:
                continue
            page.goto(url)
            try:
                page.get_by_text(ready).first.wait_for(timeout=60_000)
            except Exception:
                page.screenshot(path=OUT / f"{name}.failed.png")
                raise
            page.wait_for_timeout(2500)  # let charts and lazy tables settle
            page.screenshot(path=OUT / f"{name}.png")
            print("wrote", OUT / f"{name}.png")
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:])
