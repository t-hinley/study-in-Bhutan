(function () {
  // Show / hide password buttons: every .authpw box holds one password input and one eye button.
  document.querySelectorAll('.authpw').forEach(function (box) {
    var btn = box.querySelector('.authpweye'), input = box.querySelector('input');
    if (!btn || !input) return;
    btn.addEventListener('click', function () {
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.setAttribute('aria-pressed', show ? 'true' : 'false');
      btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    });
  });

  // Messages: every one gets a close button; success and info messages fade away after 6 seconds (not while hovered),
  // warnings and errors stay until closed (same as SD Education).
  document.querySelectorAll('.authmsgs li').forEach(function (li) {
    var x = document.createElement('button');
    x.type = 'button'; x.className = 'authmsg-x'; x.setAttribute('aria-label', 'Close message'); x.textContent = '\u00d7';
    li.appendChild(x);
    function gone() { li.classList.add('is-gone'); setTimeout(function () { li.remove(); }, 400); }
    x.addEventListener('click', gone);
    if (/\b(error|warning)\b/.test(li.className)) return;
    var timer, left = 6000, start;
    function run() { start = Date.now(); timer = setTimeout(gone, left); }
    li.addEventListener('mouseenter', function () { clearTimeout(timer); left = Math.max(1500, left - (Date.now() - start)); });
    li.addEventListener('mouseleave', run);
    run();
  });
})();

/* Backup codes page: download, copy and print the codes; "Continue" only after ticking that they're saved. */
(function () {
  var box = document.getElementById("codes");
  if (!box) return;
  var text = "Study in Bhutan admin – backup codes for " + box.dataset.account + "\nEach code works once.\n\n" +
    Array.prototype.map.call(box.querySelectorAll("code"), function (c) { return c.textContent; }).join("\n") + "\n";
  document.getElementById("codes-download").addEventListener("click", function () {
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], {type: "text/plain"}));
    a.download = "study-in-bhutan-backup-codes.txt"; document.body.appendChild(a); a.click(); a.remove();
  });
  document.getElementById("codes-copy").addEventListener("click", function () {
    var btn = this;
    navigator.clipboard.writeText(text).then(function () { btn.textContent = "Copied"; });
  });
  document.getElementById("codes-print").addEventListener("click", function () { window.print(); });
  var tick = document.getElementById("codes-saved"), go = document.getElementById("codes-continue");
  tick.addEventListener("change", function () {
    go.classList.toggle("is-disabled", !tick.checked); go.setAttribute("aria-disabled", String(!tick.checked));
  });
  go.addEventListener("click", function (e) { if (!tick.checked) { e.preventDefault(); tick.focus(); } });
})();
