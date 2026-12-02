# UX QA Autopilot

![CI](https://github.com/Ga-lib/ux-qa-autopilot/actions/workflows/ci.yml/badge.svg)

A skill for **Claude Code** and **Claude** that tests your web app the way real users and a QA team would — then fixes what it finds.

You don't need to recruit testers or ask users what's wrong. Point Claude at your app and it will:

1. **Understand** the app: it reads the code, starts it, and works out who the users are and what they need to do.
2. **Explore** like users would. It crawls every page at desktop and phone sizes and clicks every button. It also submits forms empty or with bad data and replays key user journeys.
3. **Catch problems** automatically:
   - JavaScript errors, failed requests, 404/500 pages
   - broken images and links
   - **dead buttons** (clicks that do nothing) and forms that give no feedback
   - visible passwords, missing labels, low contrast, no keyboard focus
   - sideways scrolling on phones, tiny tap targets, "undefined"/"NaN" shown to users, native `alert()` popups, and more
4. **Review screenshots like a UX expert**, using Nielsen's heuristics, accessibility basics, mobile guidelines, forms, and empty/loading/error states.
5. **Prioritize** every issue as Critical, Major, Minor or Trivial, with evidence and steps to reproduce.
6. **Fix** the issues in your code with small, focused changes. Product or branding decisions are left to you.
7. **Verify** by re-running the same tests and showing before/after: fixed, still open, and new regressions.
8. **Report** in `qa/REPORT.md`.

## Example result

On the included demo app (`examples/buggy-shop`):

```
Before: 35 unique issues (critical 2, major 18, minor 14, trivial 1)
After:   0 issues — signup flow FAIL → PASS
```

The fixed version is in `examples/fixed-shop`, so you can reproduce both runs yourself (see [its README](examples/fixed-shop/README.md)). The tests check this on every push.

## Install

### Claude Code (recommended)

```
/plugin marketplace add Ga-lib/ux-qa-autopilot
/plugin install ux-qa-autopilot@ga-lib-skills
```

Restart Claude Code if the skill doesn't show up right away.

**Or copy it manually:**

```bash
git clone https://github.com/Ga-lib/ux-qa-autopilot.git
mkdir -p ~/.claude/skills
cp -r ux-qa-autopilot/skills/ux-qa-autopilot ~/.claude/skills/
```

(Use `.claude/skills/` inside a project instead of `~/.claude/skills/` to install it for that project only.)

### Claude (claude.ai / desktop app)

1. Download [`ux-qa-autopilot.zip`](../../releases/latest) from Releases, or zip the `skills/ux-qa-autopilot` folder yourself.
2. In Claude, open **Settings → Capabilities → Skills** and upload the zip. Code execution must be turned on.

In chat, Claude can run the scripts on a public URL, or review the screenshots and code you upload.

### Requirements

The scripts use Python and Playwright. Claude installs them when needed:

```bash
pip install playwright
playwright install chromium
```

## Use it

Just ask in plain words, for example:

- "Test my app at http://localhost:3000 for usability problems and bugs, then fix them."
- "Find UI/UX issues in this project before I launch."
- "Audit the signup flow on mobile and tell me what's confusing."
- "Only report, don't change any code."

## What's inside

```
skills/ux-qa-autopilot/
├── SKILL.md                    # the workflow Claude follows
├── scripts/
│   ├── explore.py              # crawler + click/form probing + checks, screenshots
│   ├── checks.js               # in-page accessibility/usability/layout heuristics
│   ├── run_flow.py             # replays user journeys from a JSON file
│   └── compare_runs.py         # before/after comparison
├── references/
│   ├── ux-heuristics.md        # expert review checklist
│   └── fix-patterns.md         # how to fix each kind of issue
└── assets/
    └── report-template.md
```

You can also run the scripts yourself without Claude:

```bash
python skills/ux-qa-autopilot/scripts/explore.py http://localhost:3000 --out qa/run-1
cat qa/run-1/summary.md
```

## Development

The tests run the real scripts against the two demo shops in a real browser:

```bash
pip install -r requirements-dev.txt
python -m playwright install chromium
pytest
```

They check that the explorer finds every planted problem in `buggy-shop`, reports nothing on `fixed-shop`, that the signup flow fails before and passes after, that `compare_runs.py` reports fixes and regressions correctly, and that the skill and plugin files are valid. GitHub Actions runs them on every push.

## Safety

- Buttons and links that look destructive (delete, logout, pay, checkout…) are **not** clicked unless you pass `--allow-destructive`. Use that flag only on test data.
- Run the tests against local or staging environments. Testing forms on a live site may send real emails or orders.
- Claude won't change business rules, pricing, legal text or branding without asking you.

## Limits

This skill doesn't replace real users completely. It can't feel frustration or know your business goals. It also can't test on real devices or with real screen readers. What it does is catch most problems before users ever see them.

## License

MIT © Wakib
