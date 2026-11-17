# Fix patterns

How to fix the issues explore.py reports, plus the common UX problems from the
review checklist. Examples are plain HTML/CSS/JS with React notes; translate to
the project's framework and existing style (Tailwind classes, CSS modules,
styled-components...). Match what the codebase already does.

## Contents
- JavaScript and network errors
- Dead clicks and broken interactions
- Forms
- Accessibility
- Layout and mobile
- Feedback and states
- Content

---

## JavaScript and network errors

**js-error / console-error**: open the stack trace, find the line, fix the root
cause (undefined property, wrong import, missing null check). Do not just wrap it
in try/catch and swallow it. If data can genuinely be missing, render a fallback.
```js
// before: crashes when user has no profile yet
<h2>{user.profile.name}</h2>
// after
<h2>{user.profile?.name ?? 'New user'}</h2>
```

**http-error / server-error / request-failed**: check whether the URL is wrong
(typo, missing base path, wrong env variable) or the backend route is broken.
Then make sure the UI handles failure: show an error message with a retry
button instead of an empty area.

**broken-image**: fix the path (case-sensitive on Linux servers!), or move the
asset into the public/static folder. Add a fallback for user-uploaded images.

## Dead clicks and broken interactions

**dead-click**: the button has no handler, the handler fails silently, or it
changes state that is not rendered. Fix in this order:
1. Wire up the handler (check event name, binding, that the component re-renders).
2. If the feature is not built yet, hide the button or disable it with a tooltip
   ("Coming soon") — a button that does nothing is worse than no button.
3. Give instant feedback (pressed state, spinner, toast) for anything async.

**click-blocked / covered-control**: an overlay, sticky header, invisible
element or cookie banner sits on top. Fix z-index/stacking, add
`pointer-events: none` to decorative overlays, or add padding so content is
not under fixed bars.

## Forms

**form-no-feedback / form-accepts-empty / form-accepts-invalid**:
```html
<label for="email">Email</label>
<input id="email" name="email" type="email" required autocomplete="email"
       aria-describedby="email-error">
<p id="email-error" class="field-error" role="alert" hidden>Enter an email like name@example.com</p>
```
```js
form.addEventListener('submit', (e) => {
  e.preventDefault();
  const email = form.email;
  const ok = email.checkValidity();
  email.setAttribute('aria-invalid', String(!ok));
  document.getElementById('email-error').hidden = ok;
  if (!ok) { email.focus(); return; }
  submitBtn.disabled = true; submitBtn.textContent = 'Sending…';
  // ...send, then show success message or server error, re-enable button
});
```
Always validate on the server too; client checks are for user experience only.
Keep the user's input after an error. Show a clear success state afterwards.

**input-no-label**: add a visible `<label for>`. If design truly forbids a
visible label (e.g. a search box with icon), use `aria-label`.

**wrong-input-type / password-visible**: use `type="email" | "tel" | "number" |
"password"` and proper `autocomplete` values.

## Accessibility

**control-no-name**: icon-only buttons need `aria-label="Close"` (and the icon
`aria-hidden="true"`). Links need descriptive text.

**img-no-alt**: meaningful image → describe it; decorative → `alt=""`.

**click-div-not-focusable / fake-link**: use a real `<button type="button">`.
If you can't, add `role="button" tabindex="0"` and handle Enter and Space.

**no-focus-indicator**: never remove outlines without replacement.
```css
:focus-visible { outline: 3px solid #2563eb; outline-offset: 2px; }
```

**low-contrast**: darken the text or lighten the background until it meets
4.5:1 (3:1 for large text). Prefer adjusting the design token/variable so it
fixes every place it is used.

**missing-lang / missing-title / no-h1 / heading-skip / duplicate-id**: one-line
markup fixes; set a unique, descriptive title per route (e.g. "Cart – ShopName").

## Layout and mobile

**horizontal-overflow**: find the culprit element from the report. Usual causes:
fixed px widths, long unbroken strings/URLs, images without `max-width`, `100vw`
plus padding, wide tables.
```css
img, video { max-width: 100%; height: auto; }
.container { width: 100%; max-width: 1200px; padding-inline: 16px; box-sizing: border-box; }
.long-text { overflow-wrap: anywhere; }
.table-wrap { overflow-x: auto; }
```

**missing-viewport / zoom-disabled**:
```html
<meta name="viewport" content="width=device-width, initial-scale=1">
```

**small-tap-target**: `min-height: 44px; min-width: 44px;` or more padding;
add spacing between adjacent targets.

**tiny-text**: body ≥ 16px, secondary text ≥ 13–14px; inputs ≥ 16px on mobile.

**clipped-text**: allow wrapping, or use `text-overflow: ellipsis` with a
`title` attribute showing the full text.

## Feedback and states

**native-dialog**: replace `alert()` with an inline message, toast, or an
accessible modal; replace `confirm()` for deletes with a modal or an undo toast.

**slow-page**: check the network panel in findings (huge images, many
requests, blocking scripts). Compress/resize images, lazy-load below the fold,
show skeletons while loading.

Missing empty/loading/error states (from visual review):
```jsx
if (loading) return <Skeleton rows={5} />;
if (error) return <ErrorBox message="Couldn't load orders." onRetry={refetch} />;
if (!orders.length) return <Empty title="No orders yet" action={<Button>Browse products</Button>} />;
return <OrderList orders={orders} />;
```

## Content

**content-smell** ("undefined", "NaN", "[object Object]", "null null"): a
value is missing or the wrong type is being rendered. Trace the data, fix the
source, and add a formatter/fallback. Lorem ipsum/TODO: replace with real copy
or flag it for the owner in the report if you can't know the right text.
