/*
 * apply/adapters/interlock.js
 *
 * Kept apart from common.js because it has to name the submit methods in order
 * to replace them, which the fill-code gate in scripts/build-adapter.py refuses.
 * build-adapter gates this file separately: it may only replace those methods,
 * never call them.
 */
(function () {
  var cc = window.__ccApply;
  // ---- submit interlock -----------------------------------------------------
  // A control's own handler can submit a form even though no helper here clicks
  // Submit. While armed, submit events are cancelled and submit() and
  // requestSubmit() refuse, so filling can't send an application by accident.
  // run() arms it. Only /fill Step 6, after the candidate's message, calls disarm().
  var interlock = { armed: false, blocked: [], restore: null };
  function refuse(what) {
    interlock.blocked.push({ what: what, at: Date.now() });
  }
  function onSubmit(e) {
    if (!interlock.armed) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    refuse('submit event');
  }
  cc.arm = function () {
    if (interlock.armed) return;
    var proto = HTMLFormElement.prototype;
    var realSubmit = proto.submit, realRequest = proto.requestSubmit;
    proto.submit = function () { refuse('form submit method'); };
    proto.requestSubmit = function () { refuse('form requestSubmit method'); };
    document.addEventListener('submit', onSubmit, true);
    interlock.armed = true;
    interlock.restore = function () {
      proto.submit = realSubmit;
      proto.requestSubmit = realRequest;
      document.removeEventListener('submit', onSubmit, true);
    };
  };
  cc.disarm = function () {
    if (!interlock.armed) return;
    interlock.restore();
    interlock.armed = false;
  };
  cc.interlock = function () {
    return { armed: interlock.armed, blocked: interlock.blocked.slice() };
  };
})();
