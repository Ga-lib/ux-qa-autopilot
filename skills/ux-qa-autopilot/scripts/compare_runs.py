#!/usr/bin/env python3
"""
compare_runs.py - compare two explore.py runs (before vs after fixes).

Usage:
  python compare_runs.py qa-run-1/findings.json qa-run-2/findings.json [--md out.md]

Prints which issues were fixed, which remain, and which are NEW (regressions).
Exit code 1 if the second run has new critical/major issues.
"""
import argparse
import json
import sys

SEV = ["critical", "major", "minor", "trivial"]


def load(path):
    d = json.load(open(path))
    return {f["id"]: f for pg in d["pages"] for f in pg["findings"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--md")
    a = ap.parse_args()
    b, c = load(a.before), load(a.after)
    fixed = [b[k] for k in b if k not in c]
    remain = [c[k] for k in c if k in b]
    new = [c[k] for k in c if k not in b]

    def count(lst):
        return ", ".join(f"{s}={sum(1 for f in lst if f['severity'] == s)}" for s in SEV)

    out = ["# Before vs after", "",
           f"- Before: {len(b)} issue instances (per page × viewport) ({count(b.values())})",
           f"- After:  {len(c)} issue instances ({count(c.values())})",
           f"- Fixed: {len(fixed)} · Remaining: {len(remain)} · New: {len(new)}", ""]
    for title, lst in (("New issues (regressions)", new), ("Still open", remain), ("Fixed", fixed)):
        if not lst:
            continue
        out.append(f"## {title} ({len(lst)})")
        for f in sorted(lst, key=lambda f: SEV.index(f["severity"]) if f["severity"] in SEV else 9):
            out.append(f"- [{f['severity']}] **{f['rule']}** {f['url']} ({f['viewport']}) — {f['message']}")
        out.append("")
    text = "\n".join(out)
    print(text)
    if a.md:
        open(a.md, "w").write(text)
    sys.exit(1 if any(f["severity"] in ("critical", "major") for f in new) else 0)


if __name__ == "__main__":
    main()
