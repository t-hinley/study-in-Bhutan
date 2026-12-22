// Study in Bhutan: small page helpers (no inline scripts: the Content-Security-Policy blocks them).
document.documentElement.classList.add("js");
document.addEventListener("DOMContentLoaded", function () {
  // Home page video: nothing loads from Facebook until play is pressed; then Facebook's player replaces the cover.
  document.querySelectorAll("a[data-fbvideo]").forEach(function (link) {
    link.addEventListener("click", function (e) {
      var src = link.getAttribute("data-fbvideo");
      if (!/^https:\/\/www\.facebook\.com\/plugins\/video\.php\?/.test(src)) return;   // follow the link instead
      e.preventDefault();
      var f = document.createElement("iframe");
      f.src = src; f.title = link.getAttribute("data-fbtitle") || "Video";
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
      var box = document.createElement("div");
      box.className = link.className + " is-playing";
      box.appendChild(f);
      link.replaceWith(box);
      f.focus();
    });
  });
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
  // Enquiry form: the full name is checked with the same rule as the server when you leave the box, and words typed
  // all in small letters (or all in capitals) get a capital first letter: "karma dorji wangmo" -> "Karma Dorji Wangmo".
  document.querySelectorAll("input[data-name]").forEach(function (box) {
    var rx = new RegExp(box.getAttribute("data-name"), "u"), msg = box.getAttribute("data-name-error"), wrap = box.parentNode;
    function tidy(v) {
      return v.trim().split(/\s+/).map(function (w) {
        if (w !== w.toLowerCase() && w !== w.toUpperCase()) return w;   // mixed case (McDonald) stays as typed
        return w.split(/([-'\u2019.])/).map(function (p) { return p.charAt(0).toUpperCase() + p.slice(1).toLowerCase(); }).join("");
      }).join(" ");
    }
    function check() {
      var v = box.value.trim().replace(/\s+/g, " "), bad = v !== "" && (!rx.test(v) || /https?:\/\/|www\./i.test(v)), e = wrap.querySelector(".err");
      if (v && !bad) box.value = tidy(v);
      if (bad && !e) { e = document.createElement("div"); e.className = "err"; e.id = box.id + "-err"; wrap.appendChild(e); }
      if (e) { e.textContent = bad ? msg : ""; e.hidden = !bad; }
      box.setAttribute("aria-invalid", bad ? "true" : "false");
      if (bad) box.setAttribute("aria-describedby", box.id + "-err"); else box.removeAttribute("aria-describedby");
      return !bad;
    }
    box.addEventListener("blur", check);
    box.addEventListener("input", function () { if (box.getAttribute("aria-invalid") === "true") check(); });
    box.form.addEventListener("submit", function (e) {
      if (!check()) { e.preventDefault(); e.stopImmediatePropagation(); box.focus(); }
    });
  });
  // Enquiry form: the email box is checked with the same pattern as the server when you leave it (and on submit).
  document.querySelectorAll("input[data-email]").forEach(function (box) {
    var rx = new RegExp(box.getAttribute("data-email")), msg = box.getAttribute("data-email-error"), wrap = box.parentNode;
    function err() { return wrap.querySelector(".err"); }
    function check() {
      var v = box.value.trim(), bad = v !== "" && (v.length > 254 || !rx.test(v)), e = err();
      if (bad && !e) { e = document.createElement("div"); e.className = "err"; e.id = box.id + "-err"; wrap.appendChild(e); }
      if (e) { e.textContent = bad ? msg : ""; e.hidden = !bad; }
      box.setAttribute("aria-invalid", bad ? "true" : "false");
      if (bad) box.setAttribute("aria-describedby", box.id + "-err"); else box.removeAttribute("aria-describedby");
      return !bad;
    }
    box.addEventListener("blur", check);
    box.addEventListener("input", function () { if (box.getAttribute("aria-invalid") === "true") check(); });
    box.form.addEventListener("submit", function (e) {
      if (!check()) { e.preventDefault(); e.stopImmediatePropagation(); box.focus(); }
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

// Thank-you page: count down the seconds; the page fades, then goes back to the form (the meta refresh is the fallback).
document.addEventListener("DOMContentLoaded", function () {
  var box = document.querySelector("[data-countdown]");
  if (!box) return;
  var left = parseInt(box.getAttribute("data-countdown"), 10) || 6, out = box.querySelector("[data-count]");
  var t = setInterval(function () {
    left -= 1;
    if (out && left >= 0) out.textContent = left;
    if (left === 1) box.classList.add("is-leaving");
    if (left <= 0) { clearInterval(t); window.location.replace(box.getAttribute("data-back")); }
  }, 1000);
});
