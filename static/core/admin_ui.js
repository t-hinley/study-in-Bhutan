/* Admin page behaviour shared by all admin pages. Kept in this file (not inline in the pages) because the
   Content-Security-Policy only allows scripts from the site's own files. */

/* Filter, rows-per-page and other dropdowns that open a new address when changed. */
document.querySelectorAll("select[data-nav]").forEach(function (sel) {
  sel.addEventListener("change", function () { if (sel.value) window.location = sel.value; });
});
/* Close "More filters" when clicking anywhere else. */
document.addEventListener("click", function (e) {
  document.querySelectorAll(".fb-more[open]").forEach(function (d) { if (!d.contains(e.target)) d.removeAttribute("open"); });
});
/* Forms that ask "Are you sure?" first. */
document.querySelectorAll("form[data-confirm]").forEach(function (f) {
  f.addEventListener("submit", function (e) { if (!window.confirm(f.dataset.confirm)) e.preventDefault(); });
});
/* Add user: show the password boxes only when "Set a password now" is chosen. */
(function () {
  var radios = document.querySelectorAll('input[name="password_setup"]');
  if (!radios.length) return;
  function sync() {
    var chosen = document.querySelector('input[name="password_setup"]:checked');
    var show = chosen && chosen.value === "set";
    document.querySelectorAll(".field-password1, .field-password2").forEach(function (row) { row.style.display = show ? "" : "none"; });
  }
  radios.forEach(function (r) { r.addEventListener("change", sync); });
  sync();
})();

/* Live search: lists filter by themselves once you stop typing (no need to press Enter). The page reloads
   with the results and the cursor goes back to the end of the search box, so typing can carry on. */
(function () {
  var DELAY = 500, KEY = "sd_live_search";
  try {  // after a live-search reload: put the cursor back in the box
    var back = JSON.parse(sessionStorage.getItem(KEY) || "null");
    sessionStorage.removeItem(KEY);
    if (back && back.path === location.pathname) {
      var box = document.querySelector('form[data-live-search] input[name="q"]');
      if (box) { box.focus(); var n = box.value.length; box.setSelectionRange(n, n); }
    }
  } catch (e) {}
  document.querySelectorAll("form[data-live-search]").forEach(function (form) {
    var input = form.querySelector('input[name="q"]');
    if (!input) return;
    var timer = null, sent = input.value.trim();
    input.addEventListener("input", function () {
      clearTimeout(timer);
      form.classList.add("is-typing");
      timer = setTimeout(function () {
        var v = input.value.trim();
        form.classList.remove("is-typing");
        if (v === sent || v.length === 1) return;  // unchanged, or wait for at least two letters
        sent = v;
        try { sessionStorage.setItem(KEY, JSON.stringify({path: location.pathname})); } catch (e) {}
        var page = form.querySelector('input[name="page"], input[name="p"]');
        if (page) page.disabled = true;  // a new search starts on the first page
        if (form.requestSubmit) form.requestSubmit(); else form.submit();
      }, DELAY);
    });
  });
})();

/* Admin messages: close with ✕; success and info messages fade away after 6 seconds (not while hovered). */
(function () {
  function dismiss(note) {
    note.classList.add("is-leaving");
    setTimeout(function () { note.remove(); }, 300);
  }
  document.querySelectorAll(".sd-note").forEach(function (note) {
    var close = note.querySelector(".sd-note__close");
    if (close) close.addEventListener("click", function () { dismiss(note); });
    if (!note.hasAttribute("data-autohide")) return;
    var timer = setTimeout(function () { dismiss(note); }, 6000);
    note.addEventListener("mouseenter", function () { clearTimeout(timer); });
    note.addEventListener("mouseleave", function () { timer = setTimeout(function () { dismiss(note); }, 2500); });
  });
})();

/* College page: live logo preview. Choosing a picture shows it in the circle straight away (a data: picture, which
   the Content-Security-Policy allows); the colour box changes the ring; "Remove the logo" shows the short name. */
