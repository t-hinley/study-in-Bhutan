# Airtable – copy of every enquiry (Study in Bhutan)

Every enquiry is **saved on the website first**, then a **copy goes to one row in Airtable**. The same row is
updated when the enquiry's **stage or counsellor** changes: from the enquiry page, the list's Stage box,
"Take on this enquiry", hand-overs or the admin. If Airtable can't be reached, the student and the counsellor
notice nothing; the enquiry is marked **Failed** and sent again later.

Only enquiry details and progress are sent. **Staff notes, documents, hand-over notes and History never leave
the website.** The Privacy page mentions Airtable once it is set up.

It works the same way as SD Education's Airtable copy, but uses **its own table** (`Study in Bhutan enquiries`),
because the columns are different. It can sit in the same Airtable base as SD Education's `Enquiries` table.

---

## 1. Create the table (Airtable)

1. In <https://airtable.com>, either open an existing base and add a table, or **Create** a new base.
   **Import / Start with data** → **CSV file** → upload `deploy/airtable/Study in Bhutan enquiries.csv`
   from this project. It creates every column with the exact name.
2. The **table tab** must be named exactly `Study in Bhutan enquiries` (or set `AIRTABLE_TABLE` to its name).
3. Set the column types (column **▾** → **Edit field**):

| Column | Type |
|---|---|
| Name | Single line text (keep it first) |
| Email | Email |
| Mobile | Phone number |
| Country of Residence, Citizenship, Study Area, Study Level, Stage | Single select (new options are added automatically) |
| Highest Qualification, English Test, Counsellor | Single line text |
| Message | Long text |
| Received | Date → **Include time** → time zone **Asia/Thimphu** |
| Website ID | Number → Integer |

4. Delete the example row and any extra columns Airtable added itself. **Don't rename the columns.**
   You may add your own columns (e.g. "Intake", "Fees paid"); the website leaves them alone.
5. **TEST copy:** make a second table or base for testing (e.g. `Study in Bhutan enquiries – TEST` in a TEST base).
   Your computer uses TEST, the live site the real one, so test enquiries never mix with real ones.

## 2. Base ID and token (Airtable)

- **Base ID**: open the base; the browser address is `https://airtable.com/appXXXXXXXXXXXXXX/tbl…/viw…`.
  The part starting with `app` is the Base ID (pasting the full address also works).
- **Token**: <https://airtable.com/create/tokens> → **Create new token** → name `Study in Bhutan website` →
  scopes `data.records:read` and `data.records:write` → **Access**: the base(s) above → **Create**.
  Copy the **whole** token (`pat….long-part`) into your password manager; it is shown once.
  (You can also give SD Education's token access to these bases instead of making a new one.)

## 3. Your computer

```
git pull
pip install -r requirements.txt
python manage.py migrate
```

In `.env` (next to `manage.py`, never in GitHub) add, one line each (**the first matching line wins**, so remove
any older lines with the same name):

```
AIRTABLE_TOKEN=pat…full token…
AIRTABLE_BASE_ID=app…TEST base…
AIRTABLE_TABLE=Study in Bhutan enquiries
```

Restart `python manage.py runserver`, then:

1. `python manage.py sync_airtable` → sends existing enquiries; expect `Sent N, failed 0.`
2. Send an enquiry on `/apply/` → a row appears in Airtable within a few seconds (Stage "New").
3. As a counsellor, change its stage to *Contacted* → the **same row** shows the new Stage and Counsellor a few
   seconds later (no new row).
4. As an administrator, the enquiry page shows "Airtable: Sent, <date>" under Save, and the dashboard has an
   **Airtable failures** card (0).

## 4. Live site

1. On the server, add `AIRTABLE_TOKEN`, `AIRTABLE_BASE_ID` (the **live** base) and
   `AIRTABLE_TABLE=Study in Bhutan enquiries` to `/srv/studyinbhutan/.env`, then restart:
   `sudo systemctl restart studyinbhutan`.
2. `cd /srv/studyinbhutan && .venv/bin/python manage.py sync_airtable`.
   `Could not reach Airtable` means outgoing HTTPS to `api.airtable.com` is blocked.
3. Add the 15-minute `sync_airtable` job from `DEPLOY_VPS.md` (Step 10b). It resends failed copies, copies
   interrupted by a restart, and any enquiry changed since it was last sent.
4. Send one live test enquiry, check the row, then delete the test enquiry (admin) and the row (Airtable).

## 5. Day to day

- Work on enquiries in the website admin; Airtable follows. Changes made **in Airtable are not copied back**.
- **Airtable failures** on the dashboard: click it to list them; open one, and the line under Save says why.
  Fix the cause, then tick them in the list → **Send selected enquiries to Airtable again**.
- After renaming or adding a column the website uses: `python manage.py sync_airtable --all`.
- Don't delete the **Website ID** column: it links each row to its enquiry and prevents duplicates.

## 6. Troubleshooting

| Message | Fix |
|---|---|
| `Airtable is not set up` | `AIRTABLE_TOKEN`/`AIRTABLE_BASE_ID` empty or `.env` not read (restart after editing) |
| `HTTP 404 NOT_FOUND` | Base ID must be the `app…` part; table tab named exactly `Study in Bhutan enquiries`; token **Access** includes this base |
| `HTTP 401` | Token incomplete or wrong: paste the full `pat….long-part`, or make a new one |
| `HTTP 403 INVALID_PERMISSIONS` | Token needs `data.records:write` and access to this base |
| `UNKNOWN_FIELD_NAME: "X"` | Column `X` is missing or spelt differently: name it exactly as in step 1 |
| `INVALID_VALUE_FOR_COLUMN` | Column type unsuitable (e.g. Mobile set to Number): use the types in step 1 |
| `CERTIFICATE_VERIFY_FAILED` | `pip install -r requirements.txt` (uses certifi) |
| `HTTP 429` | Too many requests or plan limit: wait; failed sends are retried by `sync_airtable` |
| `no such column … airtable_status` | `python manage.py migrate` |

## 7. Limits and security

- Several quick changes to one enquiry are sent as **one** update, to save Airtable's request allowance.
  Airtable's Free plan limits records per base and requests per month; check its pricing page.
- The token is a password: only in `.env` and your password manager, never in chat, email, GitHub or
  `.env.example`. If it is exposed: delete it at airtable.com/create/tokens, make a new one, update `.env`.
