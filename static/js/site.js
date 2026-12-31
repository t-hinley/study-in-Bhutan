// Study in Bhutan: small page helpers (no inline scripts: the Content-Security-Policy blocks them).
document.documentElement.classList.add("js");
document.addEventListener("DOMContentLoaded", function () {
  // Home page video: nothing loads from Facebook until play is pressed; then Facebook's player replaces the cover.
  // Home page video. Both sources share our pause/end panel (data-vpanel): Resume / Watch from the start, or Watch
  // again, so nothing else is ever suggested. Uploaded video: our cover starts the <video>. Facebook link: nothing
  // loads from Facebook until play is pressed; then Facebook's script draws its player and tells us when it pauses
  // or ends, and our panel covers Facebook's "More in Video" suggestions. If its script can't load, its plain player
  // is used instead (no panel).
  function videoPanel(frame, api) {
    var panel = frame.querySelector("[data-vpanel]");
    if (!panel) return { show: function () {}, hide: function () {} };
    var title = panel.querySelector("[data-vpanel-title]"), resume = panel.querySelector("[data-vresume]"),
        resumeText = panel.querySelector("[data-vresume-text]"), restart = panel.querySelector("[data-vrestart]"), ended = false;
    resume.addEventListener("click", function () { panel.hidden = true; if (ended) api.restart(); else api.play(); });
    restart.addEventListener("click", function () { panel.hidden = true; api.restart(); });
    return {
      show: function (end) {
        ended = !!end; title.textContent = end ? "Thanks for watching" : "Paused";
        resumeText.textContent = end ? "Watch again" : "Resume"; restart.hidden = !!end;
        panel.hidden = false; resume.focus({ preventScroll: true });
      },
      hide: function () { panel.hidden = true; }
    };
  }
  document.querySelectorAll("[data-vplayer]").forEach(function (frame) {
    var video = frame.querySelector("video"), start = frame.querySelector("[data-vstart]");
    if (!video || !start) return;
    frame.classList.add("is-js");
    var panel = videoPanel(frame, {
      play: function () { video.play(); },
      restart: function () { video.currentTime = 0; video.play(); }
    });
    start.addEventListener("click", function () {
      video.preload = "auto"; start.remove(); video.play(); video.focus({ preventScroll: true });
    });
    video.addEventListener("pause", function () { if (!video.ended && !video.seeking) panel.show(false); });
    video.addEventListener("ended", function () { panel.show(true); });
    video.addEventListener("play", function () { panel.hide(); });
  });
  var fbLoading = null;
  function loadFacebook() {
    if (window.FB && window.FB.XFBML) return Promise.resolve(window.FB);
    if (fbLoading) return fbLoading;
    fbLoading = new Promise(function (resolve, reject) {
      window.fbAsyncInit = function () {
        window.FB.init({ xfbml: false, version: "v21.0" });
        resolve(window.FB);
      };
      var sc = document.createElement("script");
      sc.src = "https://connect.facebook.net/en_GB/sdk.js"; sc.async = true; sc.crossOrigin = "anonymous";
      sc.onerror = reject; document.body.appendChild(sc);
      setTimeout(function () { reject(new Error("timeout")); }, 8000);
    });
    return fbLoading;
  }
  // YouTube home page video: our cover until play is pressed, then YouTube's privacy-enhanced player in the frame.
  document.querySelectorAll("a[data-ytvideo]").forEach(function (link) {
    link.addEventListener("click", function (e) {
      var src = link.getAttribute("data-ytvideo");
      if (!/^https:\/\/www\.youtube-nocookie\.com\/embed\/[A-Za-z0-9_-]{11}\?/.test(src)) return;   // follow the link instead
      e.preventDefault();
      var f = document.createElement("iframe");
      f.src = src; f.title = link.getAttribute("data-yttitle") || "Video";
      f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
      f.referrerPolicy = "strict-origin-when-cross-origin";
      link.replaceWith(f); f.focus();
    });
  });
  document.querySelectorAll("a[data-fbvideo]").forEach(function (link) {
    link.addEventListener("click", function (e) {
      var src = link.getAttribute("data-fbvideo"), href = link.getAttribute("data-fbhref"),
          frame = link.closest("[data-fbplayer]");
      if (!/^https:\/\/www\.facebook\.com\/plugins\/video\.php\?/.test(src) || !frame) return;   // follow the link instead
      e.preventDefault();
      if (link.getAttribute("aria-busy")) return;
      link.setAttribute("aria-busy", "true");
      function plainPlayer() {   // Facebook's plain player, as before (its own suggestions show when paused)
        var f = document.createElement("iframe");
        f.src = src; f.title = link.getAttribute("data-fbtitle") || "Video";
        f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
        link.replaceWith(f); f.focus();
      }
      loadFacebook().then(function (FB) {
        var id = "fbv" + Date.now(), box = document.createElement("div");
        box.className = "fb-video whyvid-fb"; box.id = id;
        box.setAttribute("data-href", href); box.setAttribute("data-autoplay", "true");
        box.setAttribute("data-allowfullscreen", "true"); box.setAttribute("data-show-text", "false");
        box.setAttribute("data-width", String(Math.round(frame.clientWidth)));
        var ready = false, started = false, done = setTimeout(function () { if (!ready) { box.remove(); plainPlayer(); } }, 8000);
        // One click, not two: the browser lets Facebook's frame start with sound only if the frame is allowed to
        // autoplay (our click counts for it). Facebook's script makes its frame without that, so we add it and load
        // the frame again straight away, before anything has played.
        var watch = new MutationObserver(function () {
          var f = box.querySelector("iframe");
          if (!f || f.getAttribute("data-sd-allow")) return;
          f.setAttribute("data-sd-allow", "1");
          if (!/autoplay/.test(f.getAttribute("allow") || "")) {
            f.setAttribute("allow", "autoplay; encrypted-media; picture-in-picture; fullscreen");
            if (f.src) f.src = f.src;
          }
          watch.disconnect();
        });
        watch.observe(box, { childList: true, subtree: true, attributes: true, attributeFilter: ["src"] });
        FB.Event.subscribe("xfbml.ready", function (msg) {
          if (msg.type !== "video" || msg.id !== id || ready) return;
          ready = true; clearTimeout(done);
          var player = msg.instance;
          var panel = videoPanel(frame, {
            play: function () { player.play(); },
            restart: function () { player.seek(0); player.play(); }
          });
          player.subscribe("paused", function () { panel.show(false); });
          player.subscribe("finishedPlaying", function () { panel.show(true); });
          player.subscribe("startedPlaying", function () { started = true; panel.hide(); });
          link.remove();
          setTimeout(function () { if (!started) player.play(); }, 300);   // in case autoplay didn't start it
        });
        frame.insertBefore(box, link);
        FB.XFBML.parse(frame);
      }).catch(plainPlayer);
    });
  });
  // Small screens: the top menu folds into a button (decided). Opens and closes the panel; Escape, a click outside or
  // choosing a link closes it.
  document.querySelectorAll("nav.top").forEach(function (nav) {
    var btn = nav.querySelector("[data-menubtn]"), links = nav.querySelector(".links");
    if (!btn || !links) return;
    btn.hidden = false;
    nav.classList.add("has-menu");
    function set(open) {
      nav.classList.toggle("menu-open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    }
    btn.addEventListener("click", function () { set(!nav.classList.contains("menu-open")); });
    links.addEventListener("click", function (e) { if (e.target.closest("a")) set(false); });
    document.addEventListener("click", function (e) { if (!nav.contains(e.target)) set(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && nav.classList.contains("menu-open")) { set(false); btn.focus(); }
    });
  });
  // Home search card: Enter on a closed box sends the search once a study area is chosen. With none chosen, Enter on
  // the study area box opens its list (dropdown.js); on the level box it sends, so the browser asks for a study area.
  document.querySelectorAll("form[data-search-enter]").forEach(function (form) {
    var field = form.querySelector("select[name=field]");
    form.addEventListener("keydown", function (e) {
      var t = e.target;
      if (e.key !== "Enter" || t.tagName !== "SELECT" || t.getAttribute("aria-expanded") === "true") return;
      if (!field.value && t === field) return;
      e.preventDefault(); e.stopPropagation();
      if (form.requestSubmit) form.requestSubmit(); else if (form.reportValidity()) form.submit();
    });
  });
  // Top menu "Programme" dropdown: the label opens and closes its list (hover and focus also open it on wide screens,
  // in CSS); Escape or a click outside closes it. After a click closes it, .is-shut keeps it shut while the pointer
  // is still over it.
  document.querySelectorAll("[data-navdd]").forEach(function (dd) {
    var btn = dd.querySelector(".navdd-btn");
    function set(open) {
      dd.classList.toggle("is-open", open);
      dd.classList.toggle("is-shut", !open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    }
    btn.addEventListener("click", function () { set(!dd.classList.contains("is-open")); });
    dd.addEventListener("mouseleave", function () { if (!dd.contains(document.activeElement)) dd.classList.remove("is-shut"); });
    dd.addEventListener("focusout", function (e) {
      if (!dd.contains(e.relatedTarget)) { dd.classList.remove("is-open", "is-shut"); btn.setAttribute("aria-expanded", "false"); }
    });
    document.addEventListener("click", function (e) { if (!dd.contains(e.target) && dd.classList.contains("is-open")) set(false); });
    dd.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && (dd.classList.contains("is-open") || dd.contains(document.activeElement))) {
        e.stopPropagation(); set(false); btn.focus();
      }
    });
  });
  // Rough monthly costs: currency buttons show each amount in the chosen currency (worked out on the server); the
  // choice is kept in this browser. Nu. (the first) needs no rate note.
  document.querySelectorAll("[data-costs]").forEach(function (box) {
    var bar = box.querySelector("[data-cur-bar]");
    if (!bar) return;
    var btns = bar.querySelectorAll("[data-cur]"), name = box.querySelector("[data-cur-name]"),
        note = box.querySelector("[data-cur-rate]"), first = btns[0].getAttribute("data-cur");
    function show(code) {
      var btn = bar.querySelector('[data-cur="' + code + '"]');
      if (!btn) { btn = btns[0]; code = first; }
      btns.forEach(function (b) { b.setAttribute("aria-pressed", b === btn ? "true" : "false"); });
      box.querySelectorAll("[data-amt]").forEach(function (a) { a.hidden = a.getAttribute("data-amt") !== code; });
      if (name) name.textContent = btn.getAttribute("data-cur-label");
      if (note) note.hidden = code === first || code === "INR";
    }
    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        var code = b.getAttribute("data-cur");
        show(code);
        try { localStorage.setItem("sib-currency", code); } catch (e) { /* private mode */ }
      });
    });
    var saved = null;
    try { saved = localStorage.getItem("sib-currency"); } catch (e) { /* private mode */ }
    bar.hidden = false;
    show(saved || first);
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

