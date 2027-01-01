/*
ScriptName: track.js | Author: David | CreatedDate: 12/31/2026 | LastModified: 12/31/2026 | Version: 1.1
Description: Count episode plays, Submit taps and story sends as Umami events. Sends no story text or names.
             share.js also counts Share presses through window.tcCount.
             Does nothing when Umami is absent (preview, ad blocker).
Tags: ticket-closed, static-site, umami | Requires: a modern browser | RemoteExecution: No | GUIIntegration: No
*/
(function () {
  "use strict";
  function count(name, data) {
    try {
      if (window.umami && window.umami.track) window.umami.track(name, data);
    } catch (err) { /* counting must never break the page */ }
  }
  window.tcCount = count;
  // Capture phase: runs even if a page script later swaps the clicked element.
  document.addEventListener("click", function (e) {
    var link = e.target.closest && e.target.closest('a[href$="submit/"]');
    if (!link || location.pathname === "/submit/") return;
    count("submit-tap", { from: link.closest("nav") ? "menu" : link.closest("footer") ? "footer" : "button" });
  }, true);
  document.addEventListener("submit", function (e) {
    if (String(e.target.action).indexOf("https://submit.jotform.com/") === 0) count("story-send");
  }, true);
})();
