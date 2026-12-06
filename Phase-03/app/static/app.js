// Small progressive enhancements; every page still works without JavaScript.
(function () {
  // mobile menu
  var nav = document.querySelector(".nav"), toggle = document.querySelector(".nav-toggle");
  if (nav && toggle) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // catalog filters start open on wide screens and collapsed on phones
  var filters = document.querySelector("details.filters");
  if (filters && window.matchMedia("(min-width: 961px)").matches) filters.open = true;

  // selects that apply as soon as they change (e.g. sort order)
  document.querySelectorAll("select[data-autosubmit]").forEach(function (el) {
    el.addEventListener("change", function () { el.form.submit(); });
  });

  // confirmation for destructive forms
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm(form.getAttribute("data-confirm"))) e.preventDefault();
    });
  });

  // dismiss messages
  document.querySelectorAll(".flash .close").forEach(function (btn) {
    btn.addEventListener("click", function () { btn.closest(".flash").remove(); });
  });

  // header search: live suggestions while typing (arrow keys to move, Enter to open, Esc to close)
  var box = document.getElementById("nav-q"), list = document.getElementById("nav-suggest");
  if (box && list) {
    var timer = null, active = -1, lastQuery = "", request = 0;
    var close = function () { list.hidden = true; box.setAttribute("aria-expanded", "false"); active = -1; };
    var items = function () { return list.querySelectorAll("a"); };
    var highlight = function (i) {
      var links = items();
      links.forEach(function (a, j) { a.classList.toggle("active", j === i); a.setAttribute("aria-selected", j === i ? "true" : "false"); });
      active = i;
    };
    var render = function (results, q) {
      list.innerHTML = "";
      if (!results.length) { close(); return; }
      if (results[0].fuzzy) {
        var note = document.createElement("div");
        note.className = "suggest-note";
        note.textContent = "No exact matches. Did you mean:";
        list.appendChild(note);
      }
      results.forEach(function (r, i) {
        var a = document.createElement("a");
        a.href = r.url; a.setAttribute("role", "option"); a.id = "suggest-" + i;
        var img = document.createElement("img");
        img.src = r.image; img.alt = ""; img.loading = "lazy";
        img.onerror = function () { img.style.visibility = "hidden"; };
        var text = document.createElement("span");
        var title = document.createElement("b"); title.textContent = r.title;
        var meta = document.createElement("small"); meta.textContent = r.release;
        text.appendChild(title); text.appendChild(meta);
        a.appendChild(img); a.appendChild(text);
        list.appendChild(a);
      });
      var all = document.createElement("a");
      all.href = box.form.action + "?q=" + encodeURIComponent(q);
      all.className = "suggest-all"; all.setAttribute("role", "option");
      all.textContent = "See all results for “" + q + "”";
      list.appendChild(all);
      list.hidden = false; box.setAttribute("aria-expanded", "true"); active = -1;
    };
    box.addEventListener("input", function () {
      var q = box.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { close(); return; }
      timer = setTimeout(function () {
        if (q === lastQuery && !list.hidden) return;
        lastQuery = q;
        var mine = ++request;
        fetch(box.getAttribute("data-suggest-url") + "?q=" + encodeURIComponent(q))
          .then(function (r) { return r.ok ? r.json() : []; })
          .then(function (results) { if (mine === request) render(results, q); })
          .catch(close);
      }, 180);
    });
    box.addEventListener("keydown", function (e) {
      var links = items();
      if (list.hidden || !links.length) return;
      if (e.key === "ArrowDown") { e.preventDefault(); highlight((active + 1) % links.length); }
      else if (e.key === "ArrowUp") { e.preventDefault(); highlight((active - 1 + links.length) % links.length); }
      else if (e.key === "Enter" && active >= 0) { e.preventDefault(); window.location = links[active].href; }
      else if (e.key === "Escape") { close(); }
    });
    document.addEventListener("click", function (e) { if (!box.form.contains(e.target)) close(); });
    box.addEventListener("focus", function () { if (list.children.length && box.value.trim().length >= 2) { list.hidden = false; box.setAttribute("aria-expanded", "true"); } });
  }

  // chart tooltips (Insights): one shared box; the value leads, then the name and any detail.
  // Text is set with textContent, so names from the database are never parsed as HTML.
  var tip = document.getElementById("chart-tip");
  if (tip) {
    var tipValue = tip.querySelector("b"), tipTitle = tip.querySelector("span"), tipDetail = tip.querySelector("small");
    var place = function (x, y) {
      var w = tip.offsetWidth, h = tip.offsetHeight;
      var left = Math.min(x + 14, window.innerWidth - w - 8), top = y - h - 12;
      if (top < 8) top = y + 18;
      tip.style.left = Math.max(8, left) + "px"; tip.style.top = top + "px";
    };
    var show = function (el, x, y) {
      tipValue.textContent = el.getAttribute("data-tip-value") || "";
      tipTitle.textContent = el.getAttribute("data-tip-title") || "";
      tipDetail.textContent = el.getAttribute("data-tip-detail") || "";
      tip.hidden = false;
      place(x, y);
    };
    var target = function (e) { return e.target.closest ? e.target.closest("[data-tip-title]") : null; };
    document.addEventListener("pointermove", function (e) {
      var el = target(e);
      if (el && e.pointerType !== "touch") show(el, e.clientX, e.clientY); else tip.hidden = true;
    });
    document.addEventListener("focusin", function (e) {
      var el = target(e);
      if (!el) { tip.hidden = true; return; }
      var r = el.getBoundingClientRect();
      show(el, r.left + Math.min(r.width / 2, 160), r.top);
    });
    document.addEventListener("focusout", function () { tip.hidden = true; });
    window.addEventListener("scroll", function () { tip.hidden = true; }, { passive: true });
  }

  // login page: fill a demo account
  document.querySelectorAll("[data-demo-email]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var form = document.querySelector("form.login-form");
      form.email.value = btn.getAttribute("data-demo-email");
      form.password.value = btn.getAttribute("data-demo-password");
      form.password.focus();
    });
  });
})();
