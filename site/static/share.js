/*
ScriptName: share.js | Author: David | CreatedDate: 12/31/2026 | LastModified: 12/31/2026 | Version: 1.0
Description: Share button on posts. Opens the device's share sheet where the browser has one, otherwise copies
             the link; if copying is blocked, shows the link selected. Counts a "share" Umami event
             (post title and sheet/copy only) through track.js.
Tags: ticket-closed, static-site, share | Requires: a modern browser | RemoteExecution: No | GUIIntegration: No
*/
(function () {
  "use strict";
  function say(button, text) {
    button.textContent = text;
    window.clearTimeout(button.tcTimer);
    button.tcTimer = window.setTimeout(function () { button.textContent = "Share"; }, 2500);
  }
  function show(button, url) {
    var field = button.tcField;
    if (!field) {
      field = button.tcField = document.createElement("input");
      field.className = "sharelink";
      field.readOnly = true;
      field.value = url;
      field.setAttribute("aria-label", "Link to copy");
      button.parentNode.appendChild(field);
    }
    field.focus();
    field.select();
  }
  // Capture phase, and stop here: a Share press inside a video card must not start the video.
  document.addEventListener("click", function (e) {
    var button = e.target.closest && e.target.closest("[data-share]");
    if (!button) return;
    e.preventDefault();
    e.stopPropagation();
    var url = new URL(button.getAttribute("data-share"), location.href).href;
    var title = button.getAttribute("data-title") || document.title;
    function count(how) {
      if (window.tcCount) window.tcCount("share", { title: title, how: how });
    }
    function copy() {
      var manual = function () { show(button, url); };
      if (!navigator.clipboard || !navigator.clipboard.writeText) { manual(); return; }
      navigator.clipboard.writeText(url).then(function () { say(button, "Link copied"); count("copy"); }, manual);
    }
    if (!navigator.share) { copy(); return; }
    navigator.share({ title: title, url: url }).then(function () { count("sheet"); }, function (error) {
      if (!error || error.name !== "AbortError") copy();  // closing the sheet is not a failure
    });
  }, true);
})();
