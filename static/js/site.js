// Study in Bhutan: small page helpers (no inline scripts: the Content-Security-Policy blocks them).
document.documentElement.classList.add("js");
document.addEventListener("DOMContentLoaded", function () {
  // Programs page: choosing a level, college or sort order updates the list straight away.
  document.querySelectorAll("form[data-autosubmit]").forEach(function (form) {
    form.querySelectorAll("select").forEach(function (sel) {
      sel.addEventListener("change", function () { form.submit(); });
    });
  });
  // Apply form: stop double submits.
  document.querySelectorAll("form.form").forEach(function (form) {
    form.addEventListener("submit", function () {
      var b = form.querySelector("button[type=submit]");
      if (b) { setTimeout(function () { b.disabled = true; b.textContent = "Sending…"; }, 0); }
    });
  });
});
