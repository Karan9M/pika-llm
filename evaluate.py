"""Pika-01 V0: deterministic UI checks, not a learned aesthetic evaluator."""

import argparse
import json
import pathlib
from playwright.sync_api import sync_playwright
from slop import detect_copywriting

CHECKS = """() => {
 const visible = e => !!(e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
 const nodes = [...document.querySelectorAll('html, body, body *')].filter(visible);
 const images = [...document.images].filter(visible);
 const controls = [...document.querySelectorAll('button, input:not([type=hidden]), select, textarea, a[href]')].filter(visible);
 const label = e => e.getAttribute('aria-label') || e.getAttribute('aria-labelledby') || (e.labels && [...e.labels].map(l=>l.textContent).join(' ')) || (e.matches('button,a') && e.textContent.trim()) || (e.matches('a,button') && e.querySelector('img[alt]')?.alt);
 const textNodes = nodes.filter(e=>[...e.childNodes].some(n=>n.nodeType===3 && n.textContent.trim()));
 return {horizontal_overflow: document.documentElement.scrollWidth > innerWidth+2, missing_title: !document.title.trim(), missing_main: !document.querySelector('main'), missing_h1: !document.querySelector('h1'), missing_alt: images.filter(e=>!e.hasAttribute('alt')).length, unnamed_controls: controls.filter(e=>!label(e)).length, tiny_text: textNodes.filter(e=>parseFloat(getComputedStyle(e).fontSize)<12).length, tiny_targets: controls.filter(e=>{const r=e.getBoundingClientRect();return r.width<24||r.height<24}).length, gradient_elements: nodes.filter(e=>getComputedStyle(e).backgroundImage.includes('gradient(')).length, broken_images: images.filter(e=>!e.complete||!e.naturalWidth).length};
}"""


SLOP_PHRASES = [
    "revolutionize your workflow",
    "unlock seamless",
    "empower your business",
    "elevate your experience",
    "game-changing",
    "cutting-edge solutions",
    "seamlessly integrate",
    "unleash your potential",
    "transform your business",
    "next-generation solutions",
    "reimagine the future",
    "supercharge your productivity",
    "all-in-one solution",
    "effortlessly manage",
    "the future is here",
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("html", type=pathlib.Path)
    p.add_argument("--out", type=pathlib.Path, default=pathlib.Path("results"))
    p.add_argument("--axe", type=pathlib.Path, help="Optional local axe.min.js file")
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    results = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, w, h in [("desktop", 1440, 900), ("mobile", 390, 844)]:
            # Treat model output as untrusted: no page scripts or network access.
            context = browser.new_context(
                viewport={"width": w, "height": h},
                java_script_enabled=True,
                service_workers="block",
                accept_downloads=False,
            )
            context.route("**/*", lambda route: route.abort())
            page = context.new_page()
            html = a.html.read_text(encoding="utf-8")
            # CSP prevents candidate JS execution; Playwright evaluation still works.
            page.set_content(
                "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; script-src 'none'; base-uri 'none'; form-action 'none'\">"
                + html,
                wait_until="load",
            )
            r = page.evaluate(CHECKS)
            page_text = page.locator("body").inner_text()
            r.update(detect_copywriting(page_text))

            penalties = {
                "horizontal_overflow": 20,
                "missing_title": 3,
                "missing_main": 5,
                "missing_h1": 5,
                "missing_alt": 4,
                "unnamed_controls": 6,
                "tiny_text": 1,
                "tiny_targets": 2,
                "broken_images": 5,
            }
            r["heuristic_score"] = max(
                0, 100 - sum(min(20, int(r[k]) * v) for k, v in penalties.items())
            )
            # Gradients and generic copy are signals for review, not automatic penalties.
            if a.axe:
                page.evaluate(a.axe.read_text(encoding="utf-8") + "\n;void 0;")
                r["axe_violations"] = page.evaluate(
                    "async () => (await axe.run()).violations.map(v=>({id:v.id,impact:v.impact,count:v.nodes.length}))"
                )
            page.screenshot(
                path=str(a.out / f"{name}.png"), full_page=True, timeout=15000
            )
            results[name] = r
            context.close()
        browser.close()
    (a.out / "report.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
