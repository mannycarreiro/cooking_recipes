/* Cross-page View Transitions (loaded in <head>, render-blocking).
   Home → recipe: the tapped card's colour block morphs into the recipe's
   category chip (or photo) and its title flies into the page heading.
   Recipe → home reverses it into the same card. Browsers without
   cross-document View Transitions simply navigate. */
(function () {
  "use strict";
  if (!("onpagereveal" in window)) return;

  var KEY = "recipes.vt";
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  var root = document.documentElement;

  function path(url) {
    try {
      return decodeURIComponent(new URL(url, location.href).pathname).replace(/index\.html$/, "");
    } catch (e) { return ""; }
  }
  function homePath() {
    var logo = document.querySelector(".md-header .md-logo");
    return logo ? path(logo.href) : "/";
  }
  function onScreen(el) {
    var r = el.getBoundingClientRect();
    return r.bottom > 0 && r.top < window.innerHeight && r.width > 0;
  }

  // Shared-element pairs: [element, transition name]
  function cardParts(card) {
    return [
      [card.querySelector(".card__media"), card.querySelector("img") ? "recipe-photo" : "recipe-media"],
      [card.querySelector(".card__title"), "recipe-title"]
    ];
  }
  function recipeParts() {
    var photo = document.querySelector(".md-content__inner h1 + p > img:only-child, .md-content__inner h1 + img");
    return [
      [photo || document.querySelector(".recipe-eyebrow"), photo ? "recipe-photo" : "recipe-media"],
      [document.querySelector(".md-content__inner h1"), "recipe-title"]
    ];
  }
  function tag(parts) {
    parts.forEach(function (p) { if (p[0]) p[0].style.viewTransitionName = p[1]; });
    return function () {
      parts.forEach(function (p) { if (p[0]) p[0].style.viewTransitionName = ""; });
    };
  }
  function findCard(recipePath) {
    var cards = document.querySelectorAll("a.card");
    var fallback = null;
    for (var i = 0; i < cards.length; i++) {
      if (path(cards[i].href) !== recipePath || cards[i].closest("[hidden]")) continue;
      if (onScreen(cards[i])) return cards[i];
      fallback = fallback || cards[i];
    }
    return fallback;
  }
  function setDirection(dir) {
    root.classList.remove("vt-forward", "vt-back");
    if (dir) root.classList.add("vt-" + dir);
  }

  // Remember which card was tapped (pageswap may not say where we're going).
  var tapped = null;
  document.addEventListener("click", function (e) {
    var card = e.target.closest && e.target.closest("a.card");
    tapped = card || null;
  }, true);

  // Leaving a page
  window.addEventListener("pageswap", function (e) {
    if (!e.viewTransition) return;
    var to = e.activation && e.activation.entry ? path(e.activation.entry.url) : null;
    var here = path(location.href);
    var isHome = here === homePath();
    var untag = function () {};
    var dir = null;

    if (!reduced.matches) {
      if (isHome && (tapped || to)) {
        var card = tapped || findCard(to);
        if (card) { untag = tag(cardParts(card)); dir = "forward"; }
      } else if (!isHome && document.querySelector(".recipe-top") && (to === null || to === homePath())) {
        untag = tag(recipeParts());
        dir = "back";
      }
    }
    setDirection(dir);
    try { sessionStorage.setItem(KEY, JSON.stringify({ from: here, dir: dir })); } catch (err) {}
    // The page may be restored from the back/forward cache: clean up.
    e.viewTransition.finished.finally(function () { untag(); setDirection(null); tapped = null; });
  });

  // Arriving on a page
  window.addEventListener("pagereveal", function (e) {
    var info = null;
    try { info = JSON.parse(sessionStorage.getItem(KEY) || "null"); sessionStorage.removeItem(KEY); } catch (err) {}
    if (!e.viewTransition) return;
    root.classList.add("vt-arrived"); // skip the homepage entrance animation
    if (!info || !info.dir || reduced.matches) return;

    var here = path(location.href);
    var untag = function () {};
    if (info.dir === "forward" && document.querySelector(".recipe-top")) {
      untag = tag(recipeParts());
    } else if (info.dir === "back" && here === homePath()) {
      var card = findCard(info.from);
      if (card) untag = tag(cardParts(card));
    }
    setDirection(info.dir);
    e.viewTransition.finished.finally(function () { untag(); setDirection(null); });
  });
})();
