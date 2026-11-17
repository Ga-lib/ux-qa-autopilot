# UX & QA report — {App name}

**Date:** {date} · **Build/commit:** {commit or "working tree"} · **Tested at:** {url}
**Scope:** {pages/flows covered} · **Viewports:** desktop 1366px, mobile 390px
**Personas:** {e.g. first-time visitor on a phone; returning admin on desktop}

## Summary
{2–4 sentences: overall health, the biggest risks to users, what was fixed.}

| Severity | Found | Fixed | Open |
|---|---|---|---|
| Critical | | | |
| Major | | | |
| Minor | | | |
| Trivial | | | |

## Top issues
{The 3–5 issues that hurt users most, one line each, linked to their IDs below.}

## Issues

### UX-001 · {Short title} — {Critical|Major|Minor|Trivial} · {Fixed|Open|Needs decision}
- **Where:** {page / component / file:line}
- **Who is affected:** {persona, device, % of users if known}
- **What happens:** {what the user sees or experiences}
- **Steps to reproduce:** 1. … 2. … 3. …
- **Expected:** {what should happen}
- **Evidence:** `{shots/...png}` · {console/network message}
- **Cause:** {root cause in the code, if found}
- **Fix:** {what was changed — files and a one-line description — or the recommended change}
- **Verified:** {re-run result, e.g. "gone in run 2" }

{repeat}

## Improvement suggestions (not bugs)
{Ideas that would make the app easier or more pleasant, ranked by impact vs effort.}

| Suggestion | Impact | Effort | Notes |
|---|---|---|---|

## Needs a human decision
{Fixes you did not apply because they change product behaviour, copy, branding,
or data — with your recommendation for each.}

## Method
- Automated exploration: `explore.py` ({N} pages × 2 viewports, {M} controls clicked, {K} forms probed)
- User flows: {list of flows run with pass/fail}
- Visual/heuristic review of screenshots against Nielsen's heuristics, WCAG basics and mobile guidelines
- Code review of {areas}
- Before/after comparison: `compare_runs.py` ({X} fixed, {Y} remaining, {Z} new)

## Limitations
{What was not tested: logged-in areas without credentials, payments, real devices,
screen readers, performance under load, etc.}
