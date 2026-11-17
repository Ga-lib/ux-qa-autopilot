// In-page heuristic checks for usability, accessibility and layout problems.
// Injected by explore.py with page.evaluate(). Returns an array of findings.
// Self-contained on purpose: no network access or npm packages needed.
(() => {
  const findings = [];
  const MAX_PER_RULE = 15;
  const counts = {};

  function add(rule, severity, message, el, extra) {
    counts[rule] = (counts[rule] || 0) + 1;
    if (counts[rule] > MAX_PER_RULE) return;
    findings.push(Object.assign({
      rule, severity, message,
      selector: el ? cssPath(el) : null,
      snippet: el ? (el.outerHTML || '').slice(0, 160) : null,
    }, extra || {}));
  }

  function cssPath(el) {
    if (!(el instanceof Element)) return null;
    if (el.id) return '#' + CSS.escape(el.id);
    const parts = [];
    while (el && el.nodeType === 1 && parts.length < 5) {
      let part = el.nodeName.toLowerCase();
      if (el.id) { parts.unshift('#' + CSS.escape(el.id)); break; }
      const cls = [...el.classList].slice(0, 2).map(c => '.' + CSS.escape(c)).join('');
      part += cls;
      const parent = el.parentElement;
      if (parent) {
        const same = [...parent.children].filter(c => c.nodeName === el.nodeName);
        if (same.length > 1) part += `:nth-of-type(${same.indexOf(el) + 1})`;
      }
      parts.unshift(part);
      el = parent;
    }
    return parts.join(' > ');
  }

  function visible(el) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }

  function accessibleName(el) {
    const labelledby = el.getAttribute('aria-labelledby');
    if (labelledby) {
      const t = labelledby.split(/\s+/).map(id => document.getElementById(id)?.textContent || '').join(' ').trim();
      if (t) return t;
    }
    const aria = el.getAttribute('aria-label');
    if (aria && aria.trim()) return aria.trim();
    if (el.id) {
      const lab = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lab && lab.textContent.trim()) return lab.textContent.trim();
    }
    const wrap = el.closest('label');
    if (wrap && wrap.textContent.trim()) return wrap.textContent.trim();
    const title = el.getAttribute('title');
    if (title && title.trim()) return title.trim();
    const txt = (el.innerText || el.textContent || '').trim();
    if (txt) return txt;
    const img = el.querySelector && el.querySelector('img[alt]:not([alt=""]), svg title');
    if (img) return (img.getAttribute('alt') || img.textContent || '').trim();
    if (el.tagName === 'INPUT' && ['submit', 'button', 'reset'].includes(el.type) && el.value) return el.value;
    return '';
  }

  // ---------- document level ----------
  if (!document.title || !document.title.trim())
    add('missing-title', 'minor', 'Page has no <title>; users cannot tell tabs apart and screen readers announce nothing.');
  if (!document.documentElement.getAttribute('lang'))
    add('missing-lang', 'minor', '<html> has no lang attribute; screen readers may mispronounce content.');
  const vp = document.querySelector('meta[name="viewport"]');
  if (!vp) add('missing-viewport', 'major', 'No <meta name="viewport">; the page will render zoomed-out on phones.');
  else if (/user-scalable\s*=\s*no|maximum-scale\s*=\s*1(\.0)?\b/.test(vp.content))
    add('zoom-disabled', 'major', 'Viewport meta blocks pinch-zoom, which hurts low-vision users.');

  const h1s = [...document.querySelectorAll('h1')].filter(visible);
  if (h1s.length === 0) add('no-h1', 'minor', 'No visible <h1>; the page lacks a clear main heading.');
  let lastLevel = 0;
  for (const h of document.querySelectorAll('h1,h2,h3,h4,h5,h6')) {
    if (!visible(h)) continue;
    const lvl = +h.tagName[1];
    if (lastLevel && lvl > lastLevel + 1)
      add('heading-skip', 'trivial', `Heading level jumps from h${lastLevel} to h${lvl}.`, h);
    lastLevel = lvl;
  }

  const ids = {};
  for (const el of document.querySelectorAll('[id]')) ids[el.id] = (ids[el.id] || 0) + 1;
  for (const [id, n] of Object.entries(ids))
    if (n > 1) add('duplicate-id', 'minor', `id="${id}" is used ${n} times; labels and scripts may target the wrong element.`, document.getElementById(id));

  // ---------- images ----------
  for (const img of document.querySelectorAll('img')) {
    if (!img.hasAttribute('alt') && visible(img))
      add('img-no-alt', 'minor', 'Image has no alt attribute.', img);
    if (img.complete && img.naturalWidth === 0 && img.getAttribute('src'))
      add('broken-image', 'major', `Image failed to load: ${img.getAttribute('src')}`, img);
  }

  // ---------- interactive elements ----------
  const interactive = document.querySelectorAll('a[href], button, input, select, textarea, [role="button"], [onclick], [tabindex]');
  const VW = window.__QA_VW || window.innerWidth;
  const isMobile = VW < 600;
  for (const el of interactive) {
    if (!visible(el)) continue;
    const tag = el.tagName;
    if (tag === 'INPUT' && el.type === 'hidden') continue;

    if (['A', 'BUTTON'].includes(tag) || el.getAttribute('role') === 'button') {
      if (!accessibleName(el)) add('control-no-name', 'major', `${tag.toLowerCase()} has no text or accessible name; users cannot tell what it does.`, el);
    }
    if (['INPUT', 'SELECT', 'TEXTAREA'].includes(tag) && !['submit', 'button', 'reset', 'image'].includes(el.type)) {
      const name = accessibleName(el);
      const hasLabel = el.labels && el.labels.length > 0;
      if (!hasLabel && !el.getAttribute('aria-label') && !el.getAttribute('aria-labelledby'))
        add('input-no-label', name ? 'minor' : 'major',
          el.placeholder ? 'Form field relies on placeholder as its only label (disappears while typing).' : 'Form field has no label.', el);
    }
    if (tag === 'A') {
      const href = el.getAttribute('href') || '';
      if (href === '#' || href.startsWith('javascript:'))
        if (!el.getAttribute('role')) add('fake-link', 'minor', `Link with href="${href}" behaves like a button; use <button> or a real URL.`, el);
    }
    if ((el.hasAttribute('onclick') || el.getAttribute('role') === 'button') && !['A', 'BUTTON', 'INPUT', 'SELECT', 'TEXTAREA'].includes(tag)) {
      if (!el.hasAttribute('tabindex')) add('click-div-not-focusable', 'major', 'Clickable element is not keyboard-focusable.', el);
    }
    const tabidx = parseInt(el.getAttribute('tabindex'));
    if (tabidx > 0) add('positive-tabindex', 'minor', `tabindex="${tabidx}" breaks natural keyboard order.`, el);

    if (isMobile) {
      const r = el.getBoundingClientRect();
      const inline = tag === 'A' && getComputedStyle(el).display === 'inline' && el.closest('p,li,td');
      if (!inline && (r.width < 32 || r.height < 32))
        add('small-tap-target', 'minor', `Tap target is ${Math.round(r.width)}x${Math.round(r.height)}px (aim for at least 44x44 on touch screens).`, el);
    }
    const s = getComputedStyle(el);
    if (s.cursor === 'auto' && (el.hasAttribute('onclick') || el.getAttribute('role') === 'button') && tag !== 'BUTTON')
      add('no-pointer-cursor', 'trivial', 'Clickable element does not show a pointer cursor.', el);
  }

  // focus outline removed globally?
  try {
    const btn = document.querySelector('button, a[href], input');
    if (btn && visible(btn)) {
      btn.focus({ preventScroll: true });
      const s = getComputedStyle(btn);
      const noOutline = (s.outlineStyle === 'none' || parseFloat(s.outlineWidth) === 0) && s.boxShadow === 'none';
      if (noOutline && btn.matches(':focus-visible, :focus'))
        add('no-focus-indicator', 'major', 'Focused element shows no visible outline; keyboard users lose their place.', btn);
      btn.blur();
    }
  } catch (e) { }

  // ---------- color contrast (text) ----------
  function parseColor(c) {
    const m = c.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(/[,\s/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function lum({ r, g, b }) {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function bgOf(el) {
    while (el) {
      const s = getComputedStyle(el);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null; // can't judge images/gradients
      const c = parseColor(s.backgroundColor);
      if (c && c.a > 0.9) return c;
      el = el.parentElement;
    }
    return { r: 255, g: 255, b: 255, a: 1 };
  }
  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  let node;
  while ((node = walker.nextNode())) {
    const t = node.textContent.trim();
    if (t.length < 2) continue;
    const el = node.parentElement;
    if (!el || seen.has(el) || !visible(el)) continue;
    seen.add(el);
    const s = getComputedStyle(el);
    const fg = parseColor(s.color), bg = bgOf(el);
    if (!fg || !bg) continue;
    const l1 = lum(fg), l2 = lum(bg);
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    const size = parseFloat(s.fontSize), bold = parseInt(s.fontWeight) >= 700;
    const large = size >= 24 || (bold && size >= 18.66);
    const need = large ? 3 : 4.5;
    if (ratio < need)
      add('low-contrast', ratio < 3 ? 'major' : 'minor',
        `Text contrast ${ratio.toFixed(2)}:1 (needs ${need}:1): "${t.slice(0, 40)}"`, el);
    if (size < 12 && t.length > 3)
      add('tiny-text', 'minor', `Font size ${size}px is hard to read: "${t.slice(0, 40)}"`, el);
  }

  // ---------- layout ----------
  const docW = document.documentElement.scrollWidth, winW = VW;
  if (docW > winW + 2) {
    let culprit = null;
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.right > winW + 2 && visible(el)) { culprit = el; break; }
    }
    add('horizontal-overflow', 'major', `Page is ${docW}px wide in a ${winW}px viewport; users must scroll sideways.`, culprit);
  }
  // text clipped by overflow:hidden
  for (const el of document.querySelectorAll('button, a, label, h1, h2, h3, .card, [class*="title"]')) {
    if (!visible(el)) continue;
    const s = getComputedStyle(el);
    if ((s.overflow === 'hidden' || s.overflowX === 'hidden') && s.textOverflow !== 'ellipsis' && el.scrollWidth > el.clientWidth + 2)
      add('clipped-text', 'minor', 'Text is cut off inside its container.', el);
  }
  // overlapping clickable elements (sampling)
  const clickables = [...document.querySelectorAll('a[href], button')].filter(visible).slice(0, 80);
  for (const el of clickables) {
    const r = el.getBoundingClientRect();
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    if (cx < 0 || cy < 0 || cx > window.innerWidth || cy > window.innerHeight) continue;
    const top = document.elementFromPoint(cx, cy);
    if (top && top !== el && !el.contains(top) && !top.contains(el))
      add('covered-control', 'major', `Control is covered by another element (${top.tagName.toLowerCase()}${top.className ? '.' + String(top.className).split(' ')[0] : ''}); clicks will miss it.`, el);
  }

  // ---------- content smells ----------
  const bodyText = document.body ? document.body.innerText : '';
  for (const bad of ['undefined', 'NaN', '[object Object]', 'null null', 'Lorem ipsum', '{{', 'TODO']) {
    const re = new RegExp(`(^|[^\\w])${bad.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}([^\\w]|$)`, 'i');
    if (re.test(bodyText)) add('content-smell', bad === 'Lorem ipsum' || bad === 'TODO' ? 'minor' : 'major', `Visible text contains "${bad}" — likely a bug or placeholder.`);
  }

  // forms
  for (const form of document.querySelectorAll('form')) {
    if (!visible(form)) continue;
    const submit = form.querySelector('button:not([type="button"]), input[type="submit"]');
    if (!submit) add('form-no-submit', 'minor', 'Form has no submit button; Enter key may be the only way to submit.', form);
    for (const inp of form.querySelectorAll('input')) {
      if (inp.type === 'email' || /email/i.test(inp.name + inp.id)) {
        if (inp.type === 'text') add('wrong-input-type', 'minor', 'Email field uses type="text"; phones show the wrong keyboard and no format check.', inp);
      }
      if (/phone|tel|mobile/i.test(inp.name + inp.id) && inp.type === 'text')
        add('wrong-input-type', 'trivial', 'Phone field uses type="text"; use type="tel".', inp);
      if (/pass/i.test(inp.name + inp.id) && inp.type === 'text')
        add('password-visible', 'major', 'Password field is type="text"; the password is shown in plain text.', inp);
    }
  }

  return findings;
})();
