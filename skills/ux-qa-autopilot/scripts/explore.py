#!/usr/bin/env python3
"""
explore.py - autonomous exploratory tester for web apps.

Crawls a running web app like a curious first-time user, at desktop and
mobile sizes, and records everything that looks broken or hard to use:

  * JavaScript errors, console errors, failed / 4xx / 5xx requests
  * broken links and images, slow pages
  * accessibility + usability heuristics (scripts/checks.js)
  * "dead clicks": buttons that do nothing when clicked
  * clicks that throw errors
  * forms that accept empty or invalid input without feedback
  * native alert() popups, horizontal scrolling on phones, and more

Outputs (in --out):
  findings.json   machine-readable results (feed to compare_runs.py)
  summary.md      human-readable digest grouped by severity
  shots/          full-page screenshots for every page x viewport, plus
                  "after" screenshots for failed interactions

Usage:
  python explore.py http://localhost:3000 --out qa-run-1
  python explore.py http://localhost:5173 --max-pages 30 --login login_flow.json

Needs: pip install playwright && playwright install chromium
(falls back to a system Chrome/Chromium if the Playwright browser is missing)
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from collections import deque
from urllib.parse import urljoin, urldefrag, urlparse

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
except ImportError:
    sys.exit("Playwright is not installed. Run: pip install playwright && playwright install chromium")

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS_JS = open(os.path.join(HERE, "checks.js"), encoding="utf-8").read()

VIEWPORTS = {
    "desktop": {"width": 1366, "height": 850},
    "mobile": {"width": 390, "height": 844},
}
DESTRUCTIVE = re.compile(
    r"\b(delete|remove|destroy|log ?out|sign ?out|unsubscribe|pay|purchase|buy now|place order|checkout|confirm order|deactivate|reset all|drop)\b",
    re.I,
)
SKIP_EXT = re.compile(r"\.(pdf|zip|png|jpe?g|gif|svg|webp|mp4|mp3|docx?|xlsx?|csv)$", re.I)
SEV_ORDER = {"critical": 0, "major": 1, "minor": 2, "trivial": 3}


def launch_browser(p, headed=False):
    try:
        return p.chromium.launch(headless=not headed)
    except Exception as first:
        for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
            path = shutil.which(name)
            if path:
                return p.chromium.launch(headless=not headed, executable_path=path)
        raise SystemExit(f"Could not start a browser ({first}). Run: playwright install chromium")


def norm(url):
    url, _ = urldefrag(url)
    return url.rstrip("/") or url


def key_for(f):
    raw = f"{f['rule']}|{urlparse(f.get('url', '')).path}|{f.get('viewport', '')}|{f.get('selector') or f.get('message', '')[:60]}"
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


class Recorder:
    """Collects console/page/network problems for one page load or interaction."""

    def __init__(self, page, base_origin):
        self.events = []
        self.base_origin = base_origin
        page.on("console", self._console)
        page.on("pageerror", lambda e: self.events.append(("js-error", "critical", f"Uncaught JS error: {e}")))
        page.on("requestfailed", self._reqfail)
        page.on("response", self._response)
        page.on("dialog", self._dialog)

    def _console(self, msg):
        if msg.type == "error":
            text = msg.text
            if "Failed to load resource" in text:
                return  # reported more precisely by the network handlers
            self.events.append(("console-error", "major", f"Console error: {text[:300]}"))

    def _reqfail(self, req):
        failure = req.failure or ""
        if "ERR_ABORTED" in str(failure):
            return
        self.events.append(("request-failed", "major", f"Request failed ({failure}): {req.method} {req.url[:200]}"))

    def _response(self, resp):
        if resp.status >= 400:
            same = urlparse(resp.url).netloc == urlparse(self.base_origin).netloc
            sev = "major" if (resp.status >= 500 or same) else "minor"
            kind = "server-error" if resp.status >= 500 else "http-error"
            self.events.append((kind, sev, f"HTTP {resp.status} for {resp.request.method} {resp.url[:200]}"))

    def _dialog(self, dialog):
        self.events.append(("native-dialog", "minor",
                            f"Native {dialog.type}() popup shown: \"{dialog.message[:120]}\" — blocks the page and can't be styled; prefer an inline message or modal."))
        try:
            dialog.dismiss()
        except Exception:
            pass

    def take(self):
        ev, self.events = self.events, []
        return ev


def dom_signature(page):
    try:
        return page.evaluate(
            """() => {
              const b = document.body; if (!b) return '';
              const vis = [...b.querySelectorAll('*')].filter(e => {
                const s = getComputedStyle(e); return s.display !== 'none' && s.visibility !== 'hidden';
              }).length;
              return b.innerText.length + ':' + vis + ':' + b.innerHTML.length + ':' + location.href;
            }"""
        )
    except Exception:
        return ""


def goto(page, url, timeout):
    t0 = time.time()
    resp = None
    try:
        resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout)
        try:
            page.wait_for_load_state("networkidle", timeout=min(timeout, 8000))
        except PWTimeout:
            pass
    except Exception as e:
        return None, (time.time() - t0) * 1000, str(e)
    return resp, (time.time() - t0) * 1000, None


def run_flow_steps(page, steps, timeout):
    """Minimal step runner used for --login (same format as run_flow.py)."""
    for s in steps:
        a = s["action"]
        if a == "goto":
            page.goto(s["url"], timeout=timeout)
        elif a == "fill":
            page.fill(s["selector"], s["value"], timeout=timeout)
        elif a == "click":
            page.click(s["selector"], timeout=timeout)
        elif a == "press":
            page.press(s.get("selector", "body"), s["key"], timeout=timeout)
        elif a == "wait":
            page.wait_for_timeout(int(s.get("ms", 1000)))
        elif a == "wait_for":
            page.wait_for_selector(s["selector"], timeout=timeout)
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except PWTimeout:
        pass


def probe_clicks(ctx, url, rec_factory, args, shots, slug):
    """Click every visible button-like control on a fresh copy of the page."""
    out = []
    page = ctx.new_page()
    rec = rec_factory(page)
    goto(page, url, args.timeout)
    rec.take()
    targets = page.evaluate(
        """() => {
          const els = [...document.querySelectorAll('button, [role="button"], a[href="#"], a[href^="javascript:"], [onclick], input[type="button"], input[type="submit"], summary')];
          const out = [];
          els.forEach((el, i) => {
            const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
            if (r.width === 0 || r.height === 0 || s.visibility === 'hidden' || s.display === 'none') return;
            if (el.disabled) return;
            el.setAttribute('data-qa-probe', String(i));
            out.push({i, html: el.outerHTML.slice(0, 140), text: (el.innerText || el.value || el.getAttribute('aria-label') || el.title || '').trim().slice(0, 60),
                      inForm: !!el.closest('form'), type: el.type || ''});
          });
          return out;
        }"""
    )
    page.close()
    for t in targets[: args.max_clicks]:
        if t["inForm"] and t["type"] in ("submit", ""):
            continue  # forms are handled by probe_forms
        if DESTRUCTIVE.search(t["text"]) and not args.allow_destructive:
            continue
        page = ctx.new_page()
        rec = rec_factory(page)
        goto(page, url, args.timeout)
        page.evaluate(
            """() => {
              const els = [...document.querySelectorAll('button, [role="button"], a[href="#"], a[href^="javascript:"], [onclick], input[type="button"], input[type="submit"], summary')];
              els.forEach((el, i) => el.setAttribute('data-qa-probe', String(i)));
            }"""
        )
        rec.take()
        sel = f'[data-qa-probe="{t["i"]}"]'
        before = dom_signature(page)
        req_count = {"n": 0}
        page.on("request", lambda r: req_count.__setitem__("n", req_count["n"] + 1))
        label = t["text"] or "unlabelled control (icon-only?)"
        try:
            page.click(sel, timeout=3000)
            page.wait_for_timeout(900)
        except Exception as e:
            msg = str(e).split("\n")[0]
            if "intercepts pointer events" in str(e):
                out.append(dict(rule="click-blocked", severity="major",
                                message=f'Clicking "{label}" fails: another element sits on top of it.', selector=sel, url=url))
            else:
                out.append(dict(rule="click-failed", severity="minor",
                                message=f'Could not click "{label}": {msg[:150]}', selector=sel, url=url))
            page.close()
            continue
        after = dom_signature(page)
        evs = rec.take()
        if evs:
            shot = os.path.join(shots, f"{slug}__click{t['i']}.png")
            try:
                page.screenshot(path=shot, full_page=True)
            except Exception:
                shot = None
            for kind, sev, msg in evs:
                out.append(dict(rule=f"on-click-{kind}", severity=sev,
                                message=f'After clicking "{label}": {msg}', selector=sel, url=url,
                                screenshot=os.path.relpath(shot, args.out) if shot else None))
        elif before == after and req_count["n"] == 0 and len(ctx.pages) <= 1:
            out.append(dict(rule="dead-click", severity="major",
                            message=f'Clicking "{label}" does nothing visible (no navigation, no DOM change, no request). Users will think it is broken.',
                            selector=sel, url=url))
        for extra in ctx.pages[1:]:
            if extra is not page:
                try:
                    extra.close()
                except Exception:
                    pass
        page.close()
    html_by_sel = {f'[data-qa-probe="{t["i"]}"]': t["html"] for t in targets}
    for f in out:
        f.setdefault("snippet", html_by_sel.get(f.get("selector")))
    return out


def probe_forms(ctx, url, rec_factory, args, shots, slug):
    """Submit each form empty, then with obviously invalid data, and see if the user gets feedback."""
    out = []
    page = ctx.new_page()
    goto(page, url, args.timeout)
    n_forms = page.evaluate("() => [...document.querySelectorAll('form')].filter(f => f.getBoundingClientRect().height > 0).length")
    page.close()
    for fi in range(min(n_forms, 5)):
        for mode in ("empty", "invalid"):
            page = ctx.new_page()
            rec = rec_factory(page)
            goto(page, url, args.timeout)
            rec.take()
            posted = {"n": 0}
            page.on("request", lambda r: posted.__setitem__("n", posted["n"] + (1 if r.method in ("POST", "PUT", "PATCH") else 0)))
            info = page.evaluate(
                """([fi, mode]) => {
                  const forms = [...document.querySelectorAll('form')].filter(f => f.getBoundingClientRect().height > 0);
                  const f = forms[fi]; if (!f) return null;
                  f.setAttribute('data-qa-form', fi);
                  const fields = [...f.querySelectorAll('input, textarea, select')].filter(i => !['hidden','submit','button','checkbox','radio'].includes(i.type));
                  if (mode === 'invalid') {
                    for (const i of fields) {
                      const hint = (i.type + ' ' + i.name + ' ' + i.id + ' ' + (i.placeholder||'')).toLowerCase();
                      let v = 'x';
                      if (/mail/.test(hint)) v = 'not-an-email';
                      else if (/phone|tel|mobile/.test(hint)) v = 'abc';
                      else if (/age|qty|quantity|amount|number|price/.test(hint) || i.type === 'number') v = '-5';
                      else if (/date/.test(hint)) v = '99/99/9999';
                      if (i.tagName === 'SELECT') continue;
                      try { i.value = v; i.dispatchEvent(new Event('input', {bubbles: true})); i.dispatchEvent(new Event('change', {bubbles: true})); } catch (e) {}
                    }
                  }
                  return {fields: fields.length, text: f.innerText.length, html: f.innerHTML.length, action: f.getAttribute('action') || ''};
                }""",
                [fi, mode],
            )
            if not info or info["fields"] == 0:
                page.close()
                continue
            before_url = page.url
            before_text = page.evaluate("() => document.body.innerText")
            submit = f'[data-qa-form="{fi}"] button:not([type="button"]), [data-qa-form="{fi}"] input[type="submit"]'
            try:
                if page.locator(submit).count():
                    page.locator(submit).first.click(timeout=3000)
                else:
                    page.locator(f'[data-qa-form="{fi}"] input').first.press("Enter")
                page.wait_for_timeout(1200)
            except Exception:
                page.close()
                continue
            native_blocked = page.evaluate(
                f"""() => {{ const f = document.querySelector('[data-qa-form="{fi}"]'); return f ? !f.checkValidity() : false; }}"""
            )
            after_text = page.evaluate("() => document.body ? document.body.innerText : ''")
            aria_invalid = page.evaluate("() => document.querySelectorAll('[aria-invalid=\"true\"], .error, .invalid, .is-invalid, [role=\"alert\"]').length")
            feedback = native_blocked or aria_invalid > 0 or after_text != before_text or page.url != before_url
            evs = rec.take()
            for kind, sev, msg in evs:
                out.append(dict(rule=f"on-submit-{kind}", severity=sev,
                                message=f"Submitting form #{fi + 1} with {mode} data: {msg}", url=url, selector=f'[data-qa-form="{fi}"]'))
            if mode == "empty" and not native_blocked and posted["n"] > 0 and aria_invalid == 0:
                out.append(dict(rule="form-accepts-empty", severity="major",
                                message=f"Form #{fi + 1} sends an empty submission to the server with no client-side check.",
                                url=url, selector=f'[data-qa-form="{fi}"]'))
            if not feedback:
                shot = os.path.join(shots, f"{slug}__form{fi}_{mode}.png")
                page.screenshot(path=shot, full_page=True)
                out.append(dict(rule="form-no-feedback", severity="major",
                                message=f"Submitting form #{fi + 1} with {mode} data gives the user no visible feedback (no error, no success, no change).",
                                url=url, selector=f'[data-qa-form="{fi}"]', screenshot=os.path.relpath(shot, args.out)))
            elif mode == "invalid" and not native_blocked and aria_invalid == 0 and page.url != before_url:
                out.append(dict(rule="form-accepts-invalid", severity="major",
                                message=f"Form #{fi + 1} accepted obviously invalid values (e.g. 'not-an-email', '-5') and moved on.",
                                url=url, selector=f'[data-qa-form="{fi}"]'))
            page.close()
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--out", default="qa-run")
    ap.add_argument("--max-pages", type=int, default=15)
    ap.add_argument("--max-clicks", type=int, default=25, help="max controls to click per page")
    ap.add_argument("--viewports", default="desktop,mobile")
    ap.add_argument("--no-clicks", action="store_true", help="skip click probing")
    ap.add_argument("--no-forms", action="store_true", help="skip form probing")
    ap.add_argument("--allow-destructive", action="store_true", help="also click delete/logout/pay buttons (only on test data!)")
    ap.add_argument("--login", help="JSON file with steps to log in before crawling (see run_flow.py)")
    ap.add_argument("--include", help="regex; only crawl URLs matching it")
    ap.add_argument("--exclude", help="regex; never crawl URLs matching it")
    ap.add_argument("--slow-ms", type=int, default=3000, help="flag pages slower than this")
    ap.add_argument("--timeout", type=int, default=20000)
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    shots = os.path.join(args.out, "shots")
    os.makedirs(shots, exist_ok=True)
    start = norm(args.url)
    origin = f"{urlparse(start).scheme}://{urlparse(start).netloc}"
    inc = re.compile(args.include) if args.include else None
    exc = re.compile(args.exclude) if args.exclude else None
    viewports = [v.strip() for v in args.viewports.split(",") if v.strip() in VIEWPORTS]

    pages_out, all_findings, link_status = [], [], {}
    t_start = time.time()
    with sync_playwright() as p:
        browser = launch_browser(p, args.headed)
        storage = None
        if args.login:
            ctx = browser.new_context(viewport=VIEWPORTS["desktop"])
            page = ctx.new_page()
            steps = json.load(open(args.login))
            steps = steps.get("steps", steps) if isinstance(steps, dict) else steps
            run_flow_steps(page, steps, args.timeout)
            storage = ctx.storage_state()
            ctx.close()

        queue, seen, order = deque([start]), {start}, []
        referrer = {start: None}
        # discovery pass on desktop
        dctx = browser.new_context(viewport=VIEWPORTS["desktop"], storage_state=storage)
        while queue and len(order) < args.max_pages:
            url = queue.popleft()
            page = dctx.new_page()
            resp, _, err = goto(page, url, args.timeout)
            if err or (resp and resp.status >= 400):
                link_status[url] = resp.status if resp else err
            order.append(url)
            try:
                hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
            except Exception:
                hrefs = []
            page.close()
            for h in hrefs:
                h = norm(urljoin(url, h))
                if not h.startswith(origin) or h in seen or SKIP_EXT.search(h):
                    continue
                if DESTRUCTIVE.search(urlparse(h).path) and not args.allow_destructive:
                    continue
                if (inc and not inc.search(h)) or (exc and exc.search(h)):
                    continue
                seen.add(h)
                referrer[h] = url
                queue.append(h)
        dctx.close()

        for vp in viewports:
            ctx = browser.new_context(viewport=VIEWPORTS[vp], storage_state=storage,
                                      is_mobile=(vp == "mobile"), has_touch=(vp == "mobile"))
            rec_factory = lambda pg: Recorder(pg, origin)
            for url in order:
                page = ctx.new_page()
                rec = rec_factory(page)
                resp, ms, err = goto(page, url, args.timeout)
                slug = re.sub(r"[^a-zA-Z0-9]+", "_", urlparse(url).path.strip("/") or "home")[:60] + f"__{vp}"
                f_here = []
                if err:
                    f_here.append(dict(rule="page-load-failed", severity="critical", message=f"Page failed to load: {err[:200]}"))
                elif resp and resp.status >= 400:
                    src = referrer.get(url)
                    f_here.append(dict(rule="broken-page", severity="critical",
                                       message=f"Page returns HTTP {resp.status}" + (f" — linked from {src}" if src else "") + "."))
                if ms > args.slow_ms:
                    f_here.append(dict(rule="slow-page", severity="minor", message=f"Page took {ms:.0f} ms to settle (target < {args.slow_ms})."))
                broken = bool(err or (resp and resp.status >= 400))
                try:
                    if not broken:
                        page.evaluate(f"window.__QA_VW = {VIEWPORTS[vp]['width']}")
                        f_here += page.evaluate(CHECKS_JS)
                except Exception as e:
                    f_here.append(dict(rule="checks-error", severity="trivial", message=f"Heuristic checks could not run: {e}"))
                for kind, sev, msg in rec.take():
                    f_here.append(dict(rule=kind, severity=sev, message=msg))
                shot = os.path.join(shots, f"{slug}.png")
                try:
                    page.screenshot(path=shot, full_page=True)
                except Exception:
                    shot = None
                title = ""
                try:
                    title = page.title()
                except Exception:
                    pass
                page.close()

                if vp == "desktop" and not broken:
                    if not args.no_clicks:
                        f_here += probe_clicks(ctx, url, rec_factory, args, shots, slug)
                    if not args.no_forms:
                        f_here += probe_forms(ctx, url, rec_factory, args, shots, slug)

                for f in f_here:
                    f.setdefault("url", url)
                    f["viewport"] = vp
                    f["id"] = key_for(f)
                # de-duplicate identical messages on one page
                uniq = {}
                for f in f_here:
                    uniq.setdefault(f["id"], f)
                f_here = sorted(uniq.values(), key=lambda f: SEV_ORDER.get(f["severity"], 9))
                pages_out.append(dict(url=url, viewport=vp, title=title, load_ms=round(ms),
                                      screenshot=os.path.relpath(shot, args.out) if shot else None, findings=f_here))
                all_findings += f_here
            ctx.close()
        browser.close()

    # same issue on desktop and mobile with the same selector -> keep both, but summary counts unique
    by_sev, uniq_keys = {}, set()
    for f in all_findings:
        k = (f["rule"], urlparse(f["url"]).path, f.get("selector"), f["message"])
        if k in uniq_keys:
            continue
        uniq_keys.add(k)
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
    result = dict(target=args.url, pages_crawled=len(order), viewports=viewports,
                  duration_s=round(time.time() - t_start, 1), counts=by_sev, pages=pages_out)
    with open(os.path.join(args.out, "findings.json"), "w") as fh:
        json.dump(result, fh, indent=2)

    lines = [f"# Exploratory test: {args.url}", "",
             f"Pages: {len(order)} · Viewports: {', '.join(viewports)} · Time: {result['duration_s']}s", "",
             "| Severity | Unique issues |", "|---|---|"]
    for s in SEV_ORDER:
        lines.append(f"| {s} | {by_sev.get(s, 0)} |")
    lines.append("")
    for s in SEV_ORDER:
        grouped = {}
        for f in all_findings:
            if f["severity"] != s:
                continue
            k = (f["rule"], urlparse(f["url"]).path or "/", f.get("selector"), f["message"])
            grouped.setdefault(k, []).append(f["viewport"])
        if not grouped:
            continue
        lines.append(f"## {s.title()} ({len(grouped)})")
        for (rule, loc, sel, msg), vps in grouped.items():
            sel_s = f" `{sel}`" if sel else ""
            lines.append(f"- **{rule}** [{loc} · {'+'.join(vps)}]{sel_s} — {msg}")
            snip = next((f.get("snippet") for f in all_findings if f["rule"] == rule and f.get("selector") == sel and f.get("snippet")), None)
            if snip and "data-qa" in (sel or ""):
                lines.append(f"  - element: `{snip}`")
        lines.append("")
    lines.append("## Screenshots")
    for pg in pages_out:
        if pg["screenshot"]:
            lines.append(f"- {pg['url']} ({pg['viewport']}): `{pg['screenshot']}`")
    with open(os.path.join(args.out, "summary.md"), "w") as fh:
        fh.write("\n".join(lines) + "\n")

    print(f"Crawled {len(order)} page(s) x {len(viewports)} viewport(s) in {result['duration_s']}s")
    print("Findings: " + ", ".join(f"{s}={by_sev.get(s, 0)}" for s in SEV_ORDER))
    print(f"Wrote {os.path.join(args.out, 'findings.json')} and summary.md; screenshots in {shots}/")


if __name__ == "__main__":
    main()
