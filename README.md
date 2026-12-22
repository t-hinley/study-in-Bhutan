# Study in Bhutan

Website for international students who want to study at a college in Bhutan: why Bhutan, study areas (Royal
University of Bhutan's colleges to start with; programs are kept in the admin but not listed), a page per study area
with an enquiry form, living costs, visa notes and FAQs. Enquiries are saved in the admin and emailed to the team. Separate from the SD Education site
(own database, own admin).

## Run it locally
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
DJANGO_DEBUG=True python manage.py migrate
DJANGO_DEBUG=True python manage.py seed_bhutan          # RUB, 9 colleges, 41 programs, FAQs, living costs
DJANGO_DEBUG=True python manage.py createsuperuser
DJANGO_DEBUG=True python manage.py runserver
```
Then open http://127.0.0.1:8000/ and the admin at http://127.0.0.1:8000/admin/. Settings come from `.env`
(copy `.env.example`); never commit `.env`. Emails are printed in the terminal until `EMAIL_HOST` is set.

Tests: `DJANGO_DEBUG=True python manage.py test`

## Editing content (Admin)
- **Programs**: name, level, field, length, yearly fee (US$), intakes, apply-by date, description, entry
  requirements. Tick **Details confirmed** once the college has confirmed the fee, intakes and deadline; until then
  the page says they are being confirmed.
  Intakes: one per line, e.g. `Jul` or `Feb 2027`; add `| open` when applications are open. Each repeats yearly:
  from the 1st of that month it is gone and next year's is shown.
- **Colleges**: universities and colleges ("Part of" a university), short name, town, website, badge colour.
- **Enquiries**: from the apply forms. Status, assigned counsellor and staff notes.
- **FAQs** and **Living costs**: the home page sections.
- Fixed wording (Why Bhutan, How applying works, visa guide link): `core/content.py`.
- Contact details in the footer: `.env` (`BUSINESS_EMAIL`, `BUSINESS_PHONE`, `BUSINESS_ADDRESS`, `SITE_OPERATOR`).

## Going live
See `DEPLOY_VPS.md` (same VPS as the SD sites: Nginx + Gunicorn + PostgreSQL, files in `deploy/`).

## Other
- `prototype/` – the first design (one HTML page). Its student portal kept entries in the browser only.
- Planned later: student portal (accounts, document uploads, application tracking).
