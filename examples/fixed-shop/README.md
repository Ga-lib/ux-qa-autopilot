# Demo: the shop after fixes

This is `../buggy-shop` with every planted problem fixed: no JS errors, no dead
buttons, no broken links or images, labelled fields, a hidden password, good
contrast, visible focus, big enough tap targets, no sideways scrolling on phones,
and a signup form that explains errors and confirms success.

Compare the two:

```bash
python3 -m http.server 8000 --directory examples/buggy-shop &
python3 -m http.server 8001 --directory examples/fixed-shop &
python skills/ux-qa-autopilot/scripts/explore.py http://localhost:8000 --out qa/before
python skills/ux-qa-autopilot/scripts/explore.py http://localhost:8001 --out qa/after
python skills/ux-qa-autopilot/scripts/run_flow.py examples/fixed-shop/flows/signup.json --out qa/flow-after
```

The before run finds 35 issues. The after run finds none, and the signup flow passes.