(function () {
  var ed = document.querySelector("[data-logo-editor]");
  if (!ed) return;
  var input = ed.querySelector("[data-logo-input]"), name = ed.querySelector("[data-logo-name]"),
      prev = ed.querySelector("[data-logo-preview]"), disc = prev.querySelector(".ia-disc"),
      clear = ed.querySelector("[data-logo-clear]"), colour = ed.querySelector('input[type="color"]'),
      colourText = ed.querySelector("[data-colour-text]"), short = document.getElementById("id_short_name"),
      full = document.getElementById("id_name"), saved = disc.innerHTML, savedHas = disc.classList.contains("has-logo");
  function label() { return (short && short.value.trim()) || (full && full.value.trim()) || "Logo"; }
  function showLabel() {
    disc.classList.remove("has-logo"); disc.textContent = "";
    var b = document.createElement("b"); b.setAttribute("data-logo-label", ""); b.textContent = label(); disc.appendChild(b);
  }
  function showImg(src, alt) {
    disc.classList.add("has-logo"); disc.textContent = "";
    var img = document.createElement("img"); img.src = src; img.alt = alt; disc.appendChild(img);
  }
  input.addEventListener("change", function () {
    var f = input.files && input.files[0];
    if (!f) { name.textContent = savedHas ? "A logo is uploaded" : "No picture chosen"; disc.innerHTML = saved; disc.classList.toggle("has-logo", savedHas); return; }
    name.textContent = f.name + " (" + Math.max(1, Math.round(f.size / 1024)) + " KB)" + (f.size > 2 * 1024 * 1024 ? ": larger than 2 MB" : "");
    if (clear) clear.checked = false;
    if (!/^image\/(png|jpeg|webp)$/.test(f.type)) { showLabel(); return; }
    var r = new FileReader(); r.onload = function () { showImg(r.result, "New logo"); }; r.readAsDataURL(f);
  });
  if (clear) clear.addEventListener("change", function () {
    if (clear.checked) { input.value = ""; name.textContent = "The logo will be removed when you save"; showLabel(); }
    else { name.textContent = "A logo is uploaded"; disc.innerHTML = saved; disc.classList.toggle("has-logo", savedHas); }
  });
  if (colour) colour.addEventListener("input", function () { prev.style.setProperty("--ic", colour.value); if (colourText) colourText.textContent = colour.value.toUpperCase(); });
  [short, full].forEach(function (box) { if (box) box.addEventListener("input", function () { var b = disc.querySelector("[data-logo-label]"); if (b) b.textContent = label(); }); });
})();

/* Users page, Admin access: "Set all" in a group card sets every area in it to None, View or Edit. */
document.addEventListener("change", function (e) {
  var all = e.target.closest && e.target.closest("[data-acg-all]");
  if (!all || !all.value) return;
  all.closest("[data-acg]").querySelectorAll('input[type="radio"][value="' + all.value + '"]').forEach(function (r) { r.checked = true; });
  all.value = "";
});

// Living cost page: the preview row follows the Item and Per month boxes as you type.
(function () {
  var prev = document.querySelector("[data-cost-preview]");
  if (!prev) return;
  var item = document.querySelector("[data-cost-item]"), from = document.querySelector("[data-cost-from]"),
      to = document.querySelector("[data-cost-to]");
  // The same rounding as core/currency.py nice(), so the preview matches the website.
  function nice(v) {
    var steps = [[20, 1], [100, 5], [1000, 10], [10000, 50], [100000, 100]];
    for (var i = 0; i < steps.length; i++) if (v < steps[i][0]) return Math.max(1, Math.round(v / steps[i][1]) * steps[i][1]);
    return Math.round(v / 1000) * 1000;
  }
  function fmt(n) { return n.toLocaleString("en-AU"); }
  function update() {
    prev.querySelectorAll("[data-cost-item-out]").forEach(function (o) { o.textContent = (item && item.value.trim()) || "Item"; });
    var a = from && from.value !== "" ? Math.max(0, Number(from.value)) : 0,
        b = to && to.value !== "" ? Math.max(0, Number(to.value)) : null;
    prev.querySelectorAll("[data-cost-out]").forEach(function (o) {
      var r = Number(o.getAttribute("data-rate")), exact = o.getAttribute("data-exact");
      var conv = function (v) { return exact ? Math.round(v) : nice(v * r); };
      var x = conv(a), y = b === null ? null : conv(b);
      o.textContent = y === null || y === x ? fmt(x) : fmt(x) + " to " + fmt(y);
    });
  }
  [item, from, to].forEach(function (b) { if (b) b.addEventListener("input", update); });
  update();
})();

