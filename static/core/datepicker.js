/* Date boxes (<input type="date">) on the website, admin and staff pages: our own calendar instead of the
   browser's. The real date box stays (it keeps its value as yyyy-mm-dd and is sent with the form, and typing
   a date in it still works); only the pop-up calendar is replaced. Phones and tablets keep their own picker.
   Choosing fires "input" and "change". Weeks start on Monday. min and max are respected. Styles: datepicker.css. */
(function () {
  if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) return;
  document.documentElement.classList.add("sd-dp-on");   // hides the browser's own calendar icon (datepicker.css)
  var MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  var DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  var pop = null, inp = null, view = null, mode = "days", focusDay = null, byKeys = false;

  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function iso(d) { return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate()); }
  function parse(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || ""); if (!m) return null;
    var d = new Date(+m[1], +m[2] - 1, +m[3]); return isNaN(d) ? null : d;
  }
  function same(a, b) { return a && b && a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate(); }
  function today() { var t = new Date(); return new Date(t.getFullYear(), t.getMonth(), t.getDate()); }
  function allowed(d) {
    var lo = parse(inp.min), hi = parse(inp.max);
    return !(lo && d < lo) && !(hi && d > hi);
  }
  function usable(el) {
    return el && el.tagName === "INPUT" && el.type === "date" && !el.disabled && !el.readOnly && !el.hasAttribute("data-native");
  }
  function onIcon(el, e) { var r = el.getBoundingClientRect(); return e.clientX > r.right - 40; }

  function close(refocus) {
    if (!pop) return;
    pop.remove(); pop = null; inp.removeAttribute("aria-expanded");
    if (refocus) inp.focus({ preventScroll: true });
    inp = null;
  }
  function set(d) {
    var el = inp, old = el.value;
    el.value = d ? iso(d) : ""; close(true);
    if (el.value !== old) { el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true })); }
  }
  function btn(cls, text, label) {
    var b = document.createElement("button"); b.type = "button"; b.className = cls; b.textContent = text;
    if (label) b.setAttribute("aria-label", label);
    return b;
  }
  function render() {
    var sel = parse(inp.value), t = today();
    pop.innerHTML = "";
    var head = document.createElement("div"); head.className = "sd-dp-head";
    var prev = btn("sd-dp-nav", "\u2039", mode === "days" ? "Previous month" : "Previous year");
    var next = btn("sd-dp-nav", "\u203A", mode === "days" ? "Next month" : "Next year");
    var title = btn("sd-dp-title", mode === "days" ? MONTHS[view.getMonth()] + " " + view.getFullYear() : String(view.getFullYear()),
                    mode === "days" ? "Choose month and year" : "Back to days");
    title.setAttribute("aria-live", "polite");
    prev.addEventListener("click", function () { move(mode === "days" ? -1 : -12); });
    next.addEventListener("click", function () { move(mode === "days" ? 1 : 12); });
    title.addEventListener("click", function () { mode = mode === "days" ? "months" : "days"; render(); });
    head.appendChild(prev); head.appendChild(title); head.appendChild(next); pop.appendChild(head);

    if (mode === "months") {
      var mg = document.createElement("div"); mg.className = "sd-dp-months";
      MONTHS.forEach(function (name, i) {
        var b = btn("sd-dp-month", name.slice(0, 3), name + " " + view.getFullYear());
        if (sel && sel.getFullYear() === view.getFullYear() && sel.getMonth() === i) b.classList.add("is-selected");
        if (t.getFullYear() === view.getFullYear() && t.getMonth() === i) b.classList.add("is-today");
        b.addEventListener("click", function () { view = new Date(view.getFullYear(), i, 1); mode = "days"; render(); });
        mg.appendChild(b);
      });
      pop.appendChild(mg);
    } else {
      var grid = document.createElement("div"); grid.className = "sd-dp-grid"; grid.setAttribute("role", "grid");
      DAYS.forEach(function (d) { var h = document.createElement("span"); h.className = "sd-dp-dow"; h.textContent = d.slice(0, 2); h.setAttribute("aria-hidden", "true"); grid.appendChild(h); });
      var first = new Date(view.getFullYear(), view.getMonth(), 1);
      var start = new Date(first); start.setDate(1 - ((first.getDay() + 6) % 7));
      if (!focusDay || focusDay.getMonth() !== view.getMonth() || focusDay.getFullYear() !== view.getFullYear()) {
        focusDay = sel && sel.getMonth() === view.getMonth() && sel.getFullYear() === view.getFullYear() ? sel
          : (t.getMonth() === view.getMonth() && t.getFullYear() === view.getFullYear() ? t : first);
      }
      for (var i = 0; i < 42; i++) {
        var d = new Date(start); d.setDate(start.getDate() + i);
        var b = btn("sd-dp-day", String(d.getDate()), DAYS[(d.getDay() + 6) % 7] + " " + d.getDate() + " " + MONTHS[d.getMonth()] + " " + d.getFullYear());
        b.tabIndex = same(d, focusDay) ? 0 : -1;
        if (d.getMonth() !== view.getMonth()) b.classList.add("is-out");
        if (same(d, t)) { b.classList.add("is-today"); b.setAttribute("aria-current", "date"); }
        if (same(d, sel)) { b.classList.add("is-selected"); b.setAttribute("aria-pressed", "true"); }
        if (!allowed(d)) { b.disabled = true; }
        (function (day) { b.addEventListener("click", function () { set(day); }); })(d);
        b.setAttribute("data-day", iso(d));
        grid.appendChild(b);
      }
      pop.appendChild(grid);
    }
    var foot = document.createElement("div"); foot.className = "sd-dp-foot";
    var tb = btn("sd-dp-link", "Today"); tb.disabled = !allowed(t);
    tb.addEventListener("click", function () { set(t); });
    foot.appendChild(tb);
    if (!inp.required) { var cb = btn("sd-dp-link sd-dp-clear", "Clear"); cb.addEventListener("click", function () { set(null); }); foot.appendChild(cb); }
    pop.appendChild(foot);
    if (pop.isConnected) place();   // the month view is shorter: keep the calendar against the box
    if (byKeys) { var f = pop.querySelector(mode === "days" ? ".sd-dp-day[tabindex='0']" : ".sd-dp-month.is-selected, .sd-dp-month"); if (f) f.focus({ preventScroll: true }); }
  }
  function move(months) {
    view = new Date(view.getFullYear(), view.getMonth() + months, 1);
    if (focusDay) { focusDay = new Date(view.getFullYear(), view.getMonth(), Math.min(focusDay.getDate(), new Date(view.getFullYear(), view.getMonth() + 1, 0).getDate())); }
    render();
  }
  function place() {
    var r = inp.getBoundingClientRect(), h = pop.offsetHeight, below = window.innerHeight - r.bottom;
    pop.style.left = "0px"; pop.style.top = "0px";
    var o = pop.getBoundingClientRect();   // a transformed parent (e.g. a dialog) moves "fixed" boxes
    var x = Math.min(r.left, Math.max(8, window.innerWidth - pop.offsetWidth - 8));
    var y = below < h + 8 && r.top > below ? Math.max(8, r.top - h - 4) : r.bottom + 4;
    pop.style.left = (x - o.left) + "px"; pop.style.top = (y - o.top) + "px";
  }
  function open(el, keys) {
    close(false); inp = el; byKeys = !!keys; mode = "days"; focusDay = null;
    var sel = parse(el.value) || today(); view = new Date(sel.getFullYear(), sel.getMonth(), 1);
    pop = document.createElement("div"); pop.className = "sd-dp"; pop.setAttribute("role", "dialog");
    var lab = el.labels && el.labels[0] ? el.labels[0].textContent.trim() : "";
    pop.setAttribute("aria-label", "Choose a date" + (lab ? ": " + lab : ""));
    // Mouse clicks inside keep the cursor in the date box (so typing still works there).
    pop.addEventListener("mousedown", function (e) { if (!byKeys) e.preventDefault(); });
    pop.addEventListener("keydown", gridKeys);
    (el.closest("dialog[open]") || document.body).appendChild(pop);
    el.setAttribute("aria-expanded", "true");
    render();
  }
  function gridKeys(e) {
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(true); return; }
    if (e.key === "Tab") {   // keep Tab inside the calendar while it is open from the keyboard
      var f = Array.prototype.filter.call(pop.querySelectorAll("button"), function (b) { return !b.disabled && (b.tabIndex >= 0); });
      if (!f.length) return;
      var i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
      return;
    }
    var day = document.activeElement && document.activeElement.getAttribute("data-day");
    if (mode !== "days" || !day) return;
    var d = parse(day), step = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
    if (step) { d.setDate(d.getDate() + step); }
    else if (e.key === "PageUp" || e.key === "PageDown") { d.setMonth(d.getMonth() + (e.key === "PageUp" ? -1 : 1)); }
    else if (e.key === "Home") { d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); }
    else if (e.key === "End") { d.setDate(d.getDate() + (6 - (d.getDay() + 6) % 7)); }
    else return;
    e.preventDefault(); byKeys = true; focusDay = d;
    view = new Date(d.getFullYear(), d.getMonth(), 1); render();
  }

  document.addEventListener("mousedown", function (e) {
    var el = e.target;
    if (usable(el) && e.button === 0) {
      if (pop && inp === el) { if (onIcon(el, e)) { e.preventDefault(); close(false); } return; }
      if (onIcon(el, e)) e.preventDefault();   // the calendar icon: don't let the browser open its own picker
      el.focus({ preventScroll: true }); open(el, false); return;
    }
    if (pop && !pop.contains(e.target)) close(false);
  });
  document.addEventListener("click", function (e) { if (usable(e.target) && onIcon(e.target, e)) e.preventDefault(); });
  document.addEventListener("keydown", function (e) {
    var el = e.target;
    if (pop && el === inp) {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(false); }
      else if (e.key === "Tab") close(false);
      else if (e.key === "ArrowDown" && e.altKey) { e.preventDefault(); byKeys = true; render(); }
      return;
    }
    if (usable(el) && !pop && ((e.altKey && e.key === "ArrowDown") || e.key === "F4" || (e.key === " " && !e.ctrlKey))) {
      e.preventDefault(); open(el, true);
    }
  });
  // Typing a date in the box moves the open calendar to it.
  document.addEventListener("input", function (e) {
    if (pop && e.target === inp) { var d = parse(inp.value); if (d) { view = new Date(d.getFullYear(), d.getMonth(), 1); focusDay = d; mode = "days"; render(); } }
  });
  window.addEventListener("resize", function () { close(false); });
  window.addEventListener("scroll", function (e) { if (pop && !pop.contains(e.target)) close(false); }, true);
})();
