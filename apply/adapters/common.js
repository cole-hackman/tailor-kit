/*
 * apply/adapters/common.js
 *
 * Shared helpers for the per-ATS adapters. Plain browser JS, no imports.
 * scripts/build-adapter.py concatenates this file with one adapter file and
 * the harness (or Claude in Chrome's javascript_tool) injects the result.
 *
 * Safety: every click in this code goes through U.safeClick, which refuses any
 * element that is not on an allowlist (text-like inputs, checkbox, radio,
 * non-button elements, and buttons with an explicit type of "button"). Buttons
 * and inputs without an explicit non-submit type are refused, so no helper
 * here can activate a form's default button.
 */
(function () {
  var U = {};
  var cc = { adapters: {}, util: U, run: null, dump: null, scan: null };
  window.__ccApply = cc;

  var CLICKABLE_INPUT = ['text', 'email', 'tel', 'url', 'number', 'date', 'search', 'checkbox', 'radio'];

  // ---- timing and text -----------------------------------------------------
  U.sleep = function (ms) {
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
  };

  // Poll fn() until it returns a truthy value or ms elapses. Returns the value or null.
  U.waitFor = async function (fn, ms, step) {
    var end = Date.now() + (ms || 3000);
    while (Date.now() < end) {
      var v = null;
      try { v = fn(); } catch (e) { v = null; }
      if (v) return v;
      await U.sleep(step || 60);
    }
    return null;
  };

  U.text = function (el) {
    return el ? String(el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim() : '';
  };

  // Normalized text for comparison: case, whitespace and required asterisks ignored.
  U.norm = function (s) {
    return String(s == null ? '' : s).replace(/\*/g, ' ').replace(/\s+/g, ' ').trim().toLowerCase();
  };

  U.visible = function (el) {
    if (!el || !el.getBoundingClientRect) return false;
    var r = el.getBoundingClientRect();
    var cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none';
  };

  // ---- clicking (the only click path) --------------------------------------
  U.clickable = function (el) {
    if (!el || !el.tagName) return false;
    var tag = el.tagName;
    if (tag === 'INPUT') {
      var t = (el.getAttribute('type') || 'text').toLowerCase();
      return CLICKABLE_INPUT.indexOf(t) >= 0;
    }
    if (tag === 'BUTTON') {
      if ((el.getAttribute('type') || '').toLowerCase() === 'button') return true;
      // Ashby's Yes/No pairs are untyped buttons outside any form. Allow exactly
      // that shape: no form owner, text exactly Yes or No, and a sibling button
      // with the other answer. Nothing else without type="button" is clickable.
      var ans = U.norm(U.text(el));
      if (el.form || el.hasAttribute('type') || (ans !== 'yes' && ans !== 'no')) return false;
      var other = ans === 'yes' ? 'no' : 'yes';
      var sibs = el.parentElement ? [].slice.call(el.parentElement.querySelectorAll('button')) : [];
      return sibs.some(function (b) { return b !== el && U.norm(U.text(b)) === other; });
    }
    if (tag === 'A' || tag === 'FORM') return false;
    if (tag === 'LABEL') return !el.control || U.clickable(el.control);
    return true; // div, li, span, textarea, select, etc. never activate a form
  };

  U.safeClick = function (el, why) {
    if (!U.clickable(el)) {
      var t = el.getAttribute && el.getAttribute('type');
      throw new Error('refused click on ' + el.tagName + ' type=' + (t || '(none)') + (why ? ' (' + why + ')' : ''));
    }
    el.click();
  };

  // ---- value setting (React-safe, from extension/autofill.js) --------------
  U.setNativeValue = function (el, v, opts) {
    var proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
      : el instanceof HTMLSelectElement ? HTMLSelectElement.prototype
      : HTMLInputElement.prototype;
    var setter = Object.getOwnPropertyDescriptor(proto, 'value');
    if (setter && setter.set) setter.set.call(el, v);
    else el.value = v;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
    if (!(opts && opts.noBlur)) el.dispatchEvent(new Event('blur', { bubbles: true }));
    return el.value;
  };

  // ---- labels ----------------------------------------------------------------
  U.labelFor = function (el) {
    var ids = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    for (var i = 0; i < ids.length; i++) {
      var n = document.getElementById(ids[i]);
      if (n && U.text(n)) return U.text(n);
    }
    if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
    if (el.id) {
      var lbl = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
      if (lbl && U.text(lbl)) return U.text(lbl);
    }
    if (el.closest && el.closest('label') && U.text(el.closest('label'))) return U.text(el.closest('label'));
    var box = el.closest && el.closest('fieldset, [role=group], [role=radiogroup], [data-field-path], [class*="fieldEntry"], [class*="field-entry"]');
    if (box) {
      var q = box.querySelector('legend, label, [class*="question-title"]');
      if (q && U.text(q)) return U.text(q);
    }
    return el.placeholder || el.name || '';
  };

  // ---- control classification --------------------------------------------------
  function controlsOf(c) {
    return [].slice.call(c.querySelectorAll('input, textarea, select, [role=combobox]'));
  }

  function yesNoButtons(c) {
    return [].slice.call(c.querySelectorAll('button, [role=radio], [role=button], [data-option]'))
      .filter(function (b) {
        var t = U.norm(U.text(b));
        var d = (b.getAttribute('data-option') || '').toLowerCase();
        return t === 'yes' || t === 'no' || d === 'yes' || d === 'no';
      });
  }

  // Returns one of: yesno combobox select date radio multicheck checkbox file
  // textarea email phone url number text, or null when the container has no control.
  U.classify = function (c) {
    if (yesNoButtons(c).length >= 2) return 'yesno';
    if (c.querySelector('input[type=file]')) return 'file';
    if (c.querySelector('[role=combobox]:not([type=search]), input[aria-haspopup=listbox]:not([type=search]), input[aria-autocomplete=list]:not([type=search])')) return 'combobox';
    if (c.querySelector('select')) return 'select';
    if (c.querySelector('input.react-datepicker__input, input[type=date], input[placeholder="Pick date..."], input[placeholder*="date" i]')) return 'date';
    if (c.querySelector('input[type=radio]')) return 'radio';
    var cbs = c.querySelectorAll('input[type=checkbox]');
    if (cbs.length > 1) return 'multicheck';
    if (cbs.length === 1) return 'checkbox';
    if (c.querySelector('textarea')) return 'textarea';
    var inp = textControl(c);
    if (!inp) return null;
    var t = (inp.getAttribute('type') || 'text').toLowerCase();
    if (t === 'email') return 'email';
    if (t === 'tel') return 'phone';
    if (t === 'url') return 'url';
    if (t === 'number') return 'number';
    return 'text';
  };

  function textControl(c) {
    var list = [].slice.call(c.querySelectorAll('input, textarea')).filter(function (el) {
      var t = (el.getAttribute('type') || 'text').toLowerCase();
      return ['text', 'email', 'tel', 'url', 'number', 'search', 'date'].indexOf(t) >= 0
        && el.getAttribute('role') !== 'combobox' && (el.id || el.name) && !el.getAttribute('aria-hidden');
    });
    var vis = list.filter(U.visible);
    return vis[0] || list[0] || null;
  }

  U.textControl = textControl;

  U.isRequired = function (c) {
    var lbl = c.querySelector('label');
    if (lbl && /required/i.test(lbl.className || '')) return true;
    var ctl = controlsOf(c)[0];
    return !!(ctl && (ctl.required || ctl.getAttribute('aria-required') === 'true'));
  };

  // ---- combobox ----------------------------------------------------------------
  U.comboValue = function (el) {
    if (el.value) return el.value;
    var host = el.closest('div');
    for (var up = 0; host && up < 3; up++) {
      var sv = host.querySelector('[class*="single-value"], [class*="singleValue"], [class*="selected-value"]');
      if (sv) return U.text(sv);
      host = host.parentElement;
    }
    return '';
  };

  // U.optionSelector lets an adapter name its suggestion element (default: ARIA options).
  U.optionSelector = '[role=option]';

  U.optionNodes = function (el) {
    var sel = U.optionSelector;
    var id = el && (el.getAttribute('aria-controls') || el.getAttribute('aria-owns'));
    var scope = id ? document.getElementById(id) : null;
    if (scope) return [].slice.call(scope.querySelectorAll(sel)).filter(U.visible);
    var up = el;
    for (var i = 0; up && i < 6; i++) {
      var found = [].slice.call(up.querySelectorAll(sel)).filter(U.visible);
      if (found.length) return found;
      up = up.parentElement;
    }
    return [].slice.call(document.querySelectorAll(sel)).filter(U.visible);
  };

  // Type one character at a time, with keydown, input and keyup, for widgets that only
  // react to key events. Single printable characters only: no control keys are sent.
  U.typeChars = async function (el, text) {
    U.setNativeValue(el, '', { noBlur: true });
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      if (ch.length !== 1 || ch === '\n' || ch === '\r') throw new Error('typeChars takes printable characters only');
      el.dispatchEvent(new KeyboardEvent('keydown', { key: ch, bubbles: true, cancelable: true }));
      U.setNativeValue(el, el.value + ch, { noBlur: true });
      el.dispatchEvent(new KeyboardEvent('keyup', { key: ch, bubbles: true, cancelable: true }));
      await U.sleep(60);
    }
  };

  // 'set' (default) types through the native setter. 'keys' types one character at a time,
  // for widgets such as Lever's location search that ignore setter-only input.
  U.typeMode = 'set';

  // Open a react-select style combobox the way a pointer would: pointer and mouse
  // events on its control container (a div). Calling click() alone does not open it.
  // Only non-submit targets are allowed.
  U.openCombo = function (el) {
    var target = el.closest('[class*="control"]') || el;
    if (!U.clickable(target)) target = el;
    if (!U.clickable(target)) throw new Error('refused to open ' + target.tagName);
    var r = target.getBoundingClientRect();
    var o = { bubbles: true, cancelable: true, composed: true, button: 0, buttons: 1,
      clientX: r.left + 8, clientY: r.top + r.height / 2, view: window };
    target.dispatchEvent(new PointerEvent('pointerdown', Object.assign({ pointerId: 1, pointerType: 'mouse', isPrimary: true }, o)));
    target.dispatchEvent(new MouseEvent('mousedown', o));
    var up = Object.assign({}, o, { buttons: 0 });
    target.dispatchEvent(new PointerEvent('pointerup', Object.assign({ pointerId: 1, pointerType: 'mouse', isPrimary: true }, up)));
    target.dispatchEvent(new MouseEvent('mouseup', up));
    target.dispatchEvent(new MouseEvent('click', up));
  };

  // The field shows the chosen option, or only its trailing part (a country
  // calling code such as "+1" for "United States +1").
  U.displayMatches = function (shown, chosen) {
    var a = U.norm(shown), b = U.norm(chosen);
    return a !== '' && (a === b || (b.length > a.length && b.slice(-a.length) === a));
  };

  // exact, then startsWith, then includes. Returns the index or -1.
  U.matchIndex = function (texts, want) {
    var w = U.norm(want);
    var i;
    for (i = 0; i < texts.length; i++) if (U.norm(texts[i]) === w) return i;
    for (i = 0; i < texts.length; i++) if (U.norm(texts[i]).indexOf(w) === 0) return i;
    for (i = 0; i < texts.length; i++) if (U.norm(texts[i]).indexOf(w) >= 0) return i;
    return -1;
  };

  // Open a typeahead or select-style combobox, type the wanted text, wait for a
  // matching role=option, click it, and verify the displayed value changed.
  U.selectCombobox = async function (el, want, opts) {
    opts = opts || {};
    var waitMs = opts.wait || 3000;
    var before = U.comboValue(el);
    try { U.openCombo(el); } catch (e) { return { ok: false, chosen: null, options: [], error: String(e.message) }; }
    await U.sleep(200);
    if (U.typeMode === 'keys') await U.typeChars(el, want);
    else U.setNativeValue(el, want, { noBlur: true });
    var found = null;
    var texts = [];
    var nodes = [];
    var findOption = function () {
      nodes = U.optionNodes(el);
      texts = nodes.map(function (n) { return U.text(n); });
      var idx = U.matchIndex(texts, want);
      if (idx >= 0) { found = idx; return true; }
      return false;
    };
    await U.waitFor(findOption, waitMs, 80);
    // Long labels such as "City, State, Country" can return no suggestions as one query.
    // Retry with the leading segment, then match the full label again.
    if (found === null && String(want).indexOf(',') > 0) {
      var head = String(want).split(',')[0].trim();
      if (U.typeMode === 'keys') await U.typeChars(el, head);
      else U.setNativeValue(el, head, { noBlur: true });
      await U.waitFor(findOption, waitMs, 80);
    }
    if (found === null) {
      return { ok: false, chosen: null, options: texts.slice(0, 40), error: 'no option matched "' + want + '"' };
    }
    var chosen = texts[found];
    try { U.safeClick(nodes[found], 'option'); } catch (e) { return { ok: false, chosen: null, options: texts.slice(0, 40), error: String(e.message) }; }
    await U.sleep(250);
    var now = U.comboValue(el);
    var ok = U.displayMatches(now, chosen);
    return { ok: ok, chosen: chosen, options: texts.slice(0, 40), shown: now, error: ok ? null : 'display did not change to chosen option' };
  };

  // Read the visible options for a combobox without choosing one.
  U.probeOptions = async function (el) {
    try { U.openCombo(el); } catch (e) { return []; }
    await U.sleep(400);
    var texts = U.optionNodes(el).map(function (n) { return U.text(n); });
    try { el.blur(); } catch (e) { /* ignore */ }
    await U.sleep(100);
    return texts.slice(0, 200);
  };

  // ---- native select, buttons, checkboxes, radios, dates ----------------------
  U.selectNative = function (el, want) {
    var w = U.norm(want);
    var opts = [].slice.call(el.options);
    var idx = -1;
    opts.forEach(function (o, i) { if (idx < 0 && U.norm(o.text) === w) idx = i; });
    if (idx < 0) opts.forEach(function (o, i) { if (idx < 0 && U.norm(o.text).indexOf(w) === 0) idx = i; });
    if (idx < 0) return { ok: false, error: 'no native option "' + want + '"', options: opts.map(function (o) { return o.text; }) };
    U.setNativeValue(el, opts[idx].value);
    return { ok: U.norm(el.options[el.selectedIndex].text) === U.norm(opts[idx].text), chosen: opts[idx].text };
  };

  U.clickYesNo = async function (container, want) {
    var btn = yesNoButtons(container).filter(function (b) {
      var t = U.norm(U.text(b));
      var d = (b.getAttribute('data-option') || '').toLowerCase();
      return t === U.norm(want) || d === U.norm(want);
    })[0];
    if (!btn) return { ok: false, error: 'no "' + want + '" button' };
    var pressed = function () { return btn.getAttribute('aria-pressed') === 'true' || btn.getAttribute('aria-checked') === 'true'; };
    if (pressed()) return { ok: true, changed: false };
    try { U.safeClick(btn, 'yes/no ' + want); } catch (e) { return { ok: false, error: String(e.message) }; }
    // React sets the pressed state on its next render, so wait for it.
    return { ok: !!(await U.waitFor(pressed, 1500)), changed: true };
  };

  U.setCheckbox = function (el, want) {
    if (!!el.checked === !!want) return { ok: true, changed: false };
    try { U.safeClick(el, 'checkbox'); } catch (e) { return { ok: false, error: String(e.message) }; }
    return { ok: !!el.checked === !!want, changed: true };
  };

  // Check the radio whose label matches want (exact, then includes).
  U.setRadioByLabel = function (container, want) {
    var radios = [].slice.call(container.querySelectorAll('input[type=radio]'));
    var labels = radios.map(function (r) { return U.labelFor(r); });
    var idx = U.matchIndex(labels, want);
    if (idx < 0) return { ok: false, error: 'no radio labelled "' + want + '"', options: labels };
    var r = radios[idx];
    if (r.checked) return { ok: true, changed: false, chosen: labels[idx] };
    try { U.safeClick(r, 'radio'); } catch (e) { return { ok: false, error: String(e.message) }; }
    return { ok: r.checked, changed: true, chosen: labels[idx] };
  };

  // Check every checkbox in a multi-checkbox group whose label is in wanted[].
  U.setMulticheck = function (container, wanted) {
    var boxes = [].slice.call(container.querySelectorAll('input[type=checkbox]'));
    var labels = boxes.map(function (b) { return U.labelFor(b); });
    var results = [];
    (wanted || []).forEach(function (w) {
      var idx = U.matchIndex(labels, w);
      if (idx < 0) { results.push({ want: w, ok: false, error: 'no checkbox labelled' }); return; }
      var r = U.setCheckbox(boxes[idx], true);
      results.push({ want: w, ok: r.ok, error: r.error || null });
    });
    return { ok: results.every(function (r) { return r.ok; }), results: results, options: labels };
  };

  // Date pickers parse typed text on change. Blur afterwards so the picker commits.
  U.setDate = async function (el, want) {
    U.setNativeValue(el, want, { noBlur: true });
    await U.sleep(200);
    el.dispatchEvent(new Event('blur', { bubbles: true }));
    await U.sleep(100);
    return { ok: U.norm(el.value) === U.norm(want), shown: el.value };
  };

  // ---- file chip ---------------------------------------------------------------
  U.fileChipText = function (container) {
    var m = U.text(container).match(/[^\s\x22\x27]+\.(pdf|docx?|rtf|odt|txt)\b/i);
    return m ? m[0] : '';
  };

  // ---- generic entry read / write -----------------------------------------------
  U.readEntry = function (c, type) {
    if (!type) return null;
    if (type === 'yesno') {
      var pressed = yesNoButtons(c).filter(function (b) {
        return b.getAttribute('aria-pressed') === 'true' || b.getAttribute('aria-checked') === 'true';
      })[0];
      return pressed ? U.text(pressed) : null;
    }
    if (type === 'combobox') {
      var cb = c.querySelector('[role=combobox]') || c.querySelector('input[aria-haspopup=listbox]') || textControl(c);
      return cb ? U.comboValue(cb) : null;
    }
    if (type === 'select') {
      var s = c.querySelector('select');
      return s && s.selectedIndex >= 0 ? U.text(s.options[s.selectedIndex]) : '';
    }
    if (type === 'checkbox') {
      var one = c.querySelector('input[type=checkbox]');
      return !!(one && one.checked);
    }
    if (type === 'multicheck') {
      return [].slice.call(c.querySelectorAll('input[type=checkbox]')).filter(function (b) { return b.checked; })
        .map(function (b) { return U.labelFor(b); });
    }
    if (type === 'radio') {
      var rad = [].slice.call(c.querySelectorAll('input[type=radio]')).filter(function (b) { return b.checked; })[0];
      return rad ? U.labelFor(rad) : null;
    }
    if (type === 'file') return U.fileChipText(c);
    if (type === 'date') {
      var d = c.querySelector('input');
      return d ? d.value : '';
    }
    var ctl = textControl(c) || c.querySelector('textarea');
    return ctl ? ctl.value : '';
  };

  U.scanOptions = async function (c, type) {
    if (type === 'yesno') return ['Yes', 'No'];
    if (type === 'select') return [].slice.call(c.querySelector('select').options).map(function (o) { return U.text(o); }).filter(function (t) { return t && !/^select|^--/i.test(t); });
    if (type === 'radio' || type === 'multicheck') return [].slice.call(c.querySelectorAll('input[type=checkbox], input[type=radio]')).map(function (b) { return U.labelFor(b); });
    if (type === 'combobox') {
      var cb = c.querySelector('[role=combobox]') || textControl(c);
      return cb ? await U.probeOptions(cb) : [];
    }
    return [];
  };

  // Fill one entry according to the packet field's type (set by scan and reviewed).
  U.fillEntry = async function (c, f) {
    var type = f.type;
    var want = f.value;
    try {
      if (type === 'file' || f.status === 'file') return { ok: true, skipped: 'file: driver uploads' };
      if (type === 'yesno') return U.clickYesNo(c, String(want));
      if (type === 'combobox' || type === 'location') {
        var cb = c.querySelector('[role=combobox]:not([type=search]), input[aria-haspopup=listbox]') || textControl(c);
        if (!cb) return { ok: false, error: 'no combobox control' };
        return await U.selectCombobox(cb, String(want));
      }
      if (type === 'select') return U.selectNative(c.querySelector('select'), String(want));
      if (type === 'radio') return U.setRadioByLabel(c, String(want));
      if (type === 'multicheck') return U.setMulticheck(c, Array.isArray(want) ? want : String(want).split(/\s*;\s*/));
      if (type === 'checkbox') return U.setCheckbox(c.querySelector('input[type=checkbox]'), want === true || String(want).toLowerCase() === 'true');
      if (type === 'date') {
        var dt = c.querySelector('input');
        if (!dt) return { ok: false, error: 'no date input' };
        return await U.setDate(dt, String(want));
      }
      if (type === 'textarea' || type === 'text' || type === 'email' || type === 'phone' || type === 'url' || type === 'number') {
        var ctl = c.querySelector('textarea') || textControl(c);
        if (!ctl) return { ok: false, error: 'no text control' };
        U.setNativeValue(ctl, String(want));
        return { ok: U.norm(ctl.value) === U.norm(want) };
      }
      return { ok: false, error: 'unsupported field type ' + type };
    } catch (e) {
      return { ok: false, error: String(e.message || e) };
    }
  };

  // ---- packet filtering (contract rules) ------------------------------------------
  // Only mapped fields, and free_response fields after verify PASS, with a value.
  // Never ask, eligibility or skip. File fields are left to the driver.
  U.allowedFields = function (packet) {
    var verifyOk = !!(packet && packet.verify && packet.verify.result === 'PASS');
    return ((packet && packet.fields) || []).filter(function (f) {
      if (!f || f.type === 'file' || f.status === 'file') return false;
      if (f.value === null || f.value === undefined || String(f.value) === '') return false;
      if (f.status === 'mapped') return true;
      if (f.status === 'free_response') {
        if (!verifyOk) return false;
        return !/\[[A-Z]{2,}[A-Z0-9-]*\]/.test(String(f.value)); // no catalog citation may remain
      }
      return false;
    });
  };

  // Each adapter's dump() is the source of truth for read-back.
  U.pickAdapter = function (loc) {
    var names = Object.keys(cc.adapters);
    for (var i = 0; i < names.length; i++) {
      if (cc.adapters[names[i]].match(loc || window.location)) return names[i];
    }
    return null;
  };

  // ---- entry discovery helpers -------------------------------------------------
  // Keep only outermost matches: drop any element that sits inside another match.
  U.outermost = function (els) {
    return els.filter(function (el) {
      return !els.some(function (other) { return other !== el && other.contains(el); });
    });
  };

  // Stable id for an entry: prefer the ATS path, then the label's for=, then the first control.
  U.uniqueId = function (base, seen) {
    var id = base || 'unnamed';
    var n = 2;
    var out = id;
    while (seen[out]) { out = id + '#' + n; n++; }
    seen[out] = true;
    return out;
  };

  // ---- run / dump / scan (entry points) ----------------------------------------
  cc.run = async function (packet) {
    if (!cc.arm) return { adapter: null, error: 'interlock not loaded; refusing to fill' };
    cc.arm();
    var name = U.pickAdapter(window.location);
    if (!name) return { adapter: null, error: 'no adapter matches ' + window.location.hostname };
    var adapter = cc.adapters[name];
    var allowed = U.allowedFields(packet);
    var fill = await adapter.fill(Object.assign({}, packet, { fields: allowed }));
    var dump = adapter.dump();
    return { adapter: name, fill: fill, dump: dump };
  };

  cc.dump = function () {
    var name = U.pickAdapter(window.location);
    if (!name) return { adapter: null, error: 'no adapter matches ' + window.location.hostname };
    return { adapter: name, dump: cc.adapters[name].dump() };
  };

  cc.scan = async function () {
    var name = U.pickAdapter(window.location);
    if (!name) return { adapter: null, error: 'no adapter matches ' + window.location.hostname };
    return { adapter: name, fields: await cc.adapters[name].scan() };
  };
})();
