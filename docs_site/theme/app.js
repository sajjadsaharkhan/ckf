(function () {
  "use strict";

  var root = document.documentElement;
  var THEME_KEY = "ckf-theme";

  function applyStoredTheme() {
    var stored = localStorage.getItem(THEME_KEY);
    if (stored === "light" || stored === "dark") {
      root.setAttribute("data-theme", stored);
    }
    updateToggleLabel();
  }

  function currentTheme() {
    var stored = localStorage.getItem(THEME_KEY);
    if (stored) return stored;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function updateToggleLabel() {
    var label = document.querySelector("[data-theme-label]");
    if (!label) return;
    label.textContent = currentTheme() === "dark" ? "Dark mode" : "Light mode";
  }

  function toggleTheme() {
    var next = currentTheme() === "dark" ? "light" : "dark";
    localStorage.setItem(THEME_KEY, next);
    root.setAttribute("data-theme", next);
    updateToggleLabel();
  }

  applyStoredTheme();

  document.addEventListener("DOMContentLoaded", function () {
    var toggle = document.querySelector("[data-theme-toggle]");
    if (toggle) toggle.addEventListener("click", toggleTheme);

    var menuBtn = document.querySelector("[data-menu-toggle]");
    if (menuBtn) {
      menuBtn.addEventListener("click", function () {
        document.body.classList.toggle("nav-open");
      });
    }
    document.addEventListener("click", function (e) {
      if (document.body.classList.contains("nav-open") &&
          !e.target.closest(".sidebar") && !e.target.closest("[data-menu-toggle]")) {
        document.body.classList.remove("nav-open");
      }
    });

    // Copy-to-clipboard on every code block.
    document.querySelectorAll("pre > code").forEach(function (code) {
      var pre = code.parentElement;
      if (pre.closest(".mermaid")) return;
      var btn = document.createElement("button");
      btn.className = "copy-btn";
      btn.type = "button";
      btn.textContent = "Copy";
      btn.addEventListener("click", function () {
        navigator.clipboard.writeText(code.textContent).then(function () {
          btn.textContent = "Copied";
          setTimeout(function () { btn.textContent = "Copy"; }, 1200);
        });
      });
      pre.appendChild(btn);
    });

    // Mermaid diagrams, loaded lazily only if the page has any.
    if (document.querySelector(".mermaid")) {
      var s = document.createElement("script");
      s.src = "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js";
      s.onload = function () {
        window.mermaid.initialize({
          startOnLoad: true,
          theme: currentTheme() === "dark" ? "dark" : "default",
        });
      };
      document.head.appendChild(s);
    }

    // Minimal client-side search.
    var box = document.querySelector("[data-search-box]");
    var results = document.querySelector("[data-search-results]");
    if (box && results && window.CKF_SEARCH_INDEX_URL) {
      var index = null;
      fetch(window.CKF_SEARCH_INDEX_URL).then(function (r) { return r.json(); }).then(function (data) {
        index = data;
      }).catch(function () { /* search stays inert if the index can't load */ });

      box.addEventListener("input", function () {
        var q = box.value.trim().toLowerCase();
        results.innerHTML = "";
        if (!q || !index) return;
        var matches = index.filter(function (p) {
          return p.title.toLowerCase().indexOf(q) !== -1 || p.excerpt.toLowerCase().indexOf(q) !== -1;
        }).slice(0, 8);
        if (!matches.length) {
          var empty = document.createElement("div");
          empty.className = "search-empty";
          empty.textContent = "No matches";
          results.appendChild(empty);
          return;
        }
        matches.forEach(function (p) {
          var a = document.createElement("a");
          a.href = p.url;
          a.innerHTML = p.title + '<span class="excerpt">' + p.excerpt + "</span>";
          results.appendChild(a);
        });
      });
    }
  });
})();
