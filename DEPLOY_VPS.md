# Deploying on the GoDaddy VPS (Ubuntu + Nginx), next to SD Travels, SD Commercial and SD Education

For the server that already runs SD Travels and the other SD sites with **Nginx on Ubuntu**. Study in Bhutan
is added as a separate site: its own folder (`/srv/studyinbhutan`), its own Python environment, its own
Nginx file and its own SSL certificate. **No file of the other sites is changed.**

Address used below: **`www.YOUR-DOMAIN`** (and `YOUR-DOMAIN`). Replace `YOUR-DOMAIN` everywhere with the real
name, e.g. `studyinbhutan.com`, and also in `deploy/nginx-studyinbhutan.conf`.

```
visitor ─► Nginx (ports 80/443)
             ├─ SD Travels / other SD sites   ─► unchanged
             └─ YOUR-DOMAIN ─► /run/studyinbhutan/gunicorn.sock ─► Django (Study in Bhutan) ─► PostgreSQL
```

Type commands one block at a time. Lines starting with `#` are explanations, not commands.

---

## Step 0 – Before you start

1. GoDaddy → **Servers → Manage → Snapshots → take a snapshot** (lets you undo everything).
2. DNS for the domain (at the company where it is registered → DNS → Add record):

   | Type | Name | Value | TTL |
   |---|---|---|---|
   | `A` | `@` | the server's IP address | 1 hour |
   | `CNAME` | `www` | `YOUR-DOMAIN` | 1 hour |

   Both names must reach the server before Step 9 – check with `ping YOUR-DOMAIN` (it should show the server's IP).
3. Log in: `ssh sdadmin@YOUR-SERVER-IP`

## Step 1 – Look before changing anything (read-only)

```bash
nginx -v
ls /etc/nginx/sites-enabled/
python3 --version
free -h
sudo ufw status
```

- `python3 --version` must be **3.10 or newer**.
- `sudo ufw status`: if it says `active`, make sure `Nginx Full` (or 80 and 443) is listed as ALLOW.
  If only `Nginx HTTP` is allowed, run `sudo ufw allow 'Nginx Full'`.
- Note the file names in `sites-enabled` – those are the existing sites; do not edit them.

## Step 1b – "Coming soon" page (optional, until you launch)

Once the domain points to the server, Nginx shows "404 Not Found" for it until a site is set up. To show a
"Coming soon" page instead (logo, a short message, email and phone; plain files, no Django or database), after
Step 3 (the code is in `/srv/studyinbhutan`). Replace `studyinbhutan.com` with your domain:

```bash
sudo mkdir -p /var/www/studyinbhutan-soon
sudo cp /srv/studyinbhutan/deploy/coming-soon/* /var/www/studyinbhutan-soon/
sudo cp /srv/studyinbhutan/deploy/nginx-coming-soon.conf /etc/nginx/sites-available/studyinbhutan-soon
sudo sed -i 's/YOUR-DOMAIN/studyinbhutan.com/g' /etc/nginx/sites-available/studyinbhutan-soon
sudo ln -s /etc/nginx/sites-available/studyinbhutan-soon /etc/nginx/sites-enabled/studyinbhutan-soon
sudo nginx -t
```

Only if it says `syntax is ok` and `test is successful`:

```bash
sudo systemctl reload nginx
sudo certbot --nginx -d studyinbhutan.com -d www.studyinbhutan.com
```

(choose **Redirect** if asked). The page now opens with a padlock at https://studyinbhutan.com, and every address on
the domain shows it.

**Launch day** (after Steps 4-7, with the real site's Nginx file made in Step 8 but not yet linked): only one of
the two files may be switched on at a time, because both answer for the same domain.

```bash
sudo rm /etc/nginx/sites-enabled/studyinbhutan-soon
sudo ln -s /etc/nginx/sites-available/studyinbhutan /etc/nginx/sites-enabled/studyinbhutan
sudo nginx -t
```

Only if the test is successful:

```bash
sudo systemctl reload nginx
sudo certbot --nginx -d studyinbhutan.com -d www.studyinbhutan.com
```

Certbot finds the certificate it already has: choose **Attempt to reinstall this existing certificate**, then
**Redirect**. To go back to the coming soon page, swap the two links the other way round and reload Nginx.

## SD Education's Coming soon page on sdeducation.co

`sdeducation.co` belongs to SD Education. Until its website is on the server it shows SD Education's own
Coming soon page (`deploy/sdeducation-soon/`: logo, name, tagline, no contact details), using the Coming soon
Nginx file and certificate already made for it:

```bash
sudo mkdir -p /var/www/sdeducation-soon
sudo cp /srv/studyinbhutan/deploy/sdeducation-soon/* /var/www/sdeducation-soon/
sudo sed -i 's#/var/www/studyinbhutan-soon#/var/www/sdeducation-soon#' /etc/nginx/sites-available/studyinbhutan-soon
sudo nginx -t
```

Only if the test is successful: `sudo systemctl reload nginx`.

## Step 2 – Install the tools (does not touch existing sites)

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip git certbot python3-certbot-nginx postgresql
```

(Only `apt install`; do **not** run `apt upgrade` now – do system upgrades at a separate, quiet time.
If SD Education already runs on this server, PostgreSQL is installed and the command just skips it.)

## Step 2b – Database (PostgreSQL)

The site gets its own database and its own database user, separate from the other sites.
Make a strong password first and copy it:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
```

```bash
sudo -u postgres psql -c "CREATE USER studyinbhutan_user WITH PASSWORD 'PASTE-PASSWORD-HERE';"
sudo -u postgres psql -c "CREATE DATABASE studyinbhutan OWNER studyinbhutan_user;"
```

PostgreSQL only listens on the server itself (127.0.0.1), so the database can't be reached from the internet.

## Step 3 – Download the website code

```bash
sudo mkdir -p /srv/studyinbhutan
sudo chown sdadmin:sdadmin /srv/studyinbhutan
git clone https://github.com/t-hinley/study-in-Bhutan.git /srv/studyinbhutan
cd /srv/studyinbhutan
```


## Step 4 – Python environment and packages

```bash
cd /srv/studyinbhutan
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
```

## Step 5 – Settings file (`.env`)

```bash
cp .env.example .env
chmod 600 .env
.venv/bin/python -c "import secrets; print(secrets.token_urlsafe(50))"
nano .env
```

Copy the long random text from the third command. In `nano`, set these lines (use the arrow keys;
save with **Ctrl+O, Enter**, exit with **Ctrl+X**):

```
DJANGO_SECRET_KEY=<the long random text>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=YOUR-DOMAIN,www.YOUR-DOMAIN
DJANGO_CSRF_TRUSTED_ORIGINS=https://YOUR-DOMAIN,https://www.YOUR-DOMAIN
SITE_URL=https://www.YOUR-DOMAIN
DJANGO_BEHIND_PROXY=True
```

**Database** (the password from Step 2b; remove the `#` at the start of these lines):

```
DB_NAME=studyinbhutan
DB_USER=studyinbhutan_user
DB_PASSWORD=<the database password>
DB_HOST=127.0.0.1
DB_PORT=5432
```

Without `DB_NAME` the site uses a simple SQLite file (`db.sqlite3`) instead – fine on your own computer,
but use PostgreSQL on the server.

**Contact details** shown on the site (anything left empty is hidden):

```
BUSINESS_PHONE=+975 17 000 000
BUSINESS_EMAIL=info@YOUR-DOMAIN
BUSINESS_ADDRESS=Thimphu, Bhutan
SITE_OPERATOR=SD Education Pty Ltd
```

**Email** (enquiry notifications). Use the SMTP details of the mailbox that should send them:

| Mailbox hosted at | EMAIL_HOST | EMAIL_PORT |
|---|---|---|
| Microsoft 365 / GoDaddy Microsoft email | `smtp.office365.com` | `587` |
| Google Workspace (use an App Password) | `smtp.gmail.com` | `587` |
| Other provider | from the provider's "SMTP settings" page | usually `587` |

Example for a Google Workspace mailbox (App Password from
<https://myaccount.google.com/apppasswords>, 2-Step Verification must be on):

```
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=info@your-domain.com.au
EMAIL_HOST_PASSWORD=<16-character App Password, no spaces>
DEFAULT_FROM_EMAIL=Study in Bhutan Website <info@your-domain.com.au>
ENQUIRY_NOTIFICATION_EMAILS=info@your-domain.com.au
```

Students also get a short "we have your enquiry" email (switch off with `STUDENT_CONFIRMATION_EMAILS=False`).

## Step 6 – Database, styles, admin account

```bash
cd /srv/studyinbhutan
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py seed_bhutan
.venv/bin/python manage.py check --deploy
```

`seed_bhutan` adds Royal University of Bhutan, its nine colleges and what they offer, the FAQs and the living
costs (safe to run again). Then open each college in **Admin → Colleges** and check its **What you can study here**
ticks and intakes against the college's website.

`check --deploy` should show only one warning, `security.W021` (HSTS preload not set). That one is expected and
left off on purpose: getting a domain off the browsers' preload list takes months. HTTPS, HSTS, secure cookies and
the other security headers are on.

College logos uploaded in the admin are saved in `/srv/studyinbhutan/private_media/logos/` (made automatically;
another folder can be set with `DJANGO_MEDIA_ROOT` in `.env`). Django shows them itself, so Nginx needs no extra
setting for them, only `client_max_body_size 12m` (in `deploy/nginx-studyinbhutan.conf`) so a 2 MB logo or a 10 MB
student document can be sent. Student documents (admin enquiry page, "Documents") are saved in
`/srv/studyinbhutan/private_media/documents/` under random names and downloaded only through the admin.
Back this folder up together with the database (it holds students' passports and transcripts: keep backups private).
The uploaded home page video (Admin → Home page video, up to 1 GB) is saved in `private_media/videos/` and sent by
Nginx itself (the internal `/protected-media/videos/` location in `deploy/nginx-studyinbhutan.conf`, after Django has
checked it is shown); the admin's Home page video address has its own 1100 MB upload limit there (and Gunicorn's `--timeout 180` gives it time to save a large file).

## Step 7 – Run the app as a service (starts automatically after reboots)

```bash
sudo cp /srv/studyinbhutan/deploy/studyinbhutan.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now studyinbhutan
systemctl status studyinbhutan --no-pager
```

It should say **active (running)**. If not: `sudo journalctl -u studyinbhutan -n 50 --no-pager`.

## Step 8 – Add the site to Nginx

Copy the file, then put your domain into the copy (replace `studyinbhutan.com` with your real domain, without
`www`; the repository's own file keeps the `YOUR-DOMAIN` placeholder):

```bash
sudo cp /srv/studyinbhutan/deploy/nginx-studyinbhutan.conf /etc/nginx/sites-available/studyinbhutan
sudo sed -i 's/YOUR-DOMAIN/studyinbhutan.com/g' /etc/nginx/sites-available/studyinbhutan
grep -n server_name /etc/nginx/sites-available/studyinbhutan
```

The last line should show your domain and its `www.` name.

If the "Coming soon" page is on (Step 1b), don't link this file yet: follow **Launch day** in Step 1b instead.

```bash
sudo ln -s /etc/nginx/sites-available/studyinbhutan /etc/nginx/sites-enabled/studyinbhutan
sudo nginx -t
```

**Only if** `nginx -t` says `syntax is ok` and `test is successful`:

```bash
sudo systemctl reload nginx
```

If `nginx -t` shows an error, do **not** reload; remove the link with
`sudo rm /etc/nginx/sites-enabled/studyinbhutan` and send the error message for help.
(`reload` keeps SD Travels running; never use `restart` or `stop` for this.)

Now `http://YOUR-DOMAIN` redirects to https, which will work after Step 9.

## Step 9 – Free SSL certificate (https)

```bash
sudo certbot --nginx -d YOUR-DOMAIN -d www.YOUR-DOMAIN
```

- Enter an email for renewal notices and agree to the terms.
- If asked about redirecting, choose **Redirect**.
- Certbot only edits the Study in Bhutan Nginx file and renews automatically.

Open **https://YOUR-DOMAIN** and **https://YOUR-DOMAIN/adm/** – the site and admin
login should load with a padlock. Also open the SD Travels site to confirm it is unchanged.

## Step 10 – Two-step login for the admin (always on)

Two-step login is compulsory on the live site: there is nothing to switch on, and it can't be switched off.

1. Make sure every admin user has their email address filled in (Users) – they can then sign in with it.
2. Have an authenticator app ready on your phone before your first sign-in.
3. At their first sign-in, each person scans a QR code with an authenticator app (Google Authenticator,
   Microsoft Authenticator or Authy) and enters the code. From then on every sign-in asks for a code.
4. Lost phone: an administrator deletes the person's entry under **Authenticator apps**, or on the server:
   `cd /srv/studyinbhutan && .venv/bin/python manage.py reset_two_step USERNAME_OR_EMAIL`.
   If the only administrator loses their phone, use that command.

## Step 10b – Airtable copy of enquiries (optional, when ready)

Follow `AIRTABLE_GUIDE.md`: make the table, add `AIRTABLE_TOKEN` and `AIRTABLE_BASE_ID` to `.env`, restart, run
`.venv/bin/python manage.py sync_airtable`. Then have failed copies resent every 15 minutes (`crontab -e` as the
user that runs the site):

```
*/15 * * * * cd /srv/studyinbhutan && .venv/bin/python manage.py sync_airtable >/dev/null 2>&1
```

## Step 11 – Final checks

- [ ] https://YOUR-DOMAIN opens with a padlock on desktop and phone.
- [ ] `https://www.YOUR-DOMAIN` also opens with a padlock.
- [ ] Open a study area, send its enquiry form → "Thank you" → the team email and the student email arrive →
      the enquiry is in **Admin → Enquiries** (`https://YOUR-DOMAIN/adm/`).
- [ ] SD Travels and SD Commercial still work normally.
- [ ] Delete the test enquiry afterwards.

---

## Updating the site later

```bash
bash /srv/studyinbhutan/deploy/update.sh
```

It downloads the latest code, installs packages, updates the database and styles, and restarts the
app. Take a snapshot first for bigger updates.

## Adding another domain name later (e.g. `newdomain.com.au`)

1. DNS for the new domain: `A` record `@` → server IP, `CNAME` `www` → `@`.
2. `sudo nano /etc/nginx/sites-available/studyinbhutan` → on the `server_name` line add
   `newdomain.com.au www.newdomain.com.au` → `sudo nginx -t` → `sudo systemctl reload nginx`.
3. `sudo certbot --nginx -d YOUR-DOMAIN -d www.YOUR-DOMAIN -d newdomain.com.au -d www.newdomain.com.au`
4. `.env`: add the new names to `DJANGO_ALLOWED_HOSTS` and their `https://` versions to
   `DJANGO_CSRF_TRUSTED_ORIGINS`; set `SITE_URL` to the main address.
5. `sudo systemctl restart studyinbhutan`

## Useful commands

| Task | Command |
|---|---|
| Is the site running? | `systemctl status studyinbhutan --no-pager` |
| Restart the site | `sudo systemctl restart studyinbhutan` |
| App errors (last 50 lines) | `sudo journalctl -u studyinbhutan -n 50 --no-pager` |
| Nginx errors for this site | `sudo tail -n 50 /var/log/nginx/studyinbhutan.error.log` |
| Test Nginx config | `sudo nginx -t` |
| Back up the database | `sudo -u postgres pg_dump -Fc studyinbhutan > ~/studyinbhutan-db-$(date +%F).dump` |
| Back up the college logos | `tar czf ~/studyinbhutan-logos-$(date +%F).tgz -C /srv/studyinbhutan private_media` |
| Open the database | `sudo -u postgres psql studyinbhutan` |

### Admin address (`/adm/`)

The admin is at **https://YOUR-DOMAIN/adm/** (`/admin/` answers "not found"). The Nginx file has a location for the
Home page video upload at the same address. After the update that moved it (December 2026), change the live file
once (this edits only that one line):

```bash
sudo sed -i 's#location /admin/core/homevideo/#location /adm/core/homevideo/#' /etc/nginx/sites-available/studyinbhutan
```

```bash
sudo nginx -t
```

Only if it says `syntax is ok` and `test is successful`:

```bash
sudo systemctl reload nginx
```

To use another address, set `DJANGO_ADMIN_PATH=your-address` in `.env` (letters, digits, - and _), change `/adm/`
in that Nginx line the same way, reload Nginx and run `bash deploy/update.sh`.

### Delete an enquiry (only when you really must)

The admin has no way to delete an enquiry, on purpose. Find its number in the admin address
(`/adm/core/enquiry/<number>/change/`), take a database backup (above), then:

```
cd /srv/studyinbhutan && .venv/bin/python manage.py shell -c "from core.models import Enquiry; print(Enquiry.objects.get(pk=NUMBER).delete())"
```

Its documents, History and files go with it. A copy in Airtable (if set up) stays: delete that row in Airtable.

## Troubleshooting

| Problem | Fix |
|---|---|
| **502 Bad Gateway** | The app is not running: check `systemctl status studyinbhutan` and the journal command above. |
| **Bad Request (400)** | The name is missing from `DJANGO_ALLOWED_HOSTS` in `.env`; fix and restart. |
| **CSRF error on forms/admin** | `DJANGO_CSRF_TRUSTED_ORIGINS` must contain `https://YOUR-DOMAIN`; restart. |
| Pages without styling | `cd /srv/studyinbhutan && .venv/bin/python manage.py collectstatic --noinput` |
| Certbot fails | DNS must point to this server and port 80 must be open (`sudo ufw status`). |
| "Forgot your password?" email never arrives | The account must have that email address (Users → the user → Email address). Test sending with `cd /srv/studyinbhutan && .venv/bin/python manage.py sendtestemail you@example.com`, and check `sudo journalctl -u studyinbhutan -n 50 --no-pager` for "Failed to send password reset email". Check the spam folder. |
| No emails | Check `EMAIL_` settings; GoDaddy may block port 25, so use 587 (or 465 with `EMAIL_USE_SSL=True`, `EMAIL_USE_TLS=False`). |
| Undo everything | `sudo rm /etc/nginx/sites-enabled/studyinbhutan && sudo systemctl reload nginx && sudo systemctl disable --now studyinbhutan` – or restore the snapshot. |
