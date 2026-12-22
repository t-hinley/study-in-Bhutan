/* Dropdowns on the website and admin (copied from SD Education; one difference: here the search box can be clicked and typed in): our own option list instead of the browser's. The real <select> stays (it is still the box you
   see, keeps its value and is sent with the form); only its pop-up list is replaced. Phones and tablets keep
   their own picker. Choosing fires "change" as before, so every other dropdown behaviour keeps working.
   Styles: dropdown.css. Inside an open <dialog> the list goes in the dialog (the top layer). */
(function () {
  if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) return;
  var pop = null, cur = null, items = [], active = -1, search = null, list = null, n = 0, filter = null;
  function usable(sel) {
    return sel && sel.tagName === "SELECT" && !sel.multiple && !(sel.size > 1) && !sel.disabled && !sel.hasAttribute("data-native");
  }
  function close(refocus) {
    if (!pop) return;
    pop.remove(); pop = null; cur.removeAttribute("aria-expanded"); cur.removeAttribute("aria-activedescendant"); cur.removeAttribute("aria-controls");
    if (refocus) cur.focus();
    cur = null; items = []; active = -1;
  }
  function setActive(i) {
    var vis = items.filter(function (it) { return !it.el.hidden && !it.disabled; });
    if (!vis.length) { active = -1; return; }
    i = Math.max(0, Math.min(i, vis.length - 1)); active = i;
    items.forEach(function (it) { it.el.classList.remove("is-active"); });
    var it = vis[i]; it.el.classList.add("is-active");
    list.setAttribute("aria-activedescendant", it.el.id); cur.setAttribute("aria-activedescendant", it.el.id);
    var top = it.el.offsetTop, bot = top + it.el.offsetHeight;
    if (top < list.scrollTop) list.scrollTop = top; else if (bot > list.scrollTop + list.clientHeight) list.scrollTop = bot - list.clientHeight;
  }
  function visible() { return items.filter(function (it) { return !it.el.hidden && !it.disabled; }); }
  function choose(it) {
    var sel = cur, changed = sel.selectedIndex !== it.index;
    sel.selectedIndex = it.index; close(true);
    if (changed) { sel.dispatchEvent(new Event("input", { bubbles: true })); sel.dispatchEvent(new Event("change", { bubbles: true })); }
  }
  function place() {
    if (!pop) return;
    // A select inside its own label box (e.g. the admin filter pills "Country team: Any") opens under the whole box.
    var box = cur.closest("[data-dd-box]") || cur;
    var r = box.getBoundingClientRect(), h = pop.offsetHeight, below = window.innerHeight - r.bottom;
    pop.style.minWidth = Math.max(r.width, 180) + "px";
    // A transformed parent (e.g. an animated dialog) moves "fixed" boxes, so measure where 0,0 really is.
    pop.style.left = "0px"; pop.style.top = "0px";
    var o = pop.getBoundingClientRect();
    var x = Math.min(r.left, Math.max(8, window.innerWidth - pop.offsetWidth - 8));
    var y = below < h + 8 && r.top > below ? Math.max(8, r.top - h - 4) : r.bottom + 4;
    pop.style.left = (x - o.left) + "px"; pop.style.top = (y - o.top) + "px";
  }
  function open(sel) {
    close(false); cur = sel; n += 1;
    pop = document.createElement("div"); pop.className = "sd-dd";
    var opts = Array.prototype.slice.call(sel.options);
    if (opts.length > 10) {
      // Typing filters the list: straight away in the dropdown box, or click this search box and type there.
      search = document.createElement("input"); search.type = "text"; search.className = "sd-dd-search";
      search.tabIndex = -1; search.placeholder = "Type to search"; search.autocomplete = "off";
      search.setAttribute("aria-label", "Search the list");
      pop.appendChild(search);
    } else search = null;
    list = document.createElement("div"); list.className = "sd-dd-list"; list.setAttribute("role", "listbox"); list.id = "sd-dd-list-" + n;
    var lab = sel.getAttribute("aria-label") || (sel.labels && sel.labels[0] ? sel.labels[0].textContent.trim() : "");
    if (lab) list.setAttribute("aria-label", lab);
    var group = null;
    opts.forEach(function (o, i) {
      if (o.parentNode.tagName === "OPTGROUP" && o.parentNode !== group) {
        group = o.parentNode;
        var g = document.createElement("div"); g.className = "sd-dd-group"; g.textContent = group.label; list.appendChild(g);
      }
      if (o.hidden) return;
      var d = document.createElement("div"); d.className = "sd-dd-opt"; d.id = "sd-dd-" + n + "-" + i;
      d.setAttribute("role", "option"); d.textContent = o.textContent;
      if (o.value === "") d.classList.add("is-empty");
      if (i === sel.selectedIndex) { d.classList.add("is-selected"); d.setAttribute("aria-selected", "true"); }
      if (o.disabled) { d.classList.add("is-disabled"); d.setAttribute("aria-disabled", "true"); }
      var it = { el: d, index: i, disabled: o.disabled, text: o.textContent.toLowerCase() };
      d.addEventListener("mousedown", function (e) { e.preventDefault(); });
      d.addEventListener("click", function () { if (!it.disabled) choose(it); });
      d.addEventListener("mousemove", function () { var v = visible().indexOf(it); if (v !== active && v >= 0) setActive(v); });
      items.push(it); list.appendChild(d);
    });
    var none = document.createElement("div"); none.className = "sd-dd-none"; none.textContent = "No matches"; none.hidden = true;
    list.appendChild(none); pop.appendChild(list);
    var dlg = sel.closest("dialog[open]"); (dlg || document.body).appendChild(pop); sel.setAttribute("aria-expanded", "true");
    place();
    var selIt = visible().map(function (it) { return it.index; }).indexOf(sel.selectedIndex);
    setActive(selIt < 0 ? 0 : selIt);
    if (search) {
      filter = function () {
        var q = search.value.trim().toLowerCase(), any = false;
        items.forEach(function (it) { it.el.hidden = !!q && it.text.indexOf(q) < 0; if (!it.el.hidden) any = true; });
        list.querySelectorAll(".sd-dd-group").forEach(function (g) { g.hidden = !!q; });
        none.hidden = any; setActive(0);
      };
      search.addEventListener("input", filter);
      search.setAttribute("aria-controls", list.id);
    }
    // Keep the cursor in the box, except when the search box is clicked (then it goes there).
    pop.addEventListener("mousedown", function (e) { if (e.target !== search) e.preventDefault(); });
    sel.setAttribute("aria-controls", list.id);
  }
  var typed = "", typedAt = 0;
  function keys(e) {
    var vis = visible(), inSearch = search && e.target === search;
    if (inSearch && e.key === "Tab") { cur.focus(); close(false); return; }   // Tab moves on from the dropdown box
    if (inSearch && (e.key === "Backspace" || e.key === " " || e.key === "Home" || e.key === "End" ||
        (e.key.length === 1 && !e.altKey))) return;   // normal typing in the search box
    if (e.key === "ArrowDown") { e.preventDefault(); setActive(active + 1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive(active - 1); }
    else if (search && e.key === "Backspace") { e.preventDefault(); search.value = search.value.slice(0, -1); filter(); }
    else if (search && e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); search.value += e.key; filter(); }
    else if (e.key === "Home" && !search) { e.preventDefault(); setActive(0); }
    else if (e.key === "End" && !search) { e.preventDefault(); setActive(vis.length - 1); }
    else if (e.key === "PageDown") { e.preventDefault(); setActive(active + 8); }
    else if (e.key === "PageUp") { e.preventDefault(); setActive(active - 8); }
    else if (e.key === "Enter" || (e.key === " " && !search)) { e.preventDefault(); if (vis[active]) choose(vis[active]); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(true); }
    else if (e.key === "Tab") { close(false); }
    else if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
      var now = Date.now(); typed = (now - typedAt > 700 ? "" : typed) + e.key.toLowerCase(); typedAt = now;
      for (var i = 0; i < vis.length; i++) { if (vis[i].text.trim().indexOf(typed) === 0) { setActive(i); break; } }
    }
  }
  document.addEventListener("mousedown", function (e) {
    var sel = e.target.closest ? e.target.closest("select") : null;
    if (usable(sel) && e.button === 0) {
      e.preventDefault();
      if (cur === sel) { close(true); return; }
      sel.focus({ preventScroll: true }); open(sel); return;
    }
    // Clicking a select's label: open our list for a label wrapped around the select (the filter pills), else just
    // put the cursor in the box. Without this the browser opens its own list from the label.
    var lab = !sel && e.target.closest ? e.target.closest("label") : null, ctl = lab && lab.control;
    if (usable(ctl) && e.button === 0) {
      e.preventDefault();
      if (cur === ctl) { close(true); return; }
      ctl.focus({ preventScroll: true });
      if (lab.contains(ctl)) open(ctl);
      return;
    }
    if (pop && !pop.contains(e.target)) close(false);
  });
  document.addEventListener("click", function (e) {   // stop the label passing its click on to the select
    var lab = e.target.closest && !e.target.closest("select") ? e.target.closest("label") : null;
    if (lab && usable(lab.control)) e.preventDefault();
  });
  document.addEventListener("keydown", function (e) {
    var sel = e.target;
    if (pop && (sel === cur || (search && sel === search))) { keys(e); return; }
    if (!usable(sel) || pop) return;
    if (e.key === " " || e.key === "Enter" || (e.altKey && (e.key === "ArrowDown" || e.key === "ArrowUp")) || e.key === "F4") {
      e.preventDefault(); open(sel);
    }
  });
  window.addEventListener("resize", function () { close(false); });
  window.addEventListener("scroll", function (e) { if (pop && !pop.contains(e.target)) close(false); }, true);
})();
