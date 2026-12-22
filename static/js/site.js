// Study in Bhutan: small page helpers (no inline scripts: the Content-Security-Policy blocks them).
document.documentElement.classList.add("js");
document.addEventListener("DOMContentLoaded", function () {
  // Programs page: choosing a level, college or sort order updates the list straight away.
  document.querySelectorAll("form[data-autosubmit]").forEach(function (form) {
    form.querySelectorAll("select").forEach(function (sel) {
      sel.addEventListener("change", function () { form.submit(); });
    });
  });
  // Enquiry form: the country of residence puts its code in front of the mobile box (+61 for Australia), so the
  // student types only their own number; "Other country" asks for the number with its code.
  document.querySelectorAll("select[data-residence]").forEach(function (sel) {
    var form = sel.form, box = form && form.querySelector("input[data-phone]"), cc = form && form.querySelector("[data-phone-cc]");
    if (!box || !cc) return;
    function show() {
      var o = sel.options[sel.selectedIndex], dial = o && o.getAttribute("data-dial");
      cc.hidden = !dial; cc.textContent = dial || "";
      box.placeholder = dial ? o.getAttribute("data-example") : (sel.value ? "With + and your country code" : "Choose your country first");
      box.autocomplete = dial ? "tel-national" : "tel";
    }
    sel.addEventListener("change", show); show();
  });
  // Apply form: stop double submits.
  document.querySelectorAll("form.form").forEach(function (form) {
    form.addEventListener("submit", function () {
      var b = form.querySelector("button[type=submit]");
      if (b) { setTimeout(function () { b.disabled = true; b.textContent = "Sending…"; }, 0); }
    });
  });
});
