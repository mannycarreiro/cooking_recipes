/* Receitas: homepage category filter + recipe-page cooking helpers.
   Feedback is on press (CSS :active); state lives in ARIA attributes. */
(function () {
  "use strict";

  /* ---------- Language: PT / EN labels ---------- */
  // Text in templates is rendered in both languages (CSS shows one); these
  // are attributes Material renders once, so they are swapped here.
  var STRINGS = {
    pt: { search: "Procurar", palette: ["Seguir o sistema", "Modo claro", "Modo escuro"] },
    en: { search: "Search", palette: ["Follow system", "Light mode", "Dark mode"] }
  };
  // Site names come from the header (mkdocs.yml extra.site_names); the logo's
  // title holds config.site_name, which Material uses in <title>.
  function siteNames() {
    var topic = document.querySelector(".md-header__topic");
    var logo = document.querySelector(".md-header .md-logo");
    var get = function (sel) { var el = topic && topic.querySelector(sel); return el ? el.textContent.trim() : ""; };
    return { pt: get(".l-pt"), en: get(".l-en"), config: logo ? logo.title : "" };
  }

  function currentLang() {
    return document.documentElement.getAttribute("data-lang") === "en" ? "en" : "pt";
  }

  function applyLang(lang) {
    var root = document.documentElement;
    root.setAttribute("data-lang", lang);
    root.lang = lang;
    var t = STRINGS[lang];

    document.querySelectorAll("[data-set-lang]").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.dataset.setLang === lang));
    });
    // Header search: Zensical's button and its dialog wrapper, plus the
    // header icon button (mobile), which Zensical labels in the theme language.
    var button = document.querySelector(".md-search__button");
    if (button) button.textContent = t.search;
    document.querySelectorAll('.md-search, [data-md-component="search-toggle"]').forEach(function (el) {
      el.setAttribute("aria-label", t.search);
    });
    document.querySelectorAll('[data-md-component="search-toggle"] .md-visually-hidden').forEach(function (el) {
      el.textContent = t.search;
    });
    document.querySelectorAll('.md-header__option label[for^="__palette_"]').forEach(function (label) {
      // label "for" points at the *next* option; its own option is the previous index
      var input = label.previousElementSibling;
      var i = input ? Number(input.id.replace("__palette_", "")) : -1;
      if (t.palette[i]) label.title = t.palette[i];
    });
    document.querySelectorAll('.md-header__option input[name="__palette"]').forEach(function (opt) {
      var i = Number(opt.id.replace("__palette_", ""));
      if (t.palette[i] && opt.hasAttribute("aria-label")) opt.setAttribute("aria-label", t.palette[i]);
    });
    var names = siteNames();
    [names.config, names[lang === "en" ? "pt" : "en"]].forEach(function (name) {
      if (name && names[lang]) document.title = document.title.replace(name, names[lang]);
    });
  }

  function initLang() {
    applyLang(currentLang());
    document.querySelectorAll("[data-set-lang]").forEach(function (button) {
      button.addEventListener("click", function () {
        var lang = button.dataset.setLang;
        try { localStorage.setItem("recipes.lang", lang); } catch (e) {}
        applyLang(lang);
      });
    });
  }

  /* ---------- Homepage: category chips ---------- */
  var reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function initFilter() {
    var nav = document.querySelector(".chips");
    var chips = Array.prototype.slice.call(document.querySelectorAll(".chip[data-filter]"));
    var shelves = Array.prototype.slice.call(document.querySelectorAll(".shelf[data-category]"));
    var indicator = document.querySelector(".chips__indicator");
    if (!chips.length) return;

    // The dark "selected" pill is one element that slides between chips.
    function moveIndicator() {
      var chip = nav.querySelector('.chip[aria-pressed="true"]');
      if (!indicator || !chip) return;
      indicator.style.width = chip.offsetWidth + "px";
      indicator.style.height = chip.offsetHeight + "px";
      indicator.style.transform = "translate(" + chip.offsetLeft + "px," + chip.offsetTop + "px)";
    }

    function update(slug) {
      chips.forEach(function (c) {
        c.setAttribute("aria-pressed", String(c.dataset.filter === slug));
      });
      shelves.forEach(function (s) {
        s.hidden = !(slug === "all" || s.dataset.category === slug);
      });
      moveIndicator();
    }

    // Cards that stay glide to their new place; others shrink away or pop in.
    function apply(slug, animate) {
      var known = chips.some(function (c) { return c.dataset.filter === slug; });
      if (!known) slug = "all";
      if (!animate || reducedMotion.matches || !document.startViewTransition) {
        update(slug);
        return;
      }
      var named = Array.prototype.slice.call(document.querySelectorAll(".card, .shelf__title"));
      named.forEach(function (el, i) { el.style.viewTransitionName = "f" + i; });
      document.documentElement.classList.add("vt-filter");
      var t = document.startViewTransition(function () { update(slug); });
      t.finished.finally(function () {
        named.forEach(function (el) { el.style.viewTransitionName = ""; });
        document.documentElement.classList.remove("vt-filter");
      });
    }

    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        var slug = chip.dataset.filter;
        apply(slug, true);
        history.replaceState(null, "", slug === "all" ? location.pathname + location.search : "#" + slug);
        chip.scrollIntoView({ block: "nearest", inline: "nearest", behavior: reducedMotion.matches ? "auto" : "smooth" });
      });
    });
    window.addEventListener("hashchange", function () {
      apply(decodeURIComponent(location.hash.slice(1)) || "all", true);
    });

    apply(decodeURIComponent(location.hash.slice(1)) || "all", false);
    if (indicator) {
      nav.classList.add("has-indicator");
      // Language switches and resizes change chip widths.
      if ("ResizeObserver" in window) new ResizeObserver(moveIndicator).observe(nav);
      new MutationObserver(moveIndicator).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
      requestAnimationFrame(function () { nav.classList.add("is-ready"); });
    }
  }

  /* ---------- Recipe page: ingredients & steps ---------- */
  var INGREDIENTS = /^(ingredientes|ingredients)\b/i;
  var STEPS = /^(prepara[cç][aã]o|preparation|modo de prepara)/i;

  // Main section headings in both languages; CSS shows the active one.
  var SECTIONS = {
    ingredients: ["Ingredientes", "Ingredients"],
    steps: ["Preparação", "Preparation"]
  };
  var SECTION_WORD = /^\s*(Ingredientes|Ingredients|Preparação|Preparation)(?![\wÀ-ÿ])/i;

  // "Ingredientes …" → <span lang=pt>Ingredientes</span><span lang=en>Ingredients</span> …
  function translateHeading(h2) {
    var node = h2.firstChild;
    var match = node && node.nodeType === 3 && SECTION_WORD.exec(node.nodeValue);
    if (!match) return;
    var key = /^ingredient/i.test(match[1]) ? "ingredients" : "steps";
    h2.setAttribute("data-section", key);
    var label = document.createElement("span");
    label.innerHTML = '<span class="l-pt" lang="pt"></span> <span class="l-en" lang="en"></span>';
    label.firstChild.textContent = SECTIONS[key][0];
    label.lastChild.textContent = SECTIONS[key][1];
    node.nodeValue = node.nodeValue.slice(match[0].length);
    while (label.firstChild) h2.insertBefore(label.firstChild, node);
  }

  // Walk the article: lists under an "Ingredientes" h2 become checklists,
  // lists from "Preparação" onward (until the next ingredients h2) become steps.
  function classifyLists(article) {
    var mode = null;
    Array.prototype.forEach.call(article.children, function (el) {
      if (el.tagName === "H2") {
        translateHeading(el);
        var text = el.textContent.trim();
        var section = el.getAttribute("data-section");
        if (section === "ingredients" || (!section && INGREDIENTS.test(text))) mode = "ingredients";
        else if (section === "steps" || (!section && STEPS.test(text))) mode = "steps";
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
      // Wrap the text (for the drawn strike-through) and add a drawable tick.
      var text = document.createElement("span");
      text.className = "ing-text";
      while (li.firstChild) text.appendChild(li.firstChild);
      li.appendChild(text);
      li.insertAdjacentHTML("afterbegin",
        '<span class="tick" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M6 12.5l4 4L18 8"/></svg></span>');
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
    initBackLink();
  }

  // "All recipes" goes back in history when we came from the homepage, so
  // its scroll position and filter are restored (and the card morph lands).
  function initBackLink() {
    var back = document.querySelector(".recipe-back");
    if (!back || !document.referrer) return;
    var home, ref;
    try { home = new URL(back.href); ref = new URL(document.referrer); } catch (e) { return; }
    if (ref.origin !== home.origin || ref.pathname !== home.pathname || history.length < 2) return;
    back.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
      e.preventDefault();
      history.back();
    });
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

  function init() { initLang(); initFilter(); initRecipe(); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
