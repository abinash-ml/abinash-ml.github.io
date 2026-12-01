(function () {
  "use strict";

  var THEME_KEY = "ab-theme";
  var root = document.documentElement;
  var prefersDark = window.matchMedia("(prefers-color-scheme: dark)");

  /* ------------------------------------------------------------------ */
  /* 1. Theme                                                           */
  /* ------------------------------------------------------------------ */

  function storedTheme() {
    try {
      var value = localStorage.getItem(THEME_KEY);
      return value === "light" || value === "dark" || value === "system" ? value : "system";
    } catch (error) {
      return "system";
    }
  }

  function applyTheme(preference) {
    var dark = preference === "dark" || (preference === "system" && prefersDark.matches);
    root.setAttribute("data-theme", dark ? "dark" : "light");
  }

  function saveTheme(preference) {
    try {
      localStorage.setItem(THEME_KEY, preference);
    } catch (error) {
      /* private mode: the theme still applies for this visit */
    }
  }

  var themeSwitch = document.querySelector("[data-theme-switch]");
  if (themeSwitch) {
    var themeToggle = themeSwitch.querySelector("[data-theme-toggle]");
    var themeMenu = themeSwitch.querySelector("[data-theme-menu]");
    var themeCurrent = themeSwitch.querySelector("[data-theme-current]");
    var themeChoices = Array.prototype.slice.call(
      themeSwitch.querySelectorAll("[data-theme-choice]")
    );
    var icons = {
      system: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4.5" width="18" height="12" rx="2"/><path d="M9 20h6M12 16.5V20"/></svg>',
      light: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M18.8 5.2l-1.4 1.4M6.6 17.4 5.2 18.8"/></svg>',
      dark: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5Z"/></svg>'
    };

    var markActive = function (preference) {
      themeChoices.forEach(function (button) {
        button.setAttribute("aria-checked", String(button.dataset.themeChoice === preference));
      });
      if (themeCurrent && icons[preference]) {
        themeCurrent.innerHTML = icons[preference];
      }
    };

    var closeMenu = function () {
      themeMenu.hidden = true;
      themeToggle.setAttribute("aria-expanded", "false");
    };

    var openMenu = function () {
      themeMenu.hidden = false;
      themeToggle.setAttribute("aria-expanded", "true");
      if (themeChoices[0]) themeChoices[0].focus();
    };

    themeSwitch.hidden = false;
    markActive(storedTheme());

    themeToggle.addEventListener("click", function (event) {
      event.stopPropagation();
      if (themeMenu.hidden) {
        openMenu();
      } else {
        closeMenu();
      }
    });

    themeChoices.forEach(function (button) {
      button.addEventListener("click", function () {
        var preference = button.dataset.themeChoice;
        applyTheme(preference);
        saveTheme(preference);
        markActive(preference);
        closeMenu();
        themeToggle.focus();
      });
    });

    document.addEventListener("click", function (event) {
      if (!themeMenu.hidden && !themeSwitch.contains(event.target)) closeMenu();
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && !themeMenu.hidden) {
        closeMenu();
        themeToggle.focus();
      }
    });

    /* Follow the operating system while the preference is "system". */
    var onSystemChange = function () {
      if (storedTheme() === "system") applyTheme("system");
    };
    if (prefersDark.addEventListener) {
      prefersDark.addEventListener("change", onSystemChange);
    } else if (prefersDark.addListener) {
      prefersDark.addListener(onSystemChange);
    }
  }

  /* ------------------------------------------------------------------ */
  /* 2. Mobile navigation                                               */
  /* ------------------------------------------------------------------ */

  var navToggle = document.querySelector("[data-nav-toggle]");
  var nav = document.getElementById("site-nav");
  if (navToggle && nav) {
    var iconMenu = navToggle.querySelector('[data-nav-icon="menu"]');
    var iconClose = navToggle.querySelector('[data-nav-icon="close"]');

    var setNav = function (open) {
      nav.classList.toggle("is-open", open);
      navToggle.setAttribute("aria-expanded", String(open));
      navToggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
      if (iconMenu) iconMenu.hidden = open;
      if (iconClose) iconClose.hidden = !open;
    };

    navToggle.addEventListener("click", function () {
      setNav(navToggle.getAttribute("aria-expanded") !== "true");
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && nav.classList.contains("is-open")) {
        setNav(false);
        navToggle.focus();
      }
    });

    document.addEventListener("click", function (event) {
      if (
        nav.classList.contains("is-open") &&
        !nav.contains(event.target) &&
        !navToggle.contains(event.target)
      ) {
        setNav(false);
      }
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth > 760) setNav(false);
    });
  }

  /* ------------------------------------------------------------------ */
  /* 3. Category filtering + search (home page only)                    */
  /* ------------------------------------------------------------------ */

  var grid = document.querySelector("[data-grid]");
  if (!grid) return;

  var cards = Array.prototype.slice.call(grid.querySelectorAll("[data-card]"));
  var pills = Array.prototype.slice.call(document.querySelectorAll("[data-filter]"));
  var searchInput = document.querySelector("[data-search]");
  var searchClear = document.querySelector("[data-search-clear]");
  var status = document.querySelector("[data-status]");
  var empty = document.querySelector("[data-empty]");
  var emptyTerm = document.querySelector("[data-empty-term]");
  var emptyReset = document.querySelector("[data-empty-reset]");
  var searchForm = document.querySelector("[data-search-form]");

  var labels = {};
  pills.forEach(function (pill) {
    labels[pill.dataset.filter] = pill.textContent.trim();
  });

  var state = { category: "all", query: "", tag: "" };

  function readUrl() {
    var params = new URLSearchParams(window.location.search);
    var category = (params.get("category") || "").toLowerCase();
    state.category = labels[category] ? category : "all";
    state.query = params.get("q") || "";
    state.tag = params.get("tag") || "";
    if (searchInput) searchInput.value = state.query;
  }

  function writeUrl() {
    var params = new URLSearchParams();
    if (state.category !== "all") params.set("category", state.category);
    if (state.query) params.set("q", state.query);
    if (state.tag) params.set("tag", state.tag);
    var search = params.toString();
    var url = window.location.pathname + (search ? "?" + search : "") + window.location.hash;
    try {
      window.history.replaceState(null, "", url);
    } catch (error) {
      /* file:// previews can refuse this; filtering still works */
    }
  }

  function matches(card) {
    if (state.category !== "all" && card.dataset.category !== state.category) return false;
    if (state.tag) {
      var tags = (card.dataset.tags || "").toLowerCase().split(/\s+/);
      if (tags.indexOf(state.tag.toLowerCase()) === -1) return false;
    }
    if (state.query) {
      var haystack = card.dataset.search || "";
      if (haystack.indexOf(state.query) === -1) return false;
    }
    return true;
  }

  function describe(count) {
    if (state.query && state.tag) {
      return count + " result" + (count === 1 ? "" : "s") + ' for "' + state.query + '" tagged #' + state.tag;
    }
    if (state.query) return count + " result" + (count === 1 ? "" : "s") + ' for "' + state.query + '"';
    if (state.tag) return count + " post" + (count === 1 ? "" : "s") + " tagged #" + state.tag;
    if (state.category !== "all") {
      return "Showing " + count + " " + (labels[state.category] || "") + " post" + (count === 1 ? "" : "s");
    }
    return "Showing all " + count + " post" + (count === 1 ? "" : "s");
  }

  function render() {
    var shown = 0;
    cards.forEach(function (card) {
      var visible = matches(card);
      card.hidden = !visible;
      if (visible) shown += 1;
    });

    pills.forEach(function (pill) {
      var active = pill.dataset.filter === state.category;
      pill.classList.toggle("is-active", active);
      pill.setAttribute("aria-pressed", String(active));
    });

    if (status) status.textContent = describe(shown);

    if (empty) {
      empty.hidden = shown !== 0;
      if (emptyTerm && shown === 0) {
        var parts = [];
        if (state.query) parts.push('"' + state.query + '"');
        if (state.tag) parts.push("#" + state.tag);
        if (state.category !== "all") parts.push(labels[state.category] || state.category);
        emptyTerm.textContent = parts.join(" ");
      }
    }

    if (searchClear) searchClear.hidden = !state.query;
  }

  pills.forEach(function (pill) {
    pill.addEventListener("click", function () {
      state.category = pill.dataset.filter;
      state.tag = "";
      writeUrl();
      render();
    });
  });

  if (searchForm) {
    searchForm.addEventListener("submit", function (event) {
      event.preventDefault();
    });
  }

  if (searchInput) {
    var timer = null;
    searchInput.addEventListener("input", function () {
      window.clearTimeout(timer);
      timer = window.setTimeout(function () {
        state.query = searchInput.value.trim().toLowerCase();
        state.tag = "";
        writeUrl();
        render();
      }, 60);
    });
  }

  if (searchClear) {
    searchClear.addEventListener("click", function () {
      if (searchInput) {
        searchInput.value = "";
        searchInput.focus();
      }
      state.query = "";
      writeUrl();
      render();
    });
  }

  if (emptyReset) {
    emptyReset.addEventListener("click", function () {
      state.category = "all";
      state.query = "";
      state.tag = "";
      if (searchInput) searchInput.value = "";
      writeUrl();
      render();
    });
  }

  readUrl();
  render();
})();