/* Home page video: choosing a cover picture shows it in the preview straight away (a data: picture, which the
   Content-Security-Policy allows); "Remove the picture" shows the home page photo. */
(function () {
  var ed = document.querySelector("[data-cover-editor]");
  if (!ed) return;
  var input = ed.querySelector("[data-cover-input]"), name = ed.querySelector("[data-cover-name]"),
      img = ed.querySelector("[data-cover-img]"), clear = ed.querySelector("[data-cover-clear]"),
      saved = img.src, savedText = name.textContent;
  input.addEventListener("change", function () {
    var f = input.files && input.files[0];
    if (!f) { name.textContent = savedText; img.src = saved; return; }
    name.textContent = f.name + " (" + Math.max(1, Math.round(f.size / 1024)) + " KB)" + (f.size > 2 * 1024 * 1024 ? ": larger than 2 MB" : "");
    if (clear) clear.checked = false;
    if (!/^image\/(png|jpeg|webp)$/.test(f.type)) return;
    var r = new FileReader(); r.onload = function () { img.src = r.result; }; r.readAsDataURL(f);
  });
  if (clear) clear.addEventListener("change", function () {
    if (clear.checked) { input.value = ""; name.textContent = "The picture will be removed when you save"; img.src = img.getAttribute("data-default"); }
    else { name.textContent = savedText; img.src = saved; }
  });
})();

/* Enquiry page, Documents: show the chosen file's name and size; buttons with data-confirm ask first. */
(function () {
  var input = document.querySelector("[data-doc-input]"), name = document.querySelector("[data-doc-name]");
  if (input && name) input.addEventListener("change", function () {
    var f = input.files && input.files[0];
    name.textContent = f ? f.name + " (" + Math.max(1, Math.round(f.size / 1024)) + " KB)" + (f.size > 10 * 1024 * 1024 ? ": larger than 10 MB" : "") : "No file chosen";
  });
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-confirm]");
    if (b && !window.confirm(b.getAttribute("data-confirm"))) e.preventDefault();
  });
})();


