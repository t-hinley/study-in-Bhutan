# Security check against the OWASP Top 10 (2025)

Checked December 2026, before the move to the live server. Each point was checked in the code and, where possible,
tried against the running site (with live settings: DJANGO_DEBUG=False).

| # | OWASP 2025 | Result |
|---|---|---|
| A01 | Broken access control | OK |
| A02 | Security misconfiguration | Fixed one point (DEBUG default), rest OK |
| A03 | Software supply chain failures | OK, one library to update when a fix comes out |
| A04 | Cryptographic failures | OK |
| A05 | Injection | OK |
| A06 | Insecure design | OK |
| A07 | Authentication failures | OK |
| A08 | Software or data integrity failures | OK |
| A09 | Security logging and alerting failures | OK, see "Worth doing on the server" |
| A10 | Mishandling of exceptional conditions | OK |

## A01 Broken access control
- Signed out: every admin page (dashboard, enquiries, users, reports, documents) goes to the sign-in page.
- Counsellors see only their own enquiries, ones nobody has yet and ones offered to them. Tried: another counsellor's
  enquiry page, its documents and its hand-over page are "not found", it is not in their list, and posting a change
  to it changes nothing.
- Counsellors can't open Users (403) or Reports (403). "Users" can't be given to staff on the users page (not in
  `AREAS`), so only administrators can make someone an administrator. Nobody can change their own access or switch
  themselves off; the last administrator stays one.
- Student documents (passports etc.) are in `private_media/`, never served by Nginx; downloads go through Django's
  permission check, as an attachment, `no-store`. Hidden colleges' logos and a hidden home video are only for staff.

## A02 Security misconfiguration
- Fixed: `DJANGO_DEBUG` now defaults to off. Before, a missing line in the live `.env` would have run the site in
  debug mode (error details shown to visitors, two-step sign-in off). Now a missing line means live mode, and the site
  will not start on the development secret key. Test: `core/tests/test_settings_safety.py`.
- `manage.py check --deploy`: only "HSTS preload not set" (optional; preload is hard to undo, so left off).
- Headers on every page: Content-Security-Policy (own scripts only, plus Facebook's video script, agreed),
  X-Frame-Options DENY, nosniff, Referrer-Policy, Permissions-Policy, Cross-Origin-Opener-Policy; HSTS one year,
  https redirect, secure cookies; Nginx `server_tokens off`; no Server header from Django.
- The 404 and 500 pages show no code details when debug is off.

## A03 Software supply chain failures
- `pip-audit` on `requirements.txt`: one advisory, Pillow 13.0.0 (CVE-2026-137940, a crash in `ImageMath` with a crafted
  TIFF). This site never uses `ImageMath` and accepts only PNG, JPG and WebP, so it is not affected. No fixed Pillow
  version exists yet: update Pillow when one is released.
- No scripts or fonts from other sites (fonts self-hosted).

## A04 Cryptographic failures
- Passwords: PBKDF2-SHA256, at least 12 characters, not one of the last 5. Backup codes stored as hashes only.
- https everywhere on the live site (HSTS, secure cookies). `.env` is `chmod 600` (DEPLOY_VPS.md).

## A05 Injection
- No raw SQL; Django's ORM everywhere. Templates escape everything; the few `|safe` values are icons written in our
  own code and the QR code made by `segno`.
- The admin JavaScript writes file names with `textContent`, not as HTML. The CSP blocks inline scripts as a second
  line of defence.
- Report CSV cells that start like a formula get a leading `'`. Email headers can't carry new lines (Django blocks it).

## A06 Insecure design
- Enquiry form: CSRF token (a post without one gets 403), a hidden honeypot box, at most 10 a hour per address.
- Uploads are checked by content, not only by name: a script renamed `.png` or `.pdf`, an SVG and an HTML file were
  all refused. Saved under random names. Logos 2 MB, documents 10 MB, video 1 GB.
- The thank-you page only goes back to an address on this site.

## A07 Authentication failures
- Two-step sign-in is compulsory on the live site. Tried: a correct password alone gets into no admin page; it only
  leads to the code step.
- Sign-in pauses after 5 failures for one account or 20 from one address (15 minutes); tried: the right password
  after 7 failures got "429, try again later".
- "Forgot your password?" says the same whether or not the email exists. Sessions end after 30 minutes idle.
- Sign-in with `?next=https://evil.com` goes to the admin, not the other site.
- The admin is at `/adm/`, not the obvious `/admin/` (which answers "not found"); `DJANGO_ADMIN_PATH` can make it
  harder to guess. robots.txt doesn't name it; admin pages carry `noindex, nofollow`. This only cuts down robot
  noise: the real protection is still the password rules, the sign-in pause and compulsory two-step sign-in.

## A08 Software or data integrity failures
- No pickle, `eval` or YAML loading. Exchange rates come from a fixed address set by us; only numbers are kept.
- Airtable (when set up): the server sends enquiry details to a fixed address (api.airtable.com) with a token kept
  only in `.env`; staff notes and documents are never sent. Nothing is read back from Airtable into the website.

## A09 Security logging and alerting failures
- Failed sign-ins, sign-in pauses and form limits are logged (`core` logger, to the service log), report downloads
  are recorded in the admin ("Report downloads"), and enquiry changes are kept in each enquiry's History.

## A10 Mishandling of exceptional conditions
- Mail failures never crash a page; a missing document file gives "not found"; the exchange rate service being down
  keeps the last rates.

## Worth doing on the server (not code)
- Back up the database and `private_media/` (student documents) regularly, and keep the backups private.
- Keep Ubuntu, Nginx and Python packages updated (`pip-audit -r requirements.txt` now and then).
- Optional: fail2ban on the Nginx log for repeated failed sign-ins.
