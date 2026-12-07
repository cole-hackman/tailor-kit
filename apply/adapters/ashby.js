/*
 * apply/adapters/ashby.js — Ashby application forms (jobs.ashbyhq.com).
 *
 * Field id = the entry's data-field-path (Ashby's own field path), else the
 * label's for= value, else the first control's id/name.
 * Yes/No questions are untyped button pairs outside any form. U.clickable
 * allows exactly that shape (see common.js), and nothing else untyped.
 */
(function () {
  var cc = window.__ccApply;
  var U = cc.util;

  function entries() {
    var els = [].slice.call(document.querySelectorAll('[class*="_fieldEntry_"], [class*="ashby-application-form-field-entry"], [data-field-path]'));
    return U.outermost(els);
  }

  function entryId(c) {
    var p = c.getAttribute('data-field-path');
    if (p) return p;
    var lbl = c.querySelector('label[for]');
    if (lbl && lbl.htmlFor) return lbl.htmlFor;
    var ctl = c.querySelector('input, textarea, select, [data-option]');
    return (ctl && (ctl.id || ctl.name)) || '';
  }

  function entryLabel(c) {
    var lbl = c.querySelector('label');
    return lbl ? U.text(lbl) : U.labelFor(c.querySelector('input, textarea') || c);
  }

  function typeFor(c, id, label, classified) {
    if (classified === 'combobox' && (id === '_systemfield_location' || /^current location/i.test(label))) return 'location';
    return classified;
  }

  // Map of id -> entry, with the same uniqueness rule scan() and dump() use.
  function entryMap() {
    var seen = {};
    var map = {};
    entries().forEach(function (c) {
      if (!U.classify(c)) return;
      var id = U.uniqueId(entryId(c), seen);
      map[id] = c;
    });
    return map;
  }

  var ashby = {
    match: function (loc) { return /jobs\.ashbyhq\.com$/.test(loc.hostname); },

    scan: async function () {
      var seen = {};
      var out = [];
      var list = entries();
      for (var i = 0; i < list.length; i++) {
        var c = list[i];
        var classified = U.classify(c);
        if (!classified) continue;
        var base = entryId(c);
        var id = U.uniqueId(base, seen);
        var label = entryLabel(c);
        var type = typeFor(c, base, label, classified);
        var options = await U.scanOptions(c, classified);
        var cur = U.readEntry(c, classified);
        out.push({
          id: id,
          label: label,
          type: type === 'text' ? 'text' : type,
          required: U.isRequired(c),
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
      var map = entryMap();
      var fields = packet.fields || [];
      for (var i = 0; i < fields.length; i++) {
        var f = fields[i];
        var c = map[f.id];
        if (!c) { out.errors.push({ id: f.id, error: 'no entry with this id' }); continue; }
        var r = await U.fillEntry(c, f);
        if (r && r.skipped) out.skipped.push(f.id);
        else if (r && r.ok) out.filled.push(f.id);
        else out.errors.push({ id: f.id, error: (r && (r.error || 'not confirmed')) || 'failed', detail: r || null });
      }
      return out;
    },

    dump: function () {
      var seen = {};
      var out = [];
      entries().forEach(function (c) {
        var classified = U.classify(c);
        if (!classified) return;
        var base = entryId(c);
        var id = U.uniqueId(base, seen);
        var label = entryLabel(c);
        out.push({
          id: id,
          label: label,
          type: typeFor(c, base, label, classified),
          required: U.isRequired(c),
          value: U.readEntry(c, classified)
        });
      });
      return out;
    }
  };

  cc.adapters.ashby = ashby;
})();
