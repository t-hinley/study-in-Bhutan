# Study in Bhutan website

Django 5.2 site: an information centre about studying in Bhutan, for international and Bhutanese (domestic) students. Separate project from SD Education
(own database and admin); admin sign-in, security headers and deploy files follow SD Recruitment.

## No forms on the website (decided December 2026, the owner: "we dont want to collect information from the user")
The public website asks for and keeps no personal details: no enquiry form anywhere (removed from `/apply/`, the study
area pages and the thank-you page; `EnquiryForm`, `_apply_form.html`, `_apply_field.html`, `apply.html`, `thanks.html`
and `core/notifications.py` deleted). Every "Enquire" / "Ask our team" button became "Contact us": `/contact/`
(`views.contact`, `contact.html`, `.ccard*` in `site.css`): Email, Phone and Office cards from `content.CONTACT` (mailto:
and tel: links), the social icons when set, then "Looking for something?" (Explore study areas). `/apply/` and
`/thank-you/` 301 to `/contact/` (`views.old_form_page`). Students explore programmes and apply on each college's own
website (college pages: "Interested in <label>?" band with "Visit the <label> website", only when it has a website).
"How applying works" steps: Choose a study area, Check the requirements, Apply to the college, Offer and arrival.
Wording speaks to international and Bhutanese students (footer line, hero line); no counsellors on the website. Enquiries already received stay in the admin
(Enquiries, hand-overs, documents, reports and Airtable still work on them; nothing new arrives). Privacy page: no
forms, no personal details kept. The form helpers left in `site.js` (`data-name`, `data-email`, `data-countdown`)
and `core/forms.py` (`EMAIL_RE`, used by the admin's contact correction) are no longer used by public pages.
Don't add a form that collects personal details without asking. Notes below that mention the enquiry form, the
thank-you page, "Enquire now" or "Ask our team" describe the old site.

## Run and test
- `DJANGO_DEBUG=True python manage.py runserver`; settings from `.env` (copy `.env.example`, never commit `.env`).
  `DJANGO_DEBUG` is off unless set to True (decided: a missing line on the live server means live mode, and the site
  won't start on the development secret key; `core/tests/test_settings_safety.py`).
- Security: `SECURITY_OWASP_2025.md` (OWASP Top 10 2025 check, December 2026). Update it when security changes.
- Tests: `DJANGO_DEBUG=True python manage.py test` (SQLite, a few seconds). Run them before finishing a change.
- Sample data: `python manage.py seed_bhutan` (`--remove`): RUB, its nine colleges, their ticks (and programs, not shown in the admin) (copied from
  SD Education's `add_rub`; fees and deadlines empty, `details_confirmed` off), FAQs, living costs.
  CLCS's website is now https://www.tchs.edu.bt/academics (migration 0005 moved colleges still on the old address).

## Layout
- `config/settings.py` (reads `.env`), `config/urls.py`.
- `core/models.py`: `Institution` (`parent` = "Part of", one level), `Program` (`objects.live()`, `intake_list` from
  `parse_intakes`: months repeat yearly), `Enquiry`, `Faq`, `CostItem` (+ `CurrencyRates`, `core/currency.py`), `AuthenticatorDevice`, `BackupCode`.
- `core/views.py`: home, programs (study areas), area (one study area + enquiry form), institution, apply
  (general enquiry), thanks, privacy. `core/forms.py` `EnquiryForm` (honeypot `website`,
  phone with country code; `area` fixed on an area page, else optional study area and level). `core/notifications.py` team + student emails.
- Admin address `/adm/` (decided, December 2026: `/admin/` is the first address robots try; `settings.ADMIN_PATH`
  from `.env` `DJANGO_ADMIN_PATH`, default `adm`, letters/digits/-/_ only; `/admin/` answers 404, not a redirect;
  robots.txt doesn't name it, admin pages have `noindex, nofollow`; the Nginx Home page video location uses it too).
  Use `reverse("admin:...")` / `{% url 'admin:...' %}`, never a written `/adm/` in code.
- Admin: `core/admin_site.py` (sidebar, dashboard, profile, two-step pages), `core/admin.py`, `core/two_step.py`,
  `totp.py`, `backup_codes.py`, `auth_backends.py` (username or email), `security.py` (login pause, form limit).
- Templates in `templates/` (`base.html`, `core/*`, `admin/*`); CSS `static/css/site.css`,
  JS `static/js/site.js`. Fonts self-hosted in `static/core/fonts/` (Alegreya Sans, OFL; Cormorant Garamond italic only for the logo's tagline; Source Serif 4 600 only for the home page header, January 2027).

- Live address: not decided yet (December 2026). The site is installed on the GoDaddy VPS (`/srv/studyinbhutan`,
  service running) but its Nginx file is not switched on, so visitors can't reach it until it has its own domain.
  `sdeducation.co` (registered at Wix, A record -> the VPS) belongs to SD Education, not this site (decided: it showed
  this site's Coming soon page by mistake). It now shows SD Education's Coming soon page (`deploy/sdeducation-soon/`,
  kept here only because this public repository is already on the server; no contact details, decided).
  This site's own "Coming soon" page (`deploy/coming-soon/`, `deploy/nginx-coming-soon.conf`; DEPLOY_VPS.md Step 1b,
  with the launch-day swap) is for its future domain; its email and phone are `content.DEFAULT_EMAIL`/`DEFAULT_PHONE`.

## Gateway design (option A, decided December 2026; built in stages)
The client's vision: Study in Bhutan as the national gateway to education in Bhutan (like studyinjapan.go.jp), covering
education information, student recruitment, educational tourism, visa and immigration, student support and
institutional collaboration. Stage 1 (built): menu, home page, section and information pages. Still to come: 2 the
Plan & apply and Student life pages' content, 3 educational tours, 4 Partner with us (information only, no forms:
see "No forms on the website"). Stage 5, News & events and student stories, is built (below).
- Sections (`content.SECTIONS`, `SECTION_SLUGS`): Why Bhutan, Study, Plan & apply, Student life, Educational tours,
  Partner with us. Plan & apply is not in the top menu or footer (`content.MENU_HIDDEN`, removed December 2026,
  decided: not required); its page `/plan-and-apply/` and information pages stay, linked from the home page cards.
  Each other one is a top menu item with a large dropdown (`base.html` `.navdd--mega`, `.mega-*` in `site.css`:
  only the section's links, three columns (the peach box with its icon, line and "See all" was removed,
  December 2026, decided; the section pages stay, linked from the home page cards); the panel hangs from the
  bottom of the header, full width of the page column; the items take the header row's height so the mouse can move
  down into it; same `data-navdd` code in `site.js`; on wide screens (1241px and up) a dropdown closes when the pointer
  leaves it or moves onto another menu item, even after its label or a link was clicked (fixed December 2026:
  Educational tours stayed open after its link opened another website in a new tab, because the clicked link kept
  focus); keyboard focus still keeps it open; folded menu (1240px and under): the links open indented under each
  section, no lines). Links come from `core/menu.py` `sections()` (`gate_menu` in the context processor, lazy):
  built-in pages per section (`_builtin`: e.g. Study areas, each university, International students; How applying
  works, Contact us; Cost of living; Educational tours = the admin's "Programme menu" links (the old Programme
  dropdown, folded in; another website opens in a new tab)) then that section's information pages on the website.
- Section page `/<section>/` (`views.section`, `section.html`, `.glink*`, `.gask`): header panel with the section's
  icon, a card per link (no "Can't find what you need?" band at the bottom, removed December 2026, decided). Only these six addresses are caught
  (`SectionConverter` in `core/urls.py`).
- Information pages (`InfoPage`, migration 0033; admin "Information pages" under Website pages, `InfoPageAdmin`, card
  page `admin/core/infopage/change_form.html`: Menu section, Title, Page address (filled from the title when empty),
  Short summary, Text (plain text: blank line = paragraph, `## ` = heading, `- ` = list, web addresses become links;
  `core/templatetags/infotext.py`, everything escaped); side panel Show on website, Order in lists, Save, See it on the
  website / Preview (staff only); list without tick boxes, "Text: Written / Not written yet"; access row "Information
  pages"). On the website only while switched on and written (`InfoPage.objects.live()`; a shown page needs text);
  staff can preview drafts. `/<section>/<page address>/` (`views.info_page`, `info_page.html`, `.gpage*`): title,
  summary, text, "Last updated", side cards "Have a question?" (Contact us) and "More in <section>". Migration 0034 made 16 empty
  drafts, switched off (Education system, Scholarships, Admission requirements, Visa and immigration, Before/After you
  arrive, Accommodation, Transport, Insurance, Study visits, Student exchange, Cultural immersion, Research visits, For
  Bhutanese institutions / education agents / global partners): no facts were written for them; staff write them.
  In the sitemap (`GatewaySitemap`: the six sections and live pages).
- Home page (`home.html`, `views._gateway`): header design A (January 2027, from the owner's banner, chosen from two
  mock-ups): the first slide says "Study in Bhutan" (h1, "Bhutan" on its own line), "Explore higher education in the
  heart of the Himalayas." and a yellow "Explore colleges" button (`.hero-go`, the Study areas page, where the colleges
  are; not "Universities": Bhutan has one university), all in Source Serif 4 (OFL, self-hosted, 600 only, `fonts.css`,
  only here: the header's heading, line and button and the slides' headlines `.hs-h`); no shade over the photo on wide
  screens (the green shade from the left was removed, January 2027, the owner: "remove the navy like blur behind the
  text"; a soft text shadow keeps the words readable); phones and upright tablets: the photo fades into a dark green
  band (#0e3422) with the words under it; no "I am a student / a parent / an
  institution or agent" pills (removed with design A); six service cards overlapping the bottom of the slideshow
  (`content.PILLARS`, `.gpil`/`.gpc`: navy icon square with yellow line icon, title, line, Learn more; Visa & immigration
  opens the Visa and immigration page once it is live, else Plan & apply; 3 a row, 2 on tablets, 1 on phones); "Find
  what you need" (`.gfind`): the study area search (moved here from the old `.hsearch` card under the slideshow, same
  form and `data-search-enter`) and Scholarships & the education system, two a row, one column under 1000px (no Educational tours card, removed December 2026, decided: it is in the top menu); no "Useful information" / "Plan your studies" row (removed, decided December 2026); then Why choose Bhutan, Choose a study area, How applying works, Living in Bhutan as before; then
  "Information for everyone" (`.gaud-*`: Students, Institutions & agents, Tour & exchange groups), "Colleges in
  Bhutan" (renamed from Institutions in Bhutan, no "Where you can study" label above it, decided December 2026; round
  logos of the colleges shown on the website, not a university that runs colleges, e.g. RUB (decided December 2026),
  `.gprt-*`), a navy "Partner with Study in Bhutan"
  band (`.gpband`) and the closing orange band. Line icons: `content.GATE_ICONS` (`gate_icon` filter).
- News & events and student stories (stage 5, built December 2026; migration 0035). `NewsItem` (admin "News & events",
  `NewsItemAdmin`, card page `admin/core/newsitem/change_form.html`: What it is News / Event, Show from, Title, Short
  summary; card "Event" (Event date, Last day, Where) shown only for an event (`data-kind-form` in `admin_ui.js`); Text
  (infotext) and More information link (https only); Photo card (`admin/_photo_card.html`, live preview, `.npx-*`);
  side panel Show on website, Save, See it on the website / Preview; tabs All / News / Events / Hidden). On the website
  while switched on and from its Show from date (`NewsItem.objects.live()`, `news()`, `upcoming_events()`: until its
  last day). `/news-and-events/` (`views.news`, `news.html`): header design B (decided December 2026 from two
  mock-ups): a photo across the full width under a navy shade (`.nhero`), the breadcrumb (it names the page), then
  "Stay in the loop" and "The latest news, and events coming up." (decided: not "News & events" twice); the photo is
  admin "News & events photo" (`NewsPhoto`, one row, migration 0037, opens straight away, `NewsPhotoAdmin`,
  `admin/core/newsphoto/change_form.html`: a small copy of the header as live preview, `.nhx-*`; access row; random
  name in `news-header/`, served at `/news-and-events/header-photo/`), empty = the built-in campus photo; then Upcoming events (date blocks, `_event_row.html`, `.erow*`),
  Latest news (cards, `_news_card.html`, `.ncard*`, photo 16:9 or a navy panel with the news icon; 12 a page, Newer /
  Older), Past events (grey dates, the last 6); `/news-and-events/<page address>/` (`news_item.html`: kicker, title,
  summary, photo, text, More information; side "When and where" for an event, more news or upcoming events). Photos at
  `/news-and-events/<slug>/photo/` (random names in `news-photos/`, only while shown, staff always). `StudentStory`
  (admin "Student stories", `StudentStoryAdmin`, `admin/core/studentstory/change_form.html`: Student's name, From,
  College, What they study; Short quote, Their story; round photo; side panel "They agreed to share it" (required to
  show: `StudentStory.clean`, decided: the website collects nothing, staff add stories students give them), Show on
  website, Order in lists). `/student-stories/` (`stories.html`, `_story_card.html`, `.scard*`: quote, photo or initials,
  name, From, studies and college) and `/student-stories/<page address>/` (`story.html`, `.shero`, `.squote`). Home page
  (before the FAQ, `views._gateway` `home_news`/`home_events`/`home_stories`): "News & events" (two news cards beside
  "Upcoming events"; three cards with no events) and "Student stories" (three cards), each only when there is something
  to show. Links: top strip "News & events", Why Bhutan menu (Student stories only; News & events removed December 2026,
  decided: it is in the top strip), footer Popular, sitemap.
  Access rows "News & events", "Student stories". Tests: `core/tests/test_news.py`.
- Top contact strip: "News & events" and "For institutions & agents" (Partner with us) on the right (the line
  "Information for international and Bhutanese students" was removed, December 2026, decided). Header button "Contact us" (was Enquire now). Footer: "Explore" = the six sections, "Popular" = Study
  areas, International students, How to apply, Cost of living, FAQ; then Contact (its last link Contact us).
  Service card "Plan & apply" (was "Enquire & apply"). Study area tiles end with a "Have a question?" tile (Contact us;
  was "Not sure yet?").

## Rules to keep
- Website colours from the logo (design B, decided from two mock-ups, December 2026; public pages only, `site.css`):
  orange leads (filled buttons `--robe` #d24a0e with white text, hover #b83f0a; the top contact strip, the "Not sure
  yet?" card and the closing "Ready to start your application?" band in orange #ea5a16 with navy buttons); navy #0a2642
  replaces the old maroon for headings, links and dark panels (`--maroon` now holds the navy, so older notes below that
  say "maroon" mean navy on the website); golden yellow #f5b400 (`--saf`) only for small touches (ticks, icons, the
  footer's top edge, the video ring), "less yellow" (decided): soft sections are a light peach `--saf2` #fff3ea.
  Dropdowns, checkboxes and the calendar follow via `--dd-pri`, `--sd-cb-on`, `--dp-pri` set in `site.css`.
  The admin and sign-in pages keep maroon. College badge colours are each college's own (admin college page).
- Airtable copy of every enquiry (decided, like SD Education's; `core/airtable.py`, `AIRTABLE_GUIDE.md`, off until
  `AIRTABLE_TOKEN` and `AIRTABLE_BASE_ID` are set; its own table, default `AIRTABLE_TABLE` "Study in Bhutan enquiries",
  columns `airtable.COLUMNS`, CSV in `deploy/airtable/`). Saved here first, then sent in the background by a post_save
  hook in `signals.py` (`Enquiry.airtable_status/_id/_synced_at/_error`, migration 0016); several quick changes go
  as one update. Only enquiry details and progress go (never staff notes, documents, hand-over notes or History).
  Bulk `.update()` calls that change stage or counsellor must call `airtable.queue(...)` themselves (the take-on
  updates in `admin.py` do). Administrators only: dashboard card "Airtable failures", list filter Airtable, action
  "Send selected enquiries to Airtable again", and "Airtable: Sent / Failed" under Save on the enquiry page.
  `python manage.py sync_airtable` (`--all`) every 15 minutes (DEPLOY_VPS.md Step 10b). The Privacy page mentions
  Airtable only while it is set up. Tests never contact Airtable (`core/tests/test_airtable.py` uses a fake).
- Sign-in pages in SD Education's design (decided; `auth_base.html`, `static/core/auth.css` (a copy of SD Education's in
  this site's maroon and saffron, plus mountains along the bottom; background and logo now design A, see Logo), `auth.js`): admin login heading "Login", no line
  under it; boxes "Username or email" and "Password" (show/hide eye); a filled "Sign in" button with its arrow on the
  right; soft pill links ("Forgot your password?" with a key icon, "Back to log in" with a back arrow); an outlined
  "Back to Website" pill; messages with a close button (success fades after 6 seconds). The two-step and password reset
  pages use the same buttons.
- Content-Security-Policy (`core/headers.py`): only the site's own scripts, no inline `<script>` or `on...=`
  attributes, no external fonts or scripts. Don't add any without discussing it. (Agreed exceptions: the home page
  video's Facebook player and YouTube's privacy-enhanced player, as iframes only (frame-src, no scripts), December 2026.)
- Two-step admin sign-in is compulsory on the live site (DEBUG off); tests force it off and turn it on with
  `override_settings`. No "remember this device".
- Passwords: minimum length 12, and not one of your last 5 passwords (decided: `core.passwords.NotUsedBeforeValidator`
  in `AUTH_PASSWORD_VALIDATORS`, so the change, reset and admin "Set a new password" pages all check it; the current
  hash plus the 4 before it in `PasswordHistory` (migration 0011, hashes only, kept by a pre_save hook on User in
  `signals.py`)). Mail failures must never crash a page.
- Dropdowns use SD Education's design (decided): `static/core/dropdown.js` (a copy of SD Education's, keep them the
  same) opens our own list instead of the browser's on the website and admin; `static/core/dropdown.css` in this site's
  colours (maroon chosen option, light saffron under the pointer); the closed box has one chevron 14px in from the right
  (`site.css`). Phones keep their own picker; `data-native` on a select opts out. One difference (decided here):
  the "Type to search" box in lists of more than 10 can be clicked and typed in (typing straight into the dropdown
  still filters too); SD Education's copy keeps it read-only.
- Checkboxes use SD Education's design (decided): a rounded box with a maroon tick (`static/core/checkbox.css`, zero
  specificity `:where()`; loaded by `base.html`, `admin/base_site.html` and `auth_base.html`; class `sd-native` opts out).
