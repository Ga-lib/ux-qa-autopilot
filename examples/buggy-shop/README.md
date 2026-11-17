# Demo: a deliberately broken shop

This tiny site has about 20 planted problems: a JS error on click, dead buttons,
a 404 link, a broken image, unlabeled fields, a visible password, low contrast,
sideways scrolling on phones, and more. Use it to try the skill.

```bash
cd examples/buggy-shop
python3 -m http.server 8000
```

Then ask Claude: *"Test http://localhost:8000 for usability and UI bugs and fix what you find."*
