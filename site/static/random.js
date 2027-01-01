/*
ScriptName: random.js | Author: David | CreatedDate: 12/31/2026 | LastModified: 12/31/2026 | Version: 1.0
Description: The Random button under each post opens another post page. The list comes from pages.js, which the
             build writes. Sends nothing anywhere. Without it the button goes to the home page.
Tags: ticket-closed, static-site | Requires: a modern browser | RemoteExecution: No | GUIIntegration: No
*/
/*
[SYNAPSE]
{"ScriptName":"random.js",
 "Category":"Web",
 "Inputs":["window.TC_PAGES"],
 "Outputs":["navigation to a post page"],
 "Async":false,
 "Parallel":false,
 "PSVersion":"n/a (JavaScript)",
 "GUIReady":false}
[/SYNAPSE]
*/
(function () {
  "use strict";
  document.addEventListener("click", function (e) {
    var button = e.target.closest && e.target.closest("[data-random]");
    if (!button) return;
    var here = location.pathname.replace(/^\//, "");
    var pool = (window.TC_PAGES || []).filter(function (page) { return page !== here; });
    if (!pool.length) return;  // the link's own address (home) still works
    e.preventDefault();
    location.href = "/" + pool[Math.floor(Math.random() * pool.length)];
  });
})();
