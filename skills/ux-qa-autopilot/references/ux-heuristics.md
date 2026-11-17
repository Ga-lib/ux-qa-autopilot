# UX review checklist (for screenshots and code)

The scripts catch what a machine can measure. This list covers what needs a
human eye. Look at each screenshot as the persona would, and ask these questions.
Write down only problems you can point to on a screenshot or in the code.

## Contents
1. Nielsen's 10 heuristics, made concrete
2. First impression (5-second test)
3. Forms
4. States: empty, loading, error, success
5. Mobile
6. Visual design and layout
7. Copy and content
8. Accessibility beyond the automated checks
9. Code smells that cause UX bugs

---

## 1. Nielsen's 10 heuristics, made concrete

| # | Heuristic | What to look for |
|---|---|---|
| 1 | Visibility of system status | Does every click show a response within ~100 ms (pressed state, spinner, toast)? Is long work shown with progress? Can the user tell which page/tab they are on? |
| 2 | Match with the real world | Jargon, internal names, error codes shown to users ("ERR_422", "null", "entity"). Icons with unclear meaning and no label. |
| 3 | User control and freedom | Can you undo, cancel, go back, close a modal with Esc or by clicking outside? Destructive actions confirmed or undoable? |
| 4 | Consistency and standards | Same action named the same everywhere? Primary buttons look the same on every page? Links look like links? |
| 5 | Error prevention | Inputs constrained (date pickers, type=email, max length)? Disabled submit until valid, or clear inline errors? Double-submit prevented? |
| 6 | Recognition over recall | Options visible instead of remembered; recent items, sensible defaults, placeholders that are examples, not labels. |
| 7 | Flexibility and efficiency | Keyboard shortcuts / Enter-to-submit, search, bulk actions for power users. |
| 8 | Aesthetic and minimalist design | Competing calls to action, walls of text, too many colors, decorative clutter above the fold. |
| 9 | Help users recover from errors | Errors say what happened AND how to fix it, next to the field, in plain words. Entered data is kept after an error. |
| 10 | Help and documentation | Tooltips or help text for anything non-obvious; empty states that explain what to do first. |

## 2. First impression (5-second test)
- Within 5 seconds of the home/landing screenshot, can you say what the product does and what to do next?
- Is there exactly one obvious primary action above the fold?
- Does the page look finished (no default fonts, placeholder images, broken layout)?

## 3. Forms
- Every field has a visible label (placeholder alone is not a label).
- Required vs optional is marked; only ask for what is needed.
- Errors appear inline next to the field, in red AND with text/icon (not color alone).
- Error is shown on blur or submit, not while the user is still typing the first character.
- Submit button says what it does ("Create account", not "Submit"); shows loading and blocks double clicks.
- After success: clear confirmation and a next step.
- Correct input types: email, tel, number, date, password with show/hide.
- Logical tab order; Enter submits; autofocus on the first field where sensible.

## 4. States
For every list, table, dashboard and async action, check all four states exist:
- **Empty**: friendly explanation + a button to create the first item.
- **Loading**: skeleton or spinner; layout does not jump when data arrives.
- **Error**: message + retry; never a blank area or raw stack trace.
- **Success**: feedback that the action worked.

## 5. Mobile (390 px screenshots)
- No sideways scrolling; nothing cut off at the right edge.
- Tap targets at least 44×44 px with spacing between them.
- Text at least 16 px for body copy; inputs ≥ 16 px (else iOS zooms in).
- Navigation reachable (hamburger works, menu closes after choosing).
- Fixed headers/footers/cookie banners do not cover content or buttons.
- Tables become cards or scroll inside their own container.

## 6. Visual design and layout
- Clear hierarchy: one H1, obvious section headings, primary action stands out.
- Consistent spacing scale and alignment (look for things 1–3 px off).
- Contrast: text readable on every background, including text over images.
- No orphaned elements, overlapping text, images stretched or pixelated.
- Hover/focus/active/disabled states exist and look different.

## 7. Copy and content
- Spelling/grammar errors, inconsistent capitalization ("Sign up" vs "Sign Up").
- Placeholder text left in (Lorem ipsum, TODO, "Title here", "undefined", "NaN").
- Numbers/dates formatted for humans (1,250 not 1250.000000; "2 days ago" or a real date).
- Button labels are verbs; links describe their destination (not "click here").

## 8. Accessibility beyond the automated checks
- Can you complete the main flow with keyboard only? Is focus visible at every step?
- Modals trap focus and return it on close.
- Information is not conveyed by color alone (status chips, form errors, charts).
- Motion: no auto-playing carousels without pause; respects prefers-reduced-motion.

## 9. Code smells that cause UX bugs
Search the codebase for these when you have it:
- `onClick` on `div`/`span` without `role`, `tabIndex` and key handler → not keyboard usable.
- `outline: none` / `outline: 0` without a replacement focus style.
- `alert(` / `confirm(` for normal messages.
- Fetch calls with no `catch` / no error UI; `console.log(error)` as the only handling.
- `useEffect` with missing dependencies or no cleanup → stale data, double requests.
- Array `.map` without stable `key`; list items jumping or losing input state.
- Forms without `preventDefault`, or without disabling the submit button while pending.
- Hard-coded widths in px on containers (`width: 1200px`) → mobile overflow.
- `z-index` wars (values like 9999) → overlays covering controls.
- Missing `loading`/`error` branches in components that render async data.