/* Home photo slideshow (design B, decided): moves on by itself every 3 seconds (a video slide: as long as its video, at most 30 seconds) (no buttons, arrows or dots, decided).
   A video slide plays muted from the start and moves on when it ends (at most 30 seconds). Each later photo or video
   loads one slide ahead; it waits while the tab is hidden or someone is using the search card under it. It runs on every device,
   also those set to reduce motion (decided: visitors can't be asked to change that setting). */
(function () {
  var hero = document.querySelector("[data-hero-slides]");
  if (!hero) return;  // runs on every device, whatever its "reduce motion" setting (decided)
  var media = hero.querySelectorAll(".hs-img"), texts = hero.querySelectorAll(".hs-text");
  var n = Math.min(media.length, texts.length), cur = 0, MS = 3000, FIRST_MS = 5000, MAX_VIDEO = 30000, timer = null;
  if (n < 2) return;
  function isVideo(el) { return el.tagName === "VIDEO"; }
  function load(i) {
    var el = media[i % n];
    if (el.dataset.src && !el.getAttribute("src")) {
      if (isVideo(el)) { if (el.dataset.poster) el.poster = el.dataset.poster; el.preload = "auto"; el.src = el.dataset.src; el.load(); }
      else el.src = el.dataset.src;
    }
    return el;
  }
  function ready(el) { return isVideo(el) ? el.readyState >= 3 : (el.complete && el.naturalWidth > 0); }
  function busy() { return document.hidden || !!(document.activeElement && document.activeElement.closest(".hsearch .search")); }
  function show(next) {
    var old = media[cur];
    old.classList.remove("is-on");
    texts[cur].classList.remove("is-on"); texts[cur].setAttribute("aria-hidden", "true");
    if (isVideo(old)) { old.onended = null; setTimeout(function () { old.pause(); }, 900); }  // its late "ended" must not skip this slide
    media[next].classList.add("is-on"); texts[next].classList.add("is-on"); texts[next].removeAttribute("aria-hidden");
    hero.classList.toggle("is-plain", !texts[next].textContent.trim());  // no words over it: no shading
    cur = next; load(cur + 1);
    var el = media[cur], ms = cur === 0 ? FIRST_MS : MS;  // the home page's own photo stays 5 s (decided)
    if (isVideo(el)) {
      // the video's own end moves on; the timer is only a back-up (a little longer, as playback starts a moment late)
      ms = isFinite(el.duration) && el.duration > 0 ? Math.min(el.duration * 1000 + 1500, MAX_VIDEO) : MAX_VIDEO;
      try { el.currentTime = 0; } catch (e) {}
      var p = el.play(); if (p && p.catch) p.catch(function () {});
      el.onended = function () { el.onended = null; if (media[cur] === el) { clearTimeout(timer); tick(); } };
    }
    clearTimeout(timer); timer = setTimeout(tick, ms);
  }
  function tick() {
    var next = (cur + 1) % n, tries = 0;
    while (media[next].dataset.failed && tries++ < n) next = (next + 1) % n;  // a photo or video that didn't load is skipped
    var el = load(next);
    if (!busy() && !ready(el) && (el.dataset.waits = (+el.dataset.waits || 0) + 1) > 20) { el.dataset.failed = "1"; tick(); return; }  // too slow: skip it
    if (busy() || !ready(el)) { clearTimeout(timer); timer = setTimeout(tick, 1000); return; }  // try again shortly
    show(next);
  }
  Array.prototype.forEach.call(media, function (el, i) { if (i) el.addEventListener("error", function () { el.dataset.failed = "1"; }); });
  document.addEventListener("visibilitychange", function () {
    var el = media[cur]; if (isVideo(el)) { if (document.hidden) el.pause(); else { var p = el.play(); if (p && p.catch) p.catch(function () {}); } }
  });
  load(1); timer = setTimeout(tick, FIRST_MS);
})();


