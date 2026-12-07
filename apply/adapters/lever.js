/*
 * apply/adapters/lever.js — Lever hosted application forms (jobs.lever.co/<board>/<id>/apply).
 *
 * Field id = the control's name attribute (name, email, phone, urls[LinkedIn],
 * cards[<uuid>][field0], comments, resume). Each question sits in an li.
 * Location is a typeahead whose suggestions are .dropdown-location elements. It only
 * responds to key events, so it is typed one character at a time (U.typeMode = keys).
 * Lever forms carry an hCaptcha element. Nothing here submits, so it never runs.
 */
(function () {
  var cc = window.__ccApply;
  var U = cc.util;

  U.optionSelector = '.dropdown-location, [role=option]';
  U.typeMode = 'keys';

  var CONTROL_TYPES = ['text', 'email', 'tel', 'url', 'number', 'date', 'file', 'checkbox', 'radio',
    'textarea', 'select-one', 'select-multiple'];

  // The question wrapper: li.application-question, or div.application-additional for the
  // free-text box. Radio and checkbox options are themselves li elements, so the nearest li
  // is not enough.
  function containerOf(c) {
    var el = c;
    for (var i = 0; el && i < 8; i++) {
      if (el.matches && el.matches('li.application-question, .application-additional, .application-question')) return el;
      el = el.parentElement;
    }
    el = c;
    for (var j = 0; el && j < 8; j++) {
      if (el.querySelector && el.querySelector('.application-label')) return el;
      el = el.parentElement;
    }
    return c.parentElement;
  }

  function entries() {
    var out = [];
    var seen = {};
    [].slice.call(document.querySelectorAll('input[name], select[name], textarea[name]')).forEach(function (c) {
      if (CONTROL_TYPES.indexOf(c.type) < 0 || seen[c.name]) return;
      seen[c.name] = true;
      out.push({ id: c.name, container: containerOf(c), control: c });
    });
    return out;
  }

  function entryLabel(e) {
    var lbl = e.container.querySelector('.application-label');
    var t = lbl ? U.text(lbl) : U.labelFor(e.control);
    return String(t).replace(/\s*\*\s*$/, '').replace(/\u2731/g, '').trim();
  }

  function typeFor(e, classified) {
    if (e.id === 'location') return 'location';
    if (e.id === 'phone') return 'phone';
    if (classified === 'file') return 'file';
    return classified;
  }

  function isRequired(e) {
    return !!(e.container.querySelector('.application-label .required') || e.control.required);
  }

  var lever = {
    match: function (loc) { return /(^|\.)lever\.co$/.test(loc.hostname); },

    scan: async function () {
      var out = [];
      var list = entries();
      for (var i = 0; i < list.length; i++) {
        var e = list[i];
        var classified = U.classify(e.container);
        if (!classified) continue;
        var type = typeFor(e, classified);
        var options = await U.scanOptions(e.container, classified);
        var cur = U.readEntry(e.container, type === 'location' || type === 'phone' || type === 'email' ? 'text' : classified);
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
        if (!e) { out.errors.push({ id: f.id, error: 'no entry with this name' }); continue; }
        var r = await U.fillEntry(e.container, f);
        if (r && r.skipped) out.skipped.push(f.id);
        else if (r && r.ok) out.filled.push(f.id);
        else out.errors.push({ id: f.id, error: (r && (r.error || 'not confirmed')) || 'failed', detail: r || null });
      }
      return out;
    },

    dump: function () {
      return entries().map(function (e) {
        var classified = U.classify(e.container);
        var type = typeFor(e, classified);
        var readType = (type === 'location' || type === 'phone' || type === 'email' || type === 'url') ? 'text' : classified;
        return {
          id: e.id,
          label: entryLabel(e),
          type: type,
          required: isRequired(e),
          value: U.readEntry(e.container, readType)
        };
      });
    }
  };

  cc.adapters.lever = lever;
})();