// Change password page: show/hide buttons, and the rules checklist that ticks itself as you type (the server still checks).
(function () {
  document.querySelectorAll("[data-pweye]").forEach(function (btn) {
    var input = btn.parentNode.querySelector("input");
    btn.addEventListener("click", function () {
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", show ? "true" : "false");
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
  });
  document.querySelectorAll("[data-pwcheck]").forEach(function (list) {
    var pw = document.getElementById(list.getAttribute("data-pwcheck"));
    var again = document.getElementById(list.getAttribute("data-pwagain"));
    if (!pw) return;
    function mark(rule, ok) { var li = list.querySelector('[data-rule="' + rule + '"]'); if (li) li.classList.toggle("is-ok", ok); }
    function check() {
      var v = pw.value;
      mark("len", v.length >= 12);
      mark("num", v.length > 0 && !/^\d+$/.test(v));
      mark("same", v.length > 0 && again && again.value === v);
      mark("old", v.length > 0 && (!oldBox || oldBox.value !== v));
    }
    var oldBox = document.getElementById(list.getAttribute("data-pwold"));
    if (oldBox) oldBox.addEventListener("input", check);
    pw.addEventListener("input", check);
    if (again) again.addEventListener("input", check);
    check();
  });
})();

/* Home page video (admin): "Play from" dims the other source's boxes; the chosen video's name and size; a note while a
   video uploads. */
(function () {
  var box = document.querySelector("[data-hv-source]");
  if (!box) return;
  function show() {
    var on = box.querySelector('input[name="source"]:checked');
    box.querySelectorAll("[data-hv-for]").forEach(function (b) { b.classList.toggle("is-off", !!on && b.getAttribute("data-hv-for") !== on.value); });
  }
  box.querySelectorAll('input[name="source"]').forEach(function (r) { r.addEventListener("change", show); });
  show();
  var input = box.querySelector("[data-video-input]"), name = box.querySelector("[data-video-name]");
  if (input && name) input.addEventListener("change", function () {
    var f = input.files && input.files[0];
    var mb = f ? f.size / 1048576 : 0, size = mb >= 1000 ? (mb / 1024).toFixed(1) + " GB" : Math.max(1, Math.round(mb)) + " MB";
    name.textContent = f ? f.name + " (" + size + ")" + (f.size > 1024 * 1048576 ? ": larger than 1 GB" : "") : "No video chosen";
  });
  var form = box.closest("form"), note = document.querySelector("[data-hv-uploading]");
  if (form && note && input) form.addEventListener("submit", function () {
    if (input.files && input.files.length) {
      note.hidden = false; var b = form.querySelector("[data-hv-save]"); if (b) { b.textContent = "Uploading…"; }
      document.body.setAttribute("data-busy", "");  // admin_shell.js: no idle sign-out while the video uploads
    }
  });
})();

// Header greeting (decided): Good morning / afternoon / evening from the person's own clock (the server's guess, by the
// site's time zone, stays without JavaScript). Same hours as core/templatetags/greeting.py.
(function () {
  var el = document.querySelector("[data-greet]");
  if (!el) return;
  var h = new Date().getHours();
  el.textContent = h >= 5 && h < 12 ? "Good morning" : h >= 12 && h < 17 ? "Good afternoon" : "Good evening";
})();

// Enquiry page: an administrator corrects the email or mobile only after pressing the pencil beside the student's name
// (decided). It opens both boxes in Contact details with the cursor in the email; Cancel closes them and puts the
// saved values back, so nothing changes by accident. After an error the boxes start open.
(function () {
  var btn = document.querySelector("[data-contact-edit]"), card = document.getElementById("eq-contact");
  if (!btn || !card) return;
  btn.hidden = false;
  btn.addEventListener("click", function () {
    var open = !card.classList.contains("is-editing");
    card.classList.toggle("is-editing", open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    card.querySelectorAll(".eq-ed-box").forEach(function (box) {
      var input = box.querySelector("input");
      if (input && !open) input.value = box.getAttribute("data-orig") || "";
    });
    if (open) { var first = card.querySelector(".eq-ed-box input"); if (first) { first.focus(); first.select(); } }
    else card.querySelectorAll(".ia-err").forEach(function (e) { e.hidden = true; });
  });
})();

/* Study area photos: choosing a photo shows it on that area's small card straight away (a data: picture, which the
   Content-Security-Policy allows); "Remove the photo" shows the icon card again. */
(function () {
  document.querySelectorAll("[data-photo-editor]").forEach(function (ed) {
    var box = ed.closest("[data-promo-form]") || ed;  // the promotion page has its preview and file box in two cards
    var input = box.querySelector("[data-photo-input]"), name = box.querySelector("[data-photo-name]"),
        img = box.querySelector("[data-photo-img]"), prev = box.querySelector("[data-photo-prev]"),
        clear = box.querySelector("[data-photo-clear]");
    if (!input) return;
    var saved = img.getAttribute("src"), had = !img.hidden, savedText = name.textContent;
    var fallback = img.getAttribute("data-promo-default");
    function show(src) {
      if (fallback) { img.src = src || fallback; return; }  // promotion banner: no photo = the campus photo
      if (src) { img.src = src; img.hidden = false; prev.classList.add("has-photo"); } else { img.hidden = true; prev.classList.remove("has-photo"); }
    }
    function restore() { name.textContent = savedText; show(had ? saved : ""); }
    input.addEventListener("change", function () {
      var f = input.files && input.files[0];
      if (!f) { restore(); return; }
      name.textContent = f.name + " (" + Math.max(1, Math.round(f.size / 1024)) + " KB)" + (f.size > 5 * 1024 * 1024 ? ": larger than 5 MB" : "");
      if (clear) clear.checked = false;
      if (!/^image\/(png|jpeg|webp)$/.test(f.type)) return;
      var r = new FileReader(); r.onload = function () { show(r.result); }; r.readAsDataURL(f);
    });
    if (clear) clear.addEventListener("change", function () {
      if (clear.checked) { input.value = ""; name.textContent = "The photo will be removed when you save"; show(""); }
      else restore();
    });
  });
})();

/* Home page slide page: show the College box or the Small label for what the slide shows, and keep the preview's
   label pill and headline in step with the boxes. */
(function () {
  var form = document.querySelector("[data-slide-form]");
  if (!form) return;
  var kinds = form.querySelectorAll('input[name="kind"]'), col = form.querySelector('select[name="institution"]'),
      label = form.querySelector('input[name="label"]'), head = form.querySelector('input[name="headline"]'),
      pill = form.querySelector("[data-slide-pill]"), out = form.querySelector("[data-slide-head]"),
      words = form.querySelector("[data-slide-words]"), showText = form.querySelector('input[name="show_text"]');
  function kind() { var k = "college"; kinds.forEach(function (r) { if (r.checked) k = r.value; }); return k; }
  function colName() { var o = col && col.options[col.selectedIndex]; return o && o.value ? o.text : ""; }
  function update() {
    var k = kind();
    form.classList.toggle("is-promo", k === "promo"); form.classList.toggle("is-college", k !== "promo");
    if (pill) pill.textContent = k === "promo" ? (label.value.trim() || "News") : (colName() || "College name");
    if (words && showText) words.hidden = !showText.checked;
    // the college is needed only for the words over the slide (decided): with them off it is optional
    var req = form.querySelector("[data-college-req]"), opt = form.querySelector("[data-college-opt]");
    if (req && opt && showText) { req.hidden = !showText.checked; opt.hidden = showText.checked; }
    if (out) out.textContent = head.value.trim() || (k === "promo" ? "Headline" : (colName() ? "Study at " + colName() : "Headline"));
  }
  [col, label, head, showText].forEach(function (el) { if (el) { el.addEventListener("input", update); el.addEventListener("change", update); } });
  kinds.forEach(function (r) { r.addEventListener("change", update); });
  update();
  // a photo smaller than full HD looks soft on large screens: say so (it can still be saved)
  var img = form.querySelector("[data-photo-img]"), small = form.querySelector("[data-photo-small]");
  function size() {
    if (!img || !small) return;
    var w = img.naturalWidth, h = img.naturalHeight, low = !img.hidden && w > 0 && (w < 1920 || h < 1080);
    small.hidden = !low;
    if (low) small.textContent = "This photo is " + w + " × " + h + " pixels, smaller than 1920 × 1080: it will look soft or blurred on large screens. A bigger photo is better.";
  }
  if (img) { img.addEventListener("load", size); if (img.complete) size(); }
})();

/* Home page slide page: the chosen video's name and size (no upload preview: the file stays on the computer until Save). */
(function () {
  var box = document.querySelector("[data-video-field]");
  if (!box) return;
  var input = box.querySelector("[data-video-input]"), name = box.querySelector("[data-video-name]"), saved = name.textContent;
  // the saved video's size: smaller than full HD looks soft on large screens
  var prev = box.querySelector(".hsl-vprev");
  if (prev) prev.addEventListener("loadedmetadata", function () {
    var w = prev.videoWidth, h = prev.videoHeight;
    if (w && (w < 1920 || h < 1080)) {
      var p = document.createElement("p"); p.className = "hsl-small";
      p.textContent = "This video is " + w + " × " + h + " pixels, smaller than full HD (1920 × 1080): it will look soft or blurred on large screens. Export it again in 1080p.";
      prev.insertAdjacentElement("afterend", p);
    }
  });
  input.addEventListener("change", function () {
    var f = input.files && input.files[0];
    name.textContent = f ? f.name + " (" + Math.max(1, Math.round(f.size / 1048576)) + " MB)" + (f.size > 100 * 1048576 ? ": larger than 100 MB" : "") : saved;
  });
})();

/* Home page promotion page: keep the preview's words in step with the boxes. */
(function () {
  var form = document.querySelector("[data-promo-form]");
  if (!form) return;
  form.querySelectorAll("[data-promo]").forEach(function (input) {
    var out = form.querySelector('[data-promo-out="' + input.getAttribute("data-promo") + '"]');
    if (!out) return;
    function sync() { var v = input.value.trim(); out.textContent = v || out.getAttribute("data-empty") || ""; out.hidden = !v && !out.hasAttribute("data-empty"); }
    input.addEventListener("input", sync); sync();
  });
})();
