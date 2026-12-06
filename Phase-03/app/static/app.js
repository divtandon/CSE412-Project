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
