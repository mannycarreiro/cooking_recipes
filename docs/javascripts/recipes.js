/* Receitas: homepage category filter + recipe-page cooking helpers.
   Feedback is on press (CSS :active); state lives in ARIA attributes. */
(function () {
  "use strict";

  /* ---------- Homepage: category chips ---------- */
  function initFilter() {
    var chips = Array.prototype.slice.call(document.querySelectorAll(".chip[data-filter]"));
    var shelves = Array.prototype.slice.call(document.querySelectorAll(".shelf[data-category]"));
    if (!chips.length) return;

    function apply(slug, push) {
      var known = chips.some(function (c) { return c.dataset.filter === slug; });
      if (!known) slug = "all";
      chips.forEach(function (c) {
        c.setAttribute("aria-pressed", String(c.dataset.filter === slug));
      });
      shelves.forEach(function (s) {
        var show = slug === "all" || s.dataset.category === slug;
        var wasHidden = s.hidden;
        s.hidden = !show;
        s.classList.remove("is-entering");
        if (show && wasHidden) {
          void s.offsetWidth; // restart the entrance animation
          s.classList.add("is-entering");
        }
      });
      if (push) {
        var url = slug === "all" ? location.pathname + location.search : "#" + slug;
        history.replaceState(null, "", url);
      }
    }

    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        apply(chip.dataset.filter, true);
        chip.scrollIntoView({ block: "nearest", inline: "nearest" });
      });
    });
    apply(decodeURIComponent(location.hash.slice(1)) || "all", false);
    window.addEventListener("hashchange", function () {
      apply(decodeURIComponent(location.hash.slice(1)) || "all", false);
    });
  }

  /* ---------- Recipe page: ingredients & steps ---------- */
  var INGREDIENTS = /^(ingredientes|ingredients)\b/i;
  var STEPS = /^(prepara[cç][aã]o|preparation|modo de prepara)/i;

  // Walk the article: lists under an "Ingredientes" h2 become checklists,
  // lists from "Preparação" onward (until the next ingredients h2) become steps.
  function classifyLists(article) {
    var mode = null;
    Array.prototype.forEach.call(article.children, function (el) {
      if (el.tagName === "H2") {
        var text = el.textContent.trim();
        if (INGREDIENTS.test(text)) mode = "ingredients";
        else if (STEPS.test(text)) mode = "steps";
        else if (mode !== "steps") mode = null;
        return;
      }
      if (mode && (el.tagName === "UL" || el.tagName === "OL")) {
        el.classList.add(mode === "ingredients" ? "recipe-ingredients" : "recipe-steps");
      }
    });
  }

  function makeToggleable(li, onToggle) {
    li.tabIndex = 0;
    li.addEventListener("click", function (e) {
      if (e.target.closest("a")) return; // let links inside items work
      onToggle(li);
    });
    li.addEventListener("keydown", function (e) {
      if (e.key === " " || e.key === "Enter") { e.preventDefault(); onToggle(li); }
    });
  }

  function initRecipe() {
    var article = document.querySelector(".md-content__inner");
    if (!article || !document.querySelector(".recipe-top")) return;
    classifyLists(article);

    article.querySelectorAll(".recipe-ingredients > li").forEach(function (li) {
      li.setAttribute("role", "checkbox");
      li.setAttribute("aria-checked", "false");
      makeToggleable(li, function (item) {
        item.setAttribute("aria-checked", String(item.getAttribute("aria-checked") !== "true"));
      });
    });

    var steps = article.querySelectorAll(".recipe-steps > li");
    steps.forEach(function (li) {
      makeToggleable(li, function (item) {
        var isCurrent = item.getAttribute("aria-current") === "step";
        steps.forEach(function (s) { s.removeAttribute("aria-current"); });
        if (!isCurrent) item.setAttribute("aria-current", "step");
      });
    });

    initWakeLock();
  }

  /* ---------- Keep screen on while cooking ---------- */
  function initWakeLock() {
    var button = document.querySelector(".wake-toggle");
    if (!button || !("wakeLock" in navigator)) return;
    var lock = null;
    var wanted = false;

    function render() { button.setAttribute("aria-pressed", String(wanted && !!lock)); }

    function acquire() {
      return navigator.wakeLock.request("screen").then(function (l) {
        lock = l;
        lock.addEventListener("release", function () { lock = null; render(); });
        render();
      }).catch(function () { wanted = false; lock = null; render(); });
    }

    button.hidden = false;
    button.addEventListener("click", function () {
      wanted = !wanted;
      if (wanted) acquire();
      else if (lock) lock.release();
      render();
    });
    // The browser drops the lock when the tab is hidden; take it back on return.
    document.addEventListener("visibilitychange", function () {
      if (wanted && !lock && document.visibilityState === "visible") acquire();
    });
  }

  function init() { initFilter(); initRecipe(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
