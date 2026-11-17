#!/usr/bin/env python3
"""
run_flow.py - replay a user journey (sign up, search, checkout...) step by step
and record where a real user would get stuck.

Flow file (JSON):
{
  "name": "New user signs up",
  "persona": "First-time visitor on a phone",
  "base_url": "http://localhost:3000",
  "viewport": "mobile",              # desktop | mobile (default desktop)
  "steps": [
    {"action": "goto", "url": "/"},
    {"action": "click", "selector": "text=Sign up"},
    {"action": "fill", "selector": "#email", "value": "test@example.com"},
    {"action": "select", "selector": "#country", "value": "BD"},
    {"action": "check", "selector": "#terms"},
    {"action": "press", "selector": "#email", "key": "Enter"},
    {"action": "click", "selector": "button[type=submit]"},
    {"action": "expect_url", "contains": "/welcome"},
    {"action": "expect_text", "text": "Welcome"},
    {"action": "expect_visible", "selector": ".dashboard"},
    {"action": "wait", "ms": 500},
    {"action": "wait_for", "selector": ".loaded"},
    {"action": "hover", "selector": ".menu"},
    {"action": "screenshot", "name": "after-signup"}
  ]
}

Selectors are Playwright selectors: CSS, text=..., role=button[name="Save"], etc.
Prefer what a user sees (text=, role=) so the flow fails when the UI is confusing.

Usage:
  python run_flow.py flows/signup.json --out qa-run-1/flows
  python run_flow.py flows/*.json --out qa-run-1/flows
Exit code 1 if any flow fails.
"""
import argparse
import glob
import json
import os
import re
import shutil
import sys
import time
from urllib.parse import urljoin

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sys.exit("Playwright is not installed. Run: pip install playwright && playwright install chromium")

VIEWPORTS = {"desktop": {"width": 1366, "height": 850}, "mobile": {"width": 390, "height": 844}}


def launch(p, headed):
    try:
        return p.chromium.launch(headless=not headed)
    except Exception:
        for n in ("google-chrome", "chromium", "chromium-browser", "chrome"):
            if shutil.which(n):
                return p.chromium.launch(headless=not headed, executable_path=shutil.which(n))
        raise


def run(flow, browser, out, timeout, slow_step_ms):
    vp = flow.get("viewport", "desktop")
    ctx = browser.new_context(viewport=VIEWPORTS.get(vp, VIEWPORTS["desktop"]),
                              is_mobile=vp == "mobile", has_touch=vp == "mobile")
    page = ctx.new_page()
    events = []
    page.on("pageerror", lambda e: events.append(f"JS error: {e}"))
    page.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and events.append(f"Console error: {m.text[:200]}"))
    page.on("response", lambda r: r.status >= 400 and events.append(f"HTTP {r.status} {r.request.method} {r.url[:150]}"))
    page.on("dialog", lambda d: (events.append(f"Native {d.type}(): {d.message[:100]}"), d.accept()))
    base = flow.get("base_url", "")
    slug = re.sub(r"[^a-z0-9]+", "-", flow.get("name", "flow").lower()).strip("-")[:50]
    results, ok = [], True
    for i, s in enumerate(flow["steps"], 1):
        a = s["action"]
        t0 = time.time()
        err = None
        try:
            if a == "goto":
                page.goto(urljoin(base + "/", s["url"].lstrip("/")) if base and not s["url"].startswith("http") else s["url"], timeout=timeout)
            elif a == "click":
                page.click(s["selector"], timeout=timeout)
            elif a == "fill":
                page.fill(s["selector"], s["value"], timeout=timeout)
            elif a == "select":
                page.select_option(s["selector"], s["value"], timeout=timeout)
            elif a == "check":
                page.check(s["selector"], timeout=timeout)
            elif a == "press":
                page.press(s.get("selector", "body"), s["key"], timeout=timeout)
            elif a == "hover":
                page.hover(s["selector"], timeout=timeout)
            elif a == "wait":
                page.wait_for_timeout(int(s.get("ms", 1000)))
            elif a == "wait_for":
                page.wait_for_selector(s["selector"], timeout=timeout)
            elif a == "expect_text":
                page.wait_for_selector(f"text={s['text']}", timeout=timeout)
            elif a == "expect_url":
                deadline = time.time() + timeout / 1000
                while s["contains"] not in page.url and time.time() < deadline:
                    page.wait_for_timeout(200)
                if s["contains"] not in page.url:
                    raise AssertionError(f"URL is {page.url}, expected it to contain {s['contains']}")
            elif a == "expect_visible":
                page.wait_for_selector(s["selector"], state="visible", timeout=timeout)
            elif a == "screenshot":
                pass
            else:
                raise ValueError(f"Unknown action {a}")
            try:
                page.wait_for_load_state("networkidle", timeout=3000)
            except Exception:
                pass
        except Exception as e:
            err = str(e).split("\n")[0][:300]
        ms = (time.time() - t0) * 1000
        shot = os.path.join(out, f"{slug}__{i:02d}_{a}.png")
        try:
            page.screenshot(path=shot, full_page=True)
        except Exception:
            shot = None
        step_events, events[:] = list(events), []
        status = "fail" if err else ("warn" if step_events or ms > slow_step_ms else "pass")
        results.append(dict(step=i, action=a, detail={k: v for k, v in s.items() if k != "action"},
                            status=status, ms=round(ms), error=err, events=step_events,
                            screenshot=os.path.basename(shot) if shot else None))
        if err:
            ok = False
            if not s.get("optional"):
                break
    ctx.close()
    return dict(name=flow.get("name"), persona=flow.get("persona"), viewport=vp, passed=ok, steps=results)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("flows", nargs="+")
    ap.add_argument("--out", default="qa-flows")
    ap.add_argument("--timeout", type=int, default=8000)
    ap.add_argument("--slow-step-ms", type=int, default=3000)
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    files = [f for pat in args.flows for f in glob.glob(pat)]
    all_res = []
    with sync_playwright() as p:
        b = launch(p, args.headed)
        for f in files:
            all_res.append(run(json.load(open(f)), b, args.out, args.timeout, args.slow_step_ms))
        b.close()
    json.dump(all_res, open(os.path.join(args.out, "flows.json"), "w"), indent=2)
    md = ["# User-flow results", ""]
    for r in all_res:
        md.append(f"## {'PASS' if r['passed'] else 'FAIL'} — {r['name']} ({r['viewport']})")
        if r.get("persona"):
            md.append(f"_Persona: {r['persona']}_")
        md.append("")
        for s in r["steps"]:
            icon = {"pass": "ok", "warn": "WARN", "fail": "FAIL"}[s["status"]]
            line = f"{s['step']}. [{icon}] {s['action']} {json.dumps(s['detail'])} — {s['ms']} ms"
            if s["error"]:
                line += f"\n   - error: {s['error']}"
            for e in s["events"]:
                line += f"\n   - {e}"
            md.append(line)
        md.append("")
    open(os.path.join(args.out, "flows.md"), "w").write("\n".join(md))
    for r in all_res:
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['name']}")
    print(f"Details: {os.path.join(args.out, 'flows.md')}")
    sys.exit(0 if all(r["passed"] for r in all_res) else 1)


if __name__ == "__main__":
    main()