- Date boxes (`<input type="date">`, e.g. a program's Apply by) open SD Education's calendar (decided):
  `static/core/datepicker.js` (a copy of SD Education's, keep them the same) and `datepicker.css` in this site's colours
  (fixed colours, because this site's `--soft` is a text colour: maroon chosen day and today ring, light saffron under
  the pointer); loaded by `base.html` and `admin/base_site.html`. Weeks start Monday, Today and Clear, keyboard works,
  the box keeps its yyyy-mm-dd value and typing still works; phones keep their own picker; `data-native` opts out.
- No program names on the website (decided): the site shows study areas (`models.FIELDS`) and levels only, and
  students enquire. No program counts either (decided): students explore programs on each college's own website
  (`Institution.website_url`, new tab: "Programs on the <label> website" on college cards `.iweb`, "Explore programs on
  the <label> website" on its page) and come back to send the enquiry form.
  What each college offers is ticked on its admin page (decided, layout A, December 2026: keeping every program up to
  date wasn't possible): `Offering` (college + study area + level, migration 0017, which ticked them from the
  switched-on programs and copied their intakes to `Institution.intakes`). The website's study area tiles, level chips,
  college counts, study area pages, "What you can study" tables, the hero and enquiry form levels and the sitemap all come
  from `Offering.objects.live()` (colleges shown on the website), and intakes on a study area page from its colleges'
  `Institution.intakes`. Programs are not in the admin at all (decided, December 2026: no sidebar item, list, pages,
  dashboard cards or "Programs" access row; `ProgramAdmin` removed). The `Program` table stays only for old program
  addresses (301 to their area) and old enquiries; a program now goes with its college (CASCADE, migration 0018,
  which first copied each linked program's name into the enquiry's `program_name`, so "From the old program pages" keeps it).
  `Program.get_absolute_url` is its area page; old program addresses `/programs/<program slug>/` 301 there;
  `/programs/?field=` (old links, home search) goes to the area page (with `?level=` it preselects the level).
  The sitemap lists study areas, not programs. Top menu and footer say "Study areas".
- Study area tiles (`_field_tiles.html`, `views._field_tiles`; icons `content.FIELD_ICONS`, colours `.fc0`-`.fc7`):
  icon, name, colleges count (no program count), level chips (no Explore row, removed, decided: the whole card is the link); only areas some college shown on the website has ticked.
  Study area photos (design A, decided from two mock-ups): `StudyAreaPhoto` (one row per `FIELDS` value, migration 0019;
  admin "Study area photos" under Settings, `StudyAreaPhotoAdmin`, one page with a card per area (a small copy of its
  card, Choose photo, Remove the photo, live preview `data-photo-editor` in `admin_ui.js`, `.sap-*` in `admin.css`) and
  one Save; no add or delete; access row "Study area photos" (View / Edit) under Website pages). PNG/JPG/WebP up to 5 MB
  (`models.validate_photo`, Pillow check), random name in `area-photos/`, old file removed when replaced or removed;
  served at `/programs/<area slug>/photo/` (`views.area_photo`, public). With a photo the card gets `has-photo`: the
  photo 150px across the top, the icon overlapping its lower edge (`.ftile-ph`); on phones the photo is the small square
  in place of the icon; no photo = the icon card. Then a maroon
  "Not sure yet?" tile (redesigned: no icon (removed, decided December 2026), "Free" pill, two ticked points, full-width saffron "Ask our team"
  button; `.ftile-ask`, `.fask-*`), and `_where.html` "Where you can study" (redesigned: a card per university with a 68px round logo, name, "9 colleges across
  Bhutan" (no town, decided: "9 colleges · Thimphu" read as if all were in Thimphu), its colleges as short-name chips, a filled "View university" button; `.fwhere*`). Used on the home
  page ("Choose a study area"; there "Where you can study" comes first, above the heading, and both headings are the same, a little smaller than other section headings, `#programs .hd h2, #programs .fwhere-t`, decided) and `/programs/` ("What would you like to study?", no line under the heading, decided; "Where you can study" comes first there too, above the tiles, with no heading: `no_heading` on the include, decided). 4 a row, 2 on tablets, one compact
  row each on phones.
- Home photo slideshow (design B, decided from two mock-ups, December 2026; no buttons, arrows, dots or college badges,
  decided: it moves on by itself): the first slide is always the home page's own photo, heading and line; then the admin's
  "Home page slides" (`HomeSlide`, migration 0021; admin under Settings, `HomeSlideAdmin`, card page
  `admin/core/homeslide/change_form.html`: "What it shows" A college / A promotion, College (colleges only) or Small
  label, Headline (a college's empty = "Study at <name>"; a promotion's required), card "Photo and video": Photo with a
  live preview of the slide (`data-slide-form` + `data-photo-editor` in `admin_ui.js`, `.hsl-*`) and Video (decided: a
  slide can play a short video too; the saved one in a small player, Remove the video); a photo, a video or both (one
  is required); side panel Show on website, "Show words over it" (`HomeSlide.show_text`, migration 0024, on by default; off = no pill or
  headline over the slide, only its photo or video, for a video with its own words (decided, December 2026); a promotion then
  needs no headline and a college slide no College (decided; the box then shows "Optional", `data-college-opt`); the preview hides them too, `data-slide-words`), Order in lists, Save; list with thumbnails and "Plays" Photo/Video; access
  row "Home page slides" under Website pages). Photo PNG/JPG/WebP up to 5 MB (`validate_photo`), random name in
  `home-slides/`; video MP4/WebM up to 100 MB (`validate_slide_video`, the home video's file check), random name in
  `videos/slides/` (so Nginx sends it from the same internal `/protected-media/videos/` location; the admin address
  shares the home video's Nginx upload location, `location ~ ^/adm/core/(homevideo|homeslide)/`); old files removed
  when replaced, removed or the slide deleted; served at `/slides/<pk>/photo/` and `/slides/<pk>/video/`
  (`views.slide_photo`/`slide_video`, the video in parts through `_video_response`, shared with the home video) only
  while the slide is shown (staff always). `HomeSlide.live()`: switched on, with a photo or video, college slides only
  while the college is shown. A video slide plays muted from the start (its photo as the poster while it loads) and
  the next slide comes when it ends, at most 30 seconds (the timer is only a back-up, 1.5 s longer than the video; fixed December 2026: the video's late "ended" used to skip the slide after it, so the order looked wrong); a video that fails or takes over 20 seconds to be ready is skipped. On the home page (`home.html`, `.hs-*` in `site.css`,
  `site.js` `data-hero-slides`): each slide's photo or video fades in (decided, December 2026: right to left was tried and the fade
  brought back), with its pill (the college's round logo, name and town, or a
  star and the label, "News" when empty) and headline; the text slides share one grid cell, so nothing below moves (the text
  fades in a moment later; on phones and upright tablets a slide with its words off shows the home page's own heading under it); no progress line along the bottom (removed, decided); the home page's own first photo 5 seconds (`FIRST_MS`, decided December 2026), every other photo slide 3 seconds (decided; the photo fades in .9s), a video slide as long as its video; later photos load one slide ahead (a photo that
  fails is skipped); it waits while the tab is hidden or the search card is in use. Without JavaScript, or with no slides, only the first slide shows (no slides = no slideshow code on the page).
- Hero photo shape (decided, December 2026: photos and videos looked zoomed and soft): laptops and desktops: the hero
  is the picture only, 16:9 of the width (`min-height:min(56.25vw, 100svh - 143px)`, never taller than the screen below
  the header), the heading near the bottom of the picture (`align-content:end`; moved a little up, December 2026: bottom padding `clamp(64px,9vw,140px)`, was 44-90px). The search card is not in the hero
  (decided, December 2026: it covered the bottom of slides, then sat on a navy strip): it sits under the slideshow, before
  "Why choose Bhutan" (`.hsearch` in `home.html`, a centred white card with a soft shadow). A video keeps its bottom in
  view and the top is trimmed (`.hs-video` `object-position:center bottom`, decided: words along the bottom of a college
  video were cut off); the picture's shading is light (a slight fade at the bottom, darker on the left for the heading)
  and a slide with its words switched off has none (`.hero.is-plain`, set by `site.js` when the slide's text is empty); phones and upright tablets (760px and under, or
  portrait up to 1100px): the whole photo or video as a 16:9 band on top fading into the navy, heading and search below
  it. The slide page asks for 16:9 photos of at least 1920 × 1080 (2400 × 1350 sharpest) and full HD video, and warns
  when the chosen photo is smaller (`data-photo-small`, `.hsl-small`; it can still be saved).
  Photo and video sizes (decided, December 2026: "quality has not improved"): the built-in first photo
  (`static/images/bhutan-lake.jpg` since January 2027: the owner's photo of a dzong on a lake shore, 1536 × 1024, which
  replaced their valley photo the same day; cropped to show more mountains and sky and less water, like the owner's
  banner: `.hs-default` `object-position:center 20%`, only for the built-in photo, not an uploaded one,
  also the page preview picture `og:image`; the campus photo `bhutan-campus.jpg`, 1080 × 810, stays the default for the
  News & events header and the home promotion) is smaller than 1920 × 1080, so the first slide's photo can be replaced: `HomePhoto` (one
  row, made when first needed, migration 0023; empty = the built-in photo), a "First slide: the home page's own photo"
  card above the Home page slides list (thumbnail, its size as a pill, green from 1920 × 1080, else orange with "looks soft
  on large screens", Change photo; `admin/core/homeslide/change_list.html`) opening `<admin>/core/homeslide/first-slide/`
  (`HomeSlideAdmin.first_slide_view`, needs Home page slides Edit, `first_slide.html`: preview, Choose photo, Remove the
  photo, Save); served at `/home-photo/` (`views.home_photo`, public). The slides list has a "Photo size" column
  (`photo_size`); a saved slide video smaller than 1920 × 1080 gets a note under its player on the slide page
  (`videoWidth`, `admin_ui.js`). Nothing on the site shrinks or recompresses uploads: sharpness depends on the file uploaded.
- Animations on every device (decided, December 2026): the public website ignores the device's "reduce motion"
  setting (Windows "Animation effects" off, etc.), because visitors can't be asked to change it: the slideshow,
  card hover lifts, FAQ slide-open and the other animations run for everyone; `site.css` and `site.js` have no
  `prefers-reduced-motion` rules (don't add them back without asking). The admin pages keep theirs.
- Home search card: "What would you like to study?" + level + a square orange magnifying-glass button (decided December 2026: was "Explore"; `.search-go`, aria-label "Search") (no text search); Enter on a closed box sends it once a study area is chosen (`data-search-enter` in `site.js`; Enter on an empty study area box opens its list, on the level box the browser asks for a study area), under the slideshow (`.hsearch`, see Hero photo shape); the left side of the photo darker for reading the heading.
- Study area page `/programs/<area slug>/` (`views.area`, `core/area.html`, `models.field_slug`/`field_from_slug`):
  header panel (words only: no icon or photo, decided December 2026, `.ahero--plain`; "Study <area> at N colleges in Bhutan, at <levels> level", fact chips with
  intakes), "Where you can study it" college cards (levels in this area, link to the college's website), "Enquire about <area>" (form with the area
  fixed, level choices = levels offered there, "Not sure yet" allowed), then "Other study areas" (centred: heading and cards, 4 a row, a part-filled row in the middle, `.aothers-band`, decided).
- University and college pages (`core/institution.html`, `.ihero*`, `.icard`, `.smx*`, `.icta`): header panel (round
  logo: a filled circle in the institution's colour inside a tinted ring, a thin one (10px; 8px on phones, decided December 2026: was 19px); no "Part of" line (decided, the breadcrumb
  still links the university); college cards use the same round logo, decided, and so does the university in the "Where you can study" strip (`.fwhere-logo`), place, fact chips; a university: "What you can study"
  + "Explore programs on the <label> website" (new tab); a college (no colleges of its own): only that website button, filled (decided: no
  "What you can study" button on college pages)), college cards with level chips, "What you can study at <label>/here" (no line under the heading,
  decided): study areas x levels with ticks (each area links to its page; cards on phones), then, on college pages only, a maroon "Interested in <label>?" band (not on a university page, removed, decided).
  College cards (`.icard`, also on study area pages): the whole card is the link; on hover every card lifts 6px with a
  shadow, its border takes its colour and the round logo grows a little. No "View college" row (removed, decided: the
  whole card is the link). Keyboard focus does the
  same (`:has(:focus-visible)`, not `:focus-within`: a clicked card used to stay raised, so only it seemed to move).
- Enquiry form: Country of residence (`Enquiry.residence`, migration 0003; a dropdown from `core/phones.py`, India,
  Bangladesh, Nepal, Australia first, then A to Z, then "Other country") comes before Mobile number. Choosing a country
  shows its code in front of the mobile box (`.telbox`/`.telcc`, `site.js`, `data-dial`/`data-example` on each option)
  and its example number as the placeholder, so the student types only their own number (a leading 0 is dropped); the
  server adds the code and checks the number with that country's rule (`phones.clean_mobile`, rules copied from SD
  Education's `validators.py`, keep them the same). A number typed with + is taken as given (another country's mobile);
  "Other country" needs the + code. Saved as +61412345678.
  Country of citizenship is a dropdown with the same country list (saved as the country's name, "Other" for Other country).
  Email is checked with a regular expression (`forms.EMAIL_RE`, the same as SD Education's `validators.py`; keep them
  the same) on the server, saved in lower case; the browser runs the same pattern when you leave the box and on submit
  (`data-email` on the box, `site.js`), with the message "Enter a valid email address, for example name@gmail.com."
  Full name: a regular expression (`forms.NAME_RE`; the browser's `NAME_BROWSER_RE` with \p{L}\p{M}, `data-name`):
  letters in any language (accents, Dzongkha and Indic vowel signs), words joined by a space, hyphen, apostrophe or full
  stop; no digits or symbols ("Use letters only, as in your passport, ..."). Capitals made uniform (`forms.tidy_name`,
  on the server and in the browser when you leave the box): a word typed all in small letters or all in capitals gets a
  capital first letter, also after a hyphen or apostrophe ("mary-jane o'brien" -> "Mary-Jane O'Brien"); mixed case
  (McDonald) stays as typed.
- College logos (`Institution.logo`, migration 0004; Pillow): PNG, JPG or WebP up to 2 MB, checked with Pillow that
  the picture really is what its extension says (`models.validate_logo`; no SVG), saved under a random name in
  `private_media/logos/` (`MEDIA_ROOT`, `DJANGO_MEDIA_ROOT` in `.env`), the old file removed when replaced, cleared or
  the college deleted (signals in `models.py`). Served by Django at `/colleges/<slug>/logo/` (`views.institution_logo`,
  `Institution.logo_url` with a version for caching; hidden colleges' logos only for staff), not by Nginx. Shown in the
  round logo (`core/_logo.html`: the picture on white inside the coloured ring; without a logo the short name on the
  colour) on college/university pages, college cards and "Where you can study". Nginx `client_max_body_size 12m` (documents).
- Campus photos (design A, decided from two mock-ups, December 2026): `Institution.photo` ("Campus photo", migration
  0020), PNG/JPG/WebP up to 5 MB (`validate_photo`), random name in `campus-photos/`, old file removed when replaced,
  removed or the college deleted (cards in a row line up, decided December 2026: the top panel is 150px with or without a photo, 128px on
  phones, and "Programs on the ... website" sits at the bottom of each card). Served at `/colleges/<slug>/photo/` (`views.institution_photo`, `photo_url` with a
  version; hidden colleges' photos only for staff). On college cards (`.icard`, study area and university pages) the
  photo fills the top panel (150px, 128px on tablets) as it is, slightly darker towards the bottom, the round logo over
  it (`.ilogobox.has-photo`, `.ilogo-ph`); no photo = the colour panel. Admin college page card "Campus photo" (after
  Logo): a small copy of the card top as preview, Choose photo, Remove the photo (`.ia-campus*`, preview through
  `data-photo-editor` in `admin_ui.js`). Use the college's own photos or ones used with its permission.
- Admin college page (`InstitutionAdmin`, `InstitutionForm`, `admin/core/institution/change_form.html` + `admin/_ia_field.html`,
  `.ia-*` in `admin.css`): cards "Institution" (Name, Short name and Website, Description), "Where it is" (Part of: only
  universities, no add/edit icons, "Not part of a university"; Town; Dzongkhag), "Logo" (round preview "How it looks on
  the website", "Choose picture" with the file name, "Remove the logo", Colour picker; live preview in `admin_ui.js`
  `data-logo-editor`, a data: picture the CSP allows; the preview's outer ring is thin, 8px, as on the website,
  decided), "Campus photo" (see Campus photos), "What you can study here" (layout A, decided: a table of study areas down the side and levels across, a tick
  each = `Offering`, "N ticked", then Intakes; `InstitutionForm.offers`/`offer_grid`/`save_offers`, saved in
  `InstitutionAdmin.save_related`; `.sa-grid` in `admin.css`), side panel: Show on website switch, Order in lists, Save
  (no "See it on the website" link, removed December 2026, decided; on laptops (1400px and under) the side panel is 270px and the cards stay inside their column, `.ia-main>*{min-width:0}`) (no Page address box, decided: a new college's address after "/colleges/" is filled in from its short name, else its
  name, and then kept, so links keep working; `Institution.save`), Delete. No help lines, examples as placeholders. View-only users get the
  standard page.
- Admin list in SD Education's design (decided; every admin list: Enquiries (administrators: All, New, Assigned to me, Nobody yet, Offered to me; counsellors only Nobody yet, Assigned to me, Offered to me, starting on Nobody yet (design option A, decided: All and New repeated the other tabs and confused them; stages through the Stage filter; `EnquiryAdmin.get_list_tabs`, the plain list address goes to `?assigned=none`)), Colleges (column "Study areas": how many it has ticked), FAQs, Living costs, Users, Authenticator apps): quick tabs with counts (All / Shown /
  Hidden), a filter bar instead of Django's filter column (search box, one pill per filter "Part of: Any", "More filters"
  for the rest, removable chips, "Showing N of M"), the orange Add button top right ("Add college"), "Show [10/20/40/50]
  per page" remembered per list in the session (`core/admin_lists.py` `FilterBarMixin`, `core/list_filters.py`,
  `templates/admin/filterbar_change_list.html`, `.fb-*` in `admin.css`, `data-nav`/`data-live-search` in `admin_ui.js`).
  Colleges: `PartOfFilter` (each university, or "Not part of a university"). The Colleges list has no "Action: ... Go" row, tick boxes or "Delete selected" (decided; `InstitutionAdmin.actions = None`; a college can still be deleted from its own page).
- Admin tables (decided; every admin list and the dashboard's Latest enquiries; the "Admin tables" block at the end of
  `admin.css`, `#changelist #result_list ...` so it beats Django's own `#changelist table` rules): a white card with
  rounded corners, a light cream header row in small capitals (the sorted column a shade darker), dividers between rows
  (no stripes), a light saffron hover, the first column bold maroon, boxes changed in the table (order, stage, per month)
  as rounded boxes, "Action: [...] Go" as one bar (Go outlined maroon), the footer with pages, per page and a maroon
  Save. Empty values a muted dash (`.sd-dash`); yes/no values as pills (`.sd-pill--ok/--warn/--off`); the dashboard's stages use the enquiry page's coloured
  `.eq-stage` pills. Wide tables scroll sideways inside the card; on phones the Action bar wraps.
- Admin users page in SD Education's design (decided; `core/user_admin.py`, `admin/auth/user/change_form.html` for add
  and change, `.ua-*` in `admin.css`, on the same `.ia-*` cards): "Their details" (one Full name box, split on save:
  first word = first name; Email address; Username), "What they can do" (cards Staff / Administrator / No staff access,
  title only), "Admin access" (None / View / Edit per area, grouped cards with "Set all", `AREAS`/`ACCESS_GROUPS`,
  `apply_area_access` sets the user's own `core` permissions; `data-acg-all` in `admin_ui.js`), "Sign-in" tiles
  (Password: Set a new password / Email a reset link (`auth_user_send_reset`, the "Forgot your password?" email; mail
  failures show a message), Two-step sign-in, Last signed in, Joined); side panel "Can sign in" switch + Save. Add
  user: details, Staff/Administrator, a password you choose; then their page opens to set access. No deleting users
  (switch "Can sign in" off: enquiries keep who handled them); you can't change your own access or switch yourself off;
  the last active administrator stays one. List: Name (initials badge, name, username under it; `sd-person`), Email, Access, Account, Two-step, Last signed in; filters
  Account and Access. Groups are not in the admin (access is set per person).
- Enquiry form layout (`_apply_form.html` + `_apply_field.html`, `.eform`/`.fset`/`.fgrid`/`.fsend`; Ask our team
  and each study area page): three groups, each a white card with an icon: "Your details" (Full name across, then
  Email and Country of citizenship, Country of residence and Mobile number), "What you'd like to study" (Study area,
  Study level, Highest qualification, English test and score), "Your question". Required boxes have a red star, the
  rest an "Optional" tag (no "(optional)" in the labels); the privacy note beside a "Send enquiry" button. Two a row,
  one on phones; on the study area page two a row on wide screens (over 1000px, where the form column gets 3/5 of the
  width, decided) and one in between.
- Admin enquiry page (`EnquiryAdmin`, `EnquiryAdminForm`, `admin/core/enquiry/change_form.html`, `.eq-*` in `admin.css`
  on the `.ia-*` cards and `.ua-stile` tiles): a header card (initial, name, what they want to study, Received date,
  a coloured stage pill), "Contact details" (email and phone as links, residence, citizenship), "What they want to
  study" (area, level, qualification, English; "From the old program pages" only when filled), "Their message";
  side panel "Progress": Stage, Counsellor (staff only, no add/edit icons, "Nobody yet"), Staff notes, Save. Email and
  Call buttons sit in the header card beside the name (`.eq-quick`, moved up from the side panel, decided; under the
  name on phones). Counsellors (staff) use this same admin page. A counsellor (not an administrator) who changes the
  stage of an enquiry nobody looks after yet takes it on: it is assigned to them, with the message "This enquiry is now
  assigned to you." (`EnquiryAdmin.save_model`, also from the list's Stage box; decided). Administrators changing the
  stage don't take it on; an enquiry with a counsellor, or one the form gives to someone, keeps that person.
  Hand-overs (decided, like SD Education's; `core/handover.py`, `EnquiryAdmin.handover_view` at
  `<pk>/handover/` (url `core_enquiry_handover`), `Enquiry.handover_to`/`handover_note` and `EnquiryEvent`, migration
  0009): counsellors see the counsellor as text, with "Take on this enquiry" when nobody has it.
  Ownership (decided): once a counsellor works on an enquiry (took it on, changed its stage, accepted it), other
  counsellors no longer see it: counsellors' lists and pages show only their own, ones nobody has yet and ones offered
  to them (`EnquiryAdmin.get_queryset`; the hand-over, documents and download addresses look enquiries up through it,
  so others get "not found"). Taking one is a single conditional update, so two counsellors can't both get it.
  Administrators see every enquiry and who is working on it ("<name> is working on it. To move it, use Hand over
  below."), but can't take it themselves or pick someone in the Counsellor box (`EnquiryAdmin.locked`: read-only); they
  choose there (a dropdown) only for an enquiry nobody has, or when its counsellor is switched off ("Can sign in" off).
  To move a counsellor's enquiry, e.g. when that counsellor is on leave (decided), an administrator uses the Hand over
  card: "Offer hand-over" (the other counsellor accepts) or "Move now (no need to accept)" (action `move`,
  administrators only, asks to confirm; goes to the chosen counsellor at once, never to the administrator themselves:
  they are left out of the "Hand over to" list; the note is the reason; recorded in History, both counsellors emailed).
  The "Hand over to" list has active staff with Enquiries access Edit (and administrators); staff with View or None
  aren't in it (they couldn't work on it). Administrators see a line under the card naming them, each a link to their
  user page ("Not in the list because their Enquiries access isn't Edit: ..."; `handover.without_enquiry_access`). Its counsellor, or an administrator, offers it in the side panel card "Hand over"
  (another active counsellor + an optional note; no explanation line above it, removed, decided; the "Hand over to" box
  has a person icon in a light circle on the left that fills maroon on hover or focus, `.eq-pick`); it stays theirs
  until the other person accepts. The offered
  counsellor gets an email, a banner on the enquiry page (Accept / Decline) and "Offered to you" on their dashboard
  (list tab "Offered to me"). The offer can be withdrawn while it waits; the old counsellor is emailed when it is
  accepted or declined (mail failures never stop the change). Card "History" (main column): stage and counsellor
  changes, take-ons and hand-overs, newest first, for staff only. Kept short (decided; every change stays saved):
  the latest 5 entries, older ones behind a "Show N earlier changes" pill (`<details class="eq-tl-more">`, "Show fewer"
  when open; no JavaScript); one line per entry (text, then date and person; `_event.html`), each with a round icon in its colour on a light tint (person = took
  on / accepted / moved, green; arrows = hand-over, saffron; page = document, blue; flag = stage, maroon; `.eq-dot`),
  joined by one continuous line (decided); stage changes by the same
  person within 10 minutes of each other show as one line, the latest stage with a "changed N times" pill
  (`handover.history`, `GROUP_MINUTES`). Buttons post with `formaction` (no nested forms).
  An "All enquiries" back button sits above the "Change enquiry" heading (top left, `.eq-back`, decided): a white pill
  with a soft shadow, the arrow in a light circle that fills maroon and slides left on hover (no count, decided).
  Nobody deletes enquiries in the admin, administrators included (decided: `EnquiryAdmin.has_delete_permission` is
  False, so no "Delete enquiry" button, no delete action on the list, and the delete address answers 403 even if sent by
  hand; if one really must go, it is deleted on the server, DEPLOY_VPS.md "Delete an enquiry"). The list's only action is "Send selected
  enquiries to Airtable again", for administrators once Airtable is in use, so normally there is no "Action: ... Go"
  bar or tick boxes (`EnquiryAdmin.get_actions`; counsellors never have it). Administrators' All tab has no Status
  column, so no Stage box or Save there (decided; `get_list_display`); every other tab keeps the Stage box and Save.
  Card "Documents" (decided: on the enquiry page, staff upload; students don't upload on the website for now): a list
  (type badge PDF/PNG/..., file name = download, Type pill, size, date, who uploaded; a download button; a delete
  button for administrators only) and one upload row (Choose file, Type: Passport / Academic transcript / English test
  result / Offer letter / Visa / Other, Upload). `Document` (migration 0010), `models.validate_document` (PDF, JPG,
  PNG, DOC, DOCX up to 10 MB, checked that the file really is that type), saved under a random name in
  `private_media/documents/` (`original_name` keeps the name), file removed when deleted. Upload/delete post to
  `<pk>/documents/` (`EnquiryAdmin.documents_view`, staff who can change the enquiry; delete administrators only);
  download `<pk>/documents/<id>/` (`document_download`: staff who can view enquiries, attachment, no-store). Uploads and
  deletes go into History. Nginx `client_max_body_size 12m`.
  Only the progress boxes can be changed (the student's details come from the form), except that administrators can
  correct the email and mobile number in their "Contact details" tiles, only after pressing the one pencil "Edit"
  button beside the student's name in the header card (decided: not a pencil per tile; `data-contact-edit`, shown by
  `admin_ui.js`, so it needs JavaScript): the tiles show the saved values as links; Edit opens both boxes
  (`#eq-contact.is-editing`, `.eq-ed-box`) with the cursor in the email and turns into "Cancel", which closes them and
  puts the saved values back; after an error they start open; a student may type them wrongly;
  checked with the website form's email rule and as +country code numbers; counsellors see them read only; each
  correction goes into History, "Email corrected from ... to ...", a purple pencil, and to Airtable). On phones the student's
  details come first. View-only users get the standard page.
- Change your own password (`/adm/password_change/`, admins and counsellors; `templates/registration/password_change_form.html`
  and `password_change_done.html`, `.pwc-*` in `admin.css`, `data-pweye`/`data-pwcheck` in `admin_ui.js`; SD Education's
  design in this site's colours, decided): one card with a lock icon, Current password / New password / Type the new
  password again with show/hide buttons, a rules checklist that ticks as you type (incl. "Not your current password";
  "Not one of your last 5 passwords" is in the note line, checked by the server, which checks every rule),
  Change password + Cancel; the done page has a tick and Back to dashboard.
- Admin dropdowns (decided): no browser arrow; one maroon chevron 14px in from the right, as on the website
  on every admin and counsellor page (cards `.ia-card select`, list table boxes, Action, per page, More filters, and the
  filter pills "Stage: Any" with a 14px one; the "Admin dropdowns" and "Filter pills" rules at the end of `admin.css`).
- Admin header greeting (decided; every admin page, every user, administrators and counsellors): "Good morning / Good
  afternoon / Good evening, <name>" instead of "Welcome back" (5:00-11:59 morning, 12:00-16:59 afternoon, else evening).
  The server picks it by the site's time zone (`core/templatetags/greeting.py`, `{% greeting %}` in `admin/base.html`);
  `admin_ui.js` (`data-greet`) then sets it from the person's own computer clock. Test: `core/tests/test_greeting.py`.
- Admin without enquiries (December 2026, decided: the website collects no enquiries): the sidebar has no Enquiries,
  Reports or Report downloads (`SiteAdmin.UNUSED`); the user page has no "Students" (Enquiries) access group; the
  dashboard is one page for everyone: six cards, three a row (`.sib-cards--site`), each with how many are on the
  website and a short hint, linking to its list when the person can open it: Colleges, Study areas, Information pages,
  News & events, Student stories, FAQs (no enquiry cards, Latest enquiries, counsellor dashboard or Airtable card).
  Enquiries already received stay in the database and their admin pages still open by address. The notes below on
  the dashboard, Reports and the enquiry pages describe the old admin.
  Under the cards a "Top menu" panel (December 2026, decided) with a "Partner with us" switch (`MenuSetting.show_partner`,
  one row made by migration 0038; not in the sidebar): saved as soon as it is switched (`admin_ui.js` `data-autosubmit`,
  POST to `<admin>/menu-switch/`, `SiteAdmin.menu_switch_view`; without JavaScript a Save button), shown to administrators
  and staff with access row "Top menu" (View sees it greyed out, Edit can switch it). Off: Partner with us is left out of
  the top menu, folded menu and footer Explore (`menu.hidden_sections()`), and the top strip's "For institutions &
  agents" link goes (`partner_menu` in the context processor); its page `/partner-with-us/`, its information pages and
  the home page's partner band, pill and card stay.
- (Old) Admin dashboard (`SiteAdmin.index`, `admin/index.html`): administrators, and staff with Colleges access,
  see the site overview (enquiry cards, Colleges, Study areas on the website, Latest enquiries). Counsellors (enquiry
  access only) get their own (decided: no program or college cards): four cards with a coloured edge and a hint (My
  open enquiries, Waiting for a counsellor, Mine this month, Enrolled), then "My students" (open, latest changed first)
  and "My progress" (a donut by stage with the total inside, beside a list of every stage with its count and share,
  each row linking to its list; SD Education's design, decided; `admin_site.stage_donut`, `.cd-dn`/`.cd-ring`/`.cd-seg`,
  the stage colours of the enquiry pills; stacked on phones) beside "Waiting for a counsellor" (unassigned open
  enquiries, oldest first). `.cd-*` in `admin.css`; two cards a row and one column on phones.
- Admin living cost page (`CostItemAdmin`, `CostItemForm`, `admin/core/costitem/change_form.html`, `.cost-prev*` in
  `admin.css`): card "Living cost" (Item; From (required) and To (optional) after a "Nu." prefix, `CostItem.nu_from`/
  `nu_to`, migration 0013 converted the old US$ text at about Nu. 85 to the dollar; To can't be less than From;
  examples as placeholders), card "How it looks on the website" (its row in every currency visitors can choose, at
  today's rates, updated as you type: `data-cost-preview` in `admin_ui.js`, the same rounding as `currency.nice`, and
  the rates' date), side panel Order in lists, Save, All living costs, Delete. List: Item, Per month (Nu.), About (US$).
- Living costs in the visitor's currency (decided): staff enter Nu.; `core/currency.py` gets the day's rates for 1 Nu.
  from ExchangeRate-API's free open service (`CURRENCY_RATES_URL`, default https://open.er-api.com/v6/latest/BTN, no
  key; empty in tests, which use a fake) on the server, at most every 12 hours (a failed try waits an hour, 4 second
  timeout), kept in `CurrencyRates` (one row, migration 0013); the last rates stay if the service is down; with none at
  all only Nu. and Indian rupees (pegged 1:1) are shown. Visitors' browsers never contact it (no CSP change).
  Currencies (`currency.CURRENCIES`): BTN (Nu.), INR (₹), BDT (Tk), NPR (Rs), USD (US$), AUD (A$). Amounts are rounded
  for a guide (`nice`: to 1 under 20, 5 under 100, 10 under 1,000, 50 under 10,000, then 100 / 1,000).
- Reports (`/adm/reports/`, `SiteAdmin.reports_view`, `core/reports.py`, `admin/reports.html`, `static/core/reports.js`,
  `.rp-*` in `admin.css`; copied from SD Education, decided): administrators only (403 for other staff; "Reports" in the
  sidebar only for them; no "Download reports" button on the dashboard, removed, decided). Report cards with icon and name only (the
  explanation is a hover title): Enquiries (every enquiry received in the period) and Counsellor progress (no Study
  areas report, removed, decided; older "Report downloads" records still read "Study areas"); dates with quick ranges; CSV, PDF or Word
  (reportlab, python-docx). Every download is recorded in `ReportDownload` (migration 0006; admin "Report downloads",
  administrators only, read only) and the `core.audit` log. CSV cells that start like a formula get a leading ' (phone
  numbers like +61412345678 stay as they are).
- Thank-you page (`/thank-you/`, shown once after an enquiry): tick, "Thank you, we have your enquiry", a bar that
  empties and "Taking you back to the form in N seconds. Go back now"; after `views.THANKS_SECONDS` (6) it fades and
  goes back to the form page it came from (`session["enquiry_back"]`: `/apply/`, or the study area page `#enquire`),
  by a meta refresh (works without JavaScript) with the countdown in `site.js` (decided).
- Study levels (`models.LEVELS`): Diploma, Bachelor's, Postgraduate diploma, Master's, PhD (migration 0007), Short
  course. PhD: CNR's Doctor of Philosophy in Climate Studies (on RUB's programme pages, rub.edu.bt, December 2026;
  Environment & agriculture; duration, intakes and fees not given there, "checked with the college" off) is added by
  migration 0014 (where CNR exists) and `seed_bhutan`, so PhD shows on the website. A level shows on the website (chips, hero search, enquiry form, study area and college
  tables) only once a college shown on the website has it ticked.
- Enquiries: `Enquiry.field` ("Study area") and `level` (migration 0002); `Enquiry.subject` = "<area> (<level>)", else
  the old `program_name`, else "General enquiry" (admin list "Wants to study", dashboard, emails, thank-you page);
  older enquiries keep program, program name and intake (admin "From the old program pages", only when filled).
- Home "How applying works" (`#how`, `.hsx*`; design A, decided December 2026 from two mock-ups, modelled on Study in
  Japan's flowchart page): heading, a short line, then four bars "STEP 1" ... "STEP 4" (`content.STEPS`; the number
  after an orange edge on the left, the title in the middle, a chevron on the right, light peach bars) that open one at
  a time (`<details name="how">`, the first open) to the step's icon (navy circle, yellow line icon; the last orange)
  and text only (no "Explore study areas" or other buttons, removed December 2026, decided). No wavy underline, START flag or GOAL pill (decided). Narrower on phones,
  the title left-aligned.
- Home "Living in Bhutan" (`#living`, `.lv-*`): kicker "Before you arrive", three info cards with icons (Where you
  live, Student visa, Money; icons design B, decided December 2026: a hostel building, a passport with a globe and
  banknotes, white in a coloured circle with a light ring, orange / blue / green, `.lv-ico-c`, `.lv-ico--home/visa/money`) beside a "Rough monthly costs" card (maroon header "Per month, in <currency name>"; "Show in"
  currency buttons BTN INR BDT NPR USD AUD (`.lv-cur`, the chosen one maroon; no "Show in" label on phones), each
  `CostItem` with its amount as a pill in the chosen currency (every currency is in the page, `views._costs`; `site.js`
  shows one and keeps the choice in localStorage `sib-currency`; without JavaScript Nu. and no buttons); the guide note at
  the bottom, plus for converted currencies "Converted from Nu. at the rates of <date>, rounded." and the "Rates By
  Exchange Rate API" link its terms ask for). The Department of Immigration guideline link opens in a new tab
  (`target="_blank" rel="noopener"`, an external-link icon and screen-reader text "(opens in a new tab)").
- FAQ (moved off the home page, December 2026, decided): top menu "FAQ" to the right of Contact us, a dropdown with
  All questions and each category that has a question on the website (`.navdd--faq-top`, context processor `faq_menu`;
  in the folded menu it is the last item, `.navdd--faq-in`; on wide screens the header row doesn't wrap: gaps 18px / 16px).
  Page `/faq/` (`views.faq`, `faq.html`, url `core:faq`, in the sitemap): "Frequently asked questions", category pills
  (jump links), a section per category (`#<key>`, `.faqsec`; no "Can't find your answer?" band, removed December 2026, decided). Categories:
  `Faq.category` (`models.FAQ_CATEGORIES`: Studying in Bhutan, Applying, Costs and scholarships, Visa and arrival,
  Student life; migration 0036 sorted the first five; `faq_groups()`); admin FAQs has Category (box, column, filter).
  Footer Popular links "FAQ" (not the Why Bhutan menu, removed December 2026, decided: FAQ has its own top menu item). The question list keeps the old home design below:
- (Old home FAQ design, now used on the FAQ page) "Questions students ask" (`.faqx*`; a layout common on education sites, decided): heading and a
  short line on the left (sticky on wide screens); on the right one white panel of questions (no numbers, decided),
  each with a round chevron that turns and fills maroon when open; the open question gets a cream background and a
  maroon left edge. All start closed (decided); opening one closes the others (`<details name="faq">`); it slides open where the
  browser supports it. No buttons or links in this section (decided). One column under 900px.
- Home "Why choose Bhutan" (`#why`): the intro (the owner's text, December 2026: four short paragraphs in
  `.lead.why-intro`, from "In Bhutan, the lesson doesn't end at the classroom window." to "Study in Bhutan."), then design B (decided from two mock-ups, December 2026: the
  points' paragraphs removed, headings only): each heading (`content.WHY` titles, seven since "Affordable tuition fees" was added first, December 2026) with a yellow line icon on a navy square (`content.WHY_ICONS`, `.whyb-ic`). Each heading opens to
  its paragraph (dropdown design B, decided December 2026: a white card with a round + button; open, the card turns cream with an orange
  left edge and the button orange with a minus (not a cross, decided); all start closed and opening one closes the others, `<details name="why">`;
  `.whyd*` in `site.css`; the Affordable tuition fees text is from RUB's international students page, no amounts). Full screen: "Why choose Bhutan" and the intro across the full width (decided, December 2026:
  a narrow intro column left too much space above and below the video), then the seven headings on the left and the video
  on the right in the middle of their height (`.whyb.has-video`, grid areas "h h" "l l" "u v"); no video:
  the headings in two columns; under 1000px one column: heading, intro, the video, then the headings two a row; under
  560px one a row. Each heading is typed out letter by letter when it
  comes into view (no cursor, decided), once (`data-typewriter` in `site.js`, `.tw-c` in `site.css`: the letters are
  spans already in place but invisible, so nothing moves; an `.sr-only` copy for screen readers; plain text again when
  done; headings coming into view together start 0.25 s apart, 25 ms a letter; without JavaScript the text just shows).
- Home page promotion (design B, decided December 2026): `HomePromo` (one row made by migration 0026, off until switched
  on; admin "Home page promotion" under Settings opens it straight away, `HomePromoAdmin`,
  `admin/core/homepromo/change_form.html`: a live preview of the banner (`data-promo` + `data-photo-editor` in
  `admin_ui.js`, `.ppx-*` in admin.css), cards "Words on it" (Title, Small label (up to 80 characters, migration 0028), Button text, Text: a box of up to 300 characters, line breaks kept) and "Link and
  photo"; Show on website needs a Title). On the home page a photo banner (`core/_home_promo.html`, `.whypromo*` CSS) above
  the video beside the Why choose Bhutan headings, both in `.whyside`, centred against the headings (taller beside the video on wide screens, 300-340px, December 2026: the headings' + buttons made room; `.whyside:has(.whyvid) .whypromo`): the photo clear with no shading over it (decided; the words have a soft shadow), title and text near the top, the small saffron label
  bottom left and a white button bottom right (decided); the whole banner is the link (new tab); on hover only the button changes colour (decided). No photo: the campus photo; its photo is served
  by `home_promo_photo` (`/promotion/photo/`, only while shown, staff can preview). Switched off, the video is alone as
  before; with no video the banner is there on its own. First promotion: the summer programme
  (https://summerprogramme.dgi.edu.bt/, the default link; its title and line come from the owner, not made up).
- Home page video: `HomeVideo` (one row, migration 0008; admin "Home page video" under Settings opens it straight away,
  `HomeVideoAdmin`, `admin/core/homevideo/change_form.html`). Three sources, all kept (decided; `source`, migration 0012; YouTube link added December 2026, migration 0030):
  "Play from" as three option cards (Uploaded video / Facebook link / YouTube link: icon and title only, no line under them (decided); the chosen one maroon with a tick, the others' boxes
  dimmed, `.hv-*`, `data-hv-source` in `admin_ui.js`). Uploaded video: `video_file`, MP4 or WebM up to 1 GB (decided, December 2026)
  (`models.validate_video` checks it really is one), random name in `videos/`, old file removed when replaced; preview
  in the admin; "Uploading the video..." note while it sends. Served at `/video/` (`views.home_video_file`) only while
  shown (staff always), in parts (Range) for seeking; on the live site Nginx sends it (`VIDEO_X_ACCEL`, default =
  `DJANGO_BEHIND_PROXY`; X-Accel-Redirect to the internal `/protected-media/videos/` location), and the admin's Home
  page video address takes up to 1100 MB (its own Nginx location; Gunicorn `--timeout 180` to save it). While it uploads
  the admin's idle sign-out waits and keeps the session alive (`data-busy` on `<body>`, `admin_shell.js`), so a long upload is not lost. Facebook link: checked and tidied
  (`models.clean_facebook_video_url`). Also Title only (decided: no Length or Short line, migration 0015). The upload hint is only "MP4 or WebM, up to
  1 GB." (decided). No cover picture (removed December 2026, decided, migration 0032 deleted the field and its files).
  On the home page (`core/_home_video.html`, `.whyvid*`) it sits on the right of the Why choose Bhutan headings, below
  the full-width intro, in the middle of their height (full width above the headings under 1000px). No cover (decided
  December 2026, the owner: "remove cover page for home page video"; the old cover picture, "Video" badge, play button and
  player-style bar are gone): the real player shows straight away, in one rounded frame with a double line around it
  (decided, `.whyvid-ring`: a saffron line close to it, then a thin navy line further out, the page colour between); the
  title under the frame (`.whyvid-title`). Uploaded: the browser's own player, its first frame showing (`#t=0.1`,
  preload metadata); pause and end show our own panel over it (`site.js` `videoPanel`, `data-vplayer`): "Paused" with
  Resume and Watch from the start, or "Thanks for watching" with Watch again. Facebook: Facebook's plain player
  (`HomeVideo.embed_url`, an iframe, lazy; no Facebook script, no panel, so Facebook's own suggestions can show when it
  is paused); it loads with the page. YouTube link (decided December 2026; the owner chose YouTube only, not Instagram,
  TikTok or Vimeo): `youtube_url`, checked and tidied to https://www.youtube.com/watch?v=<id>
  (`models.clean_youtube_url`: watch, youtu.be, Shorts, live and embed links); YouTube's privacy-enhanced player
  (`HomeVideo.youtube_embed`, youtube-nocookie.com, rel=0, an iframe, lazy, no YouTube script) with its own thumbnail.
  CSP: `frame-src https://www.facebook.com https://web.facebook.com https://www.youtube-nocookie.com` (agreed with the
  site owner); `script-src` is only 'self' (Facebook's script no longer used). "Plays from Facebook/YouTube, which may set
  its own cookies" under it; the privacy page mentions both. Facebook and YouTube can't be reached from the development
  environment, so their players are untested there.
  Video courtesy (December 2026): optional `HomeVideo.courtesy` (admin box beside Title), shown under the frame as
  "Video courtesy: <name>" for any source (`.whyvid-credit`); optional "YouTube channel link" (`HomeVideo.channel_url`,
  migration 0031, checked by `models.clean_youtube_channel_url`: @handle, /channel/, /c/, /user/) shown on the same line
  at the bottom right (decided December 2026) as a "YouTube channel" pill with the red YouTube icon (`.whyvid-chan`, new
  tab), with or without a courtesy name.
- International students: its own page `/international-students/` (decided; was a home page section; `views.international`,
  `core/international.html`, url `core:international`, in the sitemap; 404 while the university is hidden). Header panel
  like the study area pages (globe icon, "International students", a line, chips Taught in English / IELTS 5.5 /
  Applications usually March to May, "Ask our team" and "Explore study areas"), then the four cards (`#intl`,
  `.intl-*`) and the link card. Header photo (design B, decided from two mock-ups, December 2026): `IntlPhoto` (one row,
  migration 0025; admin "International students photo" under Settings opens it straight away, `IntlPhotoAdmin`,
  `admin/core/intlphoto/change_form.html`: a small copy of the header as live preview (`data-photo-editor`, `.ipx-*` in
  `admin.css`), Choose photo, Remove the photo, "Describe the photo" (its alt text), Save, See it on the website; access
  row "International students photo" (View / Edit) under Website pages). PNG/JPG/WebP up to 5 MB (`validate_photo`),
  random name in `intl-photos/`, old file removed when replaced or removed; served at `/international-students/photo/`
  (`views.intl_photo`, public). With a photo it fills the left 42% of the header card edge to edge, the text on the
  right (`.intl-hero.has-photo`, `.intl-ph`); on phones a 16:9 band on top; no photo = the globe icon as before. "International students" in the top menu between Study areas and How to apply, and in
  the footer, both linking to this page (decided). Top menu: Why Bhutan, Study areas,
  International students, How to apply, Programme (a dropdown, decided December 2026: was the one "DGI Summer Programme" link; its links are the admin's "Programme menu" under Website pages (`MenuLink`, migration 0029 added DGI Summer Programme, https://summerprogramme.dgi.edu.bt/; `MenuLinkAdmin`, card page `admin/core/menulink/change_form.html`: Link text, Link address (https://... or a page here starting with /), Show on website, Order in lists; access row "Programme menu"); `context_processors.site` `menu_links`; another website opens in a new tab; no icons; none shown = no Programme menu. `.navdd*` in `site.css`: opens on hover or focus and by clicking the label (`data-navdd` in `site.js`; Escape or a click outside closes it); in the folded menu its links open indented under it), then Enquire now (renamed from Apply now, decided December 2026: students send an enquiry, they don't apply on this site) (no Living here or FAQ, removed, decided; both stay in the footer). The page is a short summary of RUB's international students page (read December 2026, FY 2026-27:
  ways to study, entry requirements (IELTS 5.5), how to apply (March to May, US$100 fee, documents, insurance),
  tuition fees as rules only (SAARC 1.5 times, others three times the government scholarship rate; no amounts, decided:
  amounts change yearly)), then a maroon link card to that page (`_intl_link.html`, the university's round logo, new
  tab, the whole card is the link; a white "Visit website" pill with an arrow on the right, yellow on hover, full width under the text on phones (design A, decided December 2026: was a small yellow icon), `.intl-go`). Also on the RUB university page, not on college pages. The address is
  `content.INTL_URLS` (by university slug); check RUB's page each year and update the summary if it changes.
- Home closing call to action (`.cta2*`): a full-width orange strip (not a card, decided) with a layered mountain range along the bottom (decided: the old single outline looked too simple; an inline SVG `.cta2-mtn` in `home.html`, three ridges with soft fades (far white, nearer navy), snow on the far peaks, the tall peaks on the right away from the text, stretched to the band with `preserveAspectRatio="none"`), "Ready to
  start your application?", a line, two ticked points (Documents checked, We apply with you; "Free of charge" removed, decided December 2026) and one
  saffron "Explore study areas" button (full width on phones). Kept compact (decided): `.band.cta2` padding 28-48px, the footer columns 28-40px above and 22-32px below.
- Logo (decided: the site owner's logo, December 2026; transparent pictures in `static/core/`): header (`base.html`
  `.logo`): the owner's new wide logo `logo-wide.webp` (December 2026: "Study in" orange, "BHUTAN" blue with the dzong in the B, a
  graduation cap and the roof line; made transparent and cropped from the owner's picture, 600 × 221; 56px tall, 42px on phones;
  alt "Study in Bhutan"; the round `logo-mark.webp` stays for the admin and sign-in pages; the browser tab has the new logo's "B", see below) with the tagline "Where
  Knowledge Meets Happiness" under it, as on the printed logo (decided): navy (#0a2642) Cormorant Garamond italics, the printed logo's tagline font (self-hosted, OFL, 600 italic
  only, `fonts.css`; 11px, 10px on phones, decided) between two
  short saffron-to-orange lines; no "STUDY IN BHUTAN" text beside it (decided: the mark already says it).
- Header design B (decided from three mock-ups, December 2026; `base.html`, `.tstrip` in
  `site.css`): a maroon contact strip above the header (phone and email from `content.CONTACT` as tel:/mailto: links with
  saffron icons, "Free help from our counsellors" on the right; it scrolls away, only the white header stays on top;
  hidden at 700px and under), then the logo, the links on the right (bold, the current page maroon with a saffron
  underline), then Enquire now (one button only, decided: an "Ask a counsellor" button beside it went to the same form and
  was removed).
- Top menu on small screens (1240px and under since the DGI Summer Programme link, December 2026; was 900px; decided from the owner's sketch): logo on the left, then a menu button
  (three lines, a cross when open; `.menubtn`, `data-menubtn`) and Enquire now on the right; the links open as a white
  panel under the header (`nav.top.has-menu.menu-open`, `site.js`): Escape, a click outside or choosing a link closes
  it; `aria-expanded`/`aria-controls="topmenu"`. Without JavaScript the button stays hidden and the links are a row. Sign-in pages: design A "Warm cream"
  (decided from three mock-ups, December 2026; the last block of `auth.css`): light cream background with a saffron glow
  and, along the bottom, the mountains and dzong cut from the top-left logo of the owner's logo sheet (`login-dzong.webp`,
  faded to 28%, its foot fading into the cream; decided from three mock-ups), the round mark only (`logo-mark.webp`, no tagline or white tile, 100px, 84px on phones), a card
  with a crisp edge (clear border, tight shadow, 14px corners), "Back to Website" a white pill (`logo-full.webp` removed). Admin sidebar and site name: the circle mark. Browser tab:
  `favicon-64.png` (the blue "B" with the dzong cut from the new logo, design A, decided December 2026: the full logo is unreadable at tab size; transparent around it), phones `apple-touch-icon.png` (the same "B" on white). The old mountain `logo.svg` was removed.
- Footer (`base.html`, `.foot2*`, every public page): dark band with a saffron top edge; "STUDY IN BHUTAN" as text (no logo, decided) and a short line;
  "Explore" (Study areas, How to apply, Living here, Questions) and "Contact" (email, phone and address from
  `content.CONTACT`: `.env` BUSINESS_EMAIL / BUSINESS_PHONE / BUSINESS_ADDRESS, empty = the office's details from the
  Study in Bhutan Facebook page: +975 77106892, info@sdpteltd.com, Cowin Apartment, Samdrupling Demkhong, GMC, 31101,
  Bhutan (`content.DEFAULT_*`); then Send us a question); under the brand line "Follow us" with social media icons in their brand colours (`core/_social.html`,
  `content.SOCIAL` from `.env` SOCIAL_FACEBOOK / SOCIAL_INSTAGRAM / SOCIAL_TIKTOK / SOCIAL_YOUTUBE (https addresses only)
  and SOCIAL_WHATSAPP (a number, linked as wa.me); new tab; only those set are shown, none set = no "Follow us") with saffron headings and icons; links without underline until hovered; a
  bottom bar with the copyright ("© <year> Study in Bhutan"; no "Not an official ..." line, removed, decided), Privacy and Back to top.
- College link icons (design A, decided December 2026): "What you can study", "Explore programs on the <label> website" and the college cards' "Programs on the <label> website" have their arrow in a small round badge (`.bico-b`; see-through white on a filled button, yellow on a white button and on card links; a diagonal arrow for the outside links instead of the box-and-arrow icon, a down arrow for "What you can study", `.bico-down`).
- Buttons and links (decided, like SD Education): `.btn` 12px corners, soft shadow, lifts on hover, optional arrow
  icon `.bico` that nudges right; `.btn.alt` white outlined, `.btn.saf` saffron (on maroon); links maroon with an
  offset underline; breadcrumbs muted, no underline, current page bold.
- Button and page label "Ask our team" (decided December 2026: was "Ask a counsellor"; the general enquiry page `/apply/`, the "Not sure yet?" card, the International students page; the Rough monthly costs note "ask our team for current figures" and the sample FAQ, December 2026).
- Plain, short wording; Australian English. Don't invent fees, deadlines or contact details: leave them empty.
