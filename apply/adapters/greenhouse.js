/*
 * apply/adapters/greenhouse.js — Greenhouse job boards.
 *
 * Covers the current job-boards.greenhouse.io form (react-select comboboxes,
 * .field-wrapper text inputs, intl-tel-input phone). Field id = the control's
 * own id (first_name, email, school--0, question_13241398007, ...).
 * Comboboxes open through U.openCombo (pointer events on the control div).
 * The legacy boards.greenhouse.io form is not covered yet (see report).
 */
(function () {
  var cc = window.__ccApply;
  var U = cc.util;

  // Controls that are not form questions: the phone country search box,
  // reCAPTCHA plumbing, and label elements.
  var SKIP_ID = /search-input|g-recaptcha|-label$/;

  // Once a file is uploaded Greenhouse replaces the <input type=file> with a chip,
  // so the wrapper's id is cached on the wrapper (data-cc-field-id) and falls back
  // to the heading text.
  function fileId(w, inp) {
    if (inp && inp.id) { w.setAttribute('data-cc-field-id', inp.id); return inp.id; }
    if (w.getAttribute('data-cc-field-id')) return w.getAttribute('data-cc-field-id');
    var t = U.text(w).toLowerCase();
    if (/resume|cv/.test(t)) return 'resume';
    if (/cover letter/.test(t)) return 'cover_letter';
    return null;
  }

  function entries() {
    var out = [];
    var used = [];
    [].slice.call(document.querySelectorAll('.file-upload')).forEach(function (f) {
      var w = f.closest('.field-wrapper') || f.parentElement;
      if (used.indexOf(w) >= 0) return;
      var inp = w.querySelector('input[type=file]');
      var id = fileId(w, inp);
      if (!id) return;
      used.push(w);
      out.push({ id: id, container: w, control: inp || w, isFile: true });
    });
    [].slice.call(document.querySelectorAll('input[id], textarea[id], select[id]')).forEach(function (c) {
      if (SKIP_ID.test(c.id) || c.type === 'hidden' || c.type === 'file') return;
      var cont = c.closest('.field-wrapper, .select__container, fieldset') || c.parentElement;
      if (!cont || used.indexOf(cont) >= 0) return;
      used.push(cont);
      out.push({ id: c.id, container: cont, control: c });
    });
    return out;
  }

  function entryLabel(e) {
    if (e.isFile) return e.id === 'resume' ? 'Resume/CV' : (e.id === 'cover_letter' ? 'Cover Letter' : e.id);
    var lbl = U.labelFor(e.control) || '';
    return lbl.replace(/\s*\*\s*$/, '').trim();
  }

  function typeFor(e, classified) {
    if (e.isFile) return 'file';
    if (e.control.type === 'tel') return 'phone';
    if (classified === 'combobox') return 'combobox';
    return classified;
  }

  function isRequired(e) {
    if (e.isFile) return false;
    return !!(e.control.required || e.control.getAttribute('aria-required') === 'true');
  }

  var greenhouse = {
    match: function (loc) { return /(^|\.)greenhouse\.io$/.test(loc.hostname); },

    scan: async function () {
      var out = [];
      var list = entries();
      for (var i = 0; i < list.length; i++) {
        var e = list[i];
        var classified = e.isFile ? 'file' : U.classify(e.container);
        if (!classified) continue;
        var type = typeFor(e, classified);
        var options = await U.scanOptions(e.container, classified);
        var cur = U.readEntry(e.container, classified);
        out.push({
          id: e.id,
          label: entryLabel(e),
          type: type,
          required: isRequired(e),
          options: options || [],
          answer_key: null,
          status: null,
          value: (cur === '' || cur === null || cur === false) ? null : cur,
          draft: null,
          cited_ids: [],
          note: ''
        });
      }
      return out;
    },

    fill: async function (packet) {
      var out = { filled: [], skipped: [], errors: [] };
      var map = {};
      entries().forEach(function (e) { map[e.id] = e; });
      var fields = packet.fields || [];
      for (var i = 0; i < fields.length; i++) {
        var f = fields[i];
        var e = map[f.id];
        if (!e) { out.errors.push({ id: f.id, error: 'no entry with this id' }); continue; }
        var r = await U.fillEntry(e.container, f);
        if (r && r.skipped) out.skipped.push(f.id);
        else if (r && r.ok) out.filled.push(f.id);
        else out.errors.push({ id: f.id, error: (r && (r.error || 'not confirmed')) || 'failed', detail: r || null });
      }
      return out;
    },

    dump: function () {
      return entries().map(function (e) {
        var classified = e.isFile ? 'file' : U.classify(e.container);
        var type = typeFor(e, classified);
        return {
          id: e.id,
          label: entryLabel(e),
          type: type,
          required: isRequired(e),
          value: U.readEntry(e.container, type === 'phone' ? 'phone' : classified)
        };
      });
    }
  };

  cc.adapters.greenhouse = greenhouse;
})();