/* Home "Why choose Bhutan": each point is typed out, heading first, when the section scrolls into view (decided,
   December 2026; the intro paragraph stays as it is). Each letter becomes its own span, already in place but invisible,
   so the layout never moves; a whole copy stays for screen readers. When a point is done its plain text comes back. */
(function () {
  var box = document.querySelector("[data-typewriter]");
  if (!box || !("IntersectionObserver" in window)) return;
  var parts = [];
  box.querySelectorAll(".fact").forEach(function (card, i) {
    [card.querySelector("b"), card.querySelector(".fact-t")].forEach(function (el, j) {
      if (!el) return;
      var text = el.textContent, sr = document.createElement("span"), vis = document.createElement("span");
      sr.className = "sr-only"; sr.textContent = text;
      vis.setAttribute("aria-hidden", "true");
      Array.prototype.forEach.call(text, function (ch) {
        var c = document.createElement("span"); c.className = "tw-c"; c.textContent = ch; vis.appendChild(c);
      });
      el.textContent = ""; el.appendChild(sr); el.appendChild(vis);
      parts.push({ el: el, text: text, chars: vis.children, card: i, ms: j ? 9 : 25 });
    });
  });
  function type(part, done) {
    var k = 0, n = part.chars.length;
    (function step() {
      if (k >= n) { part.el.textContent = part.text; done(); return; }  // plain text again (hyphens, copy and paste)
      part.chars[k].classList.add("is-on"); k++;
      setTimeout(step, part.ms);
    })();
  }
  var cards = {};
  parts.forEach(function (p) { (cards[p.card] = cards[p.card] || []).push(p); });
  var els = box.querySelectorAll(".fact");
  // each point starts when it comes into view; points that come into view together start a moment apart
  var io = new IntersectionObserver(function (es) {
    var batch = 0;
    es.forEach(function (e) {
      if (!e.isIntersecting) return;
      io.unobserve(e.target);
      var list = cards[Array.prototype.indexOf.call(els, e.target)] || [];
      setTimeout(function () {
        (function next(m) { if (m < list.length) type(list[m], function () { next(m + 1); }); })(0);
      }, batch++ * 250);
    });
  }, { threshold: 0.5 });
  els.forEach(function (el) { io.observe(el); });
})();
