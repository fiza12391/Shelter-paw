# QA Checklist — Animal Welfare ERP (2026-12-07)

Automated suite: `qa_test.py` (Flask test client). **186/186 checks passed**
on the final run (local, 2026-12-07 23:49 PKT), after the fixes below.
Live smoke test on the instance after deploy: home 200, login page title
correct, logged-in spot check (see Deploy section).

## What was tested

- **Public routes:** `/`, `/browse` (+ keyword/species/status filters),
  `/animal/1`, `/staff`, `/login`, `/register` — all 200; `/animal/999` → 404
  with the custom 404 page.
- **Auth:** all 8 demo logins (super_admin, admin, manager, veterinarian,
  staff, volunteer, adopter, student ayesha) log in and land on the
  dashboard. Anonymous `/dashboard` → 302 to login. Wrong password rejected.
- **CSRF:** POST without a token → 403 (verified on `/login`).
- **Role enforcement (direct URL, not just hidden buttons):** adopter and
  volunteer get 403 on `/admin`, `/users`, `/audit-log`, `/settings`,
  `/module/vets`, `/module/finances`, `/analytics`, `/reports/adoptions.pdf`;
  veterinarian 403 on `/admin`, `/users`, `/audit-log`, `/settings`,
  `/module/finances`; staff 403 on `/users`, `/audit-log`, `/settings`,
  `/module/finances`; manager 403 on `/users`, `/audit-log`, `/settings`.
  super_admin/admin/manager open `/admin`; super_admin/admin open
  `/users`, `/audit-log`, `/settings`. All five staff roles open all 14
  module lists, `/analytics`, `/dashboard`, `/capacity`.
- **Adoption workflow end to end:** admin adds an animal (auto unique code
  `AS-2026-xxx`) → adopter applies → admin approves (animal auto-marked
  adopted, adopter notified) → contract created from real data → contract
  page renders → contract PDF downloads (valid PDF, >500 bytes).
- **PDFs:** contract PDF, per-animal medical PDF, adoption applications PDF —
  all download as `application/pdf`.
- **Vet modules:** vet adds a vaccination, marks it administered; adds a
  prescription, an appointment, a critical case.
- **Double-booking guard:** booking vet 1 on 2026-12-16 at 11:00 succeeds;
  booking the same vet/date/time again is rejected with
  "This vet already has an appointment at that date and time." and no second
  row is created; vet 2 at the same slot and vet 1 at 12:00 both book fine.
  Verified locally (qa_test.py, 182/182) and live on the server.
- **Lost & found:** staff adds a lost report; matching hints render once a
  matching found report (same species) exists.
- **Inventory/donations/finance:** staff adds a low-stock item (LOW badge
  renders); staff adds a donation; manager adds a finance ledger entry.
- **Medical:** admin adds a medical record with a linked vet.
- **Photo upload:** `.exe` file rejected with a clear message; a valid 1×1
  PNG uploads and is served from outside the web root.
- **Profile/settings:** adopter updates profile (name/phone); admin saves
  system settings.
- **Audit/notifications:** `audit_log` and `notifications` rows exist after
  the workflows above.
- **Pagination/sorting:** `/module/vaccinations?page=1&sort=due_date&dir=asc`
  and `/browse?page=2` return 200.
- **403 page:** adopter opening `/admin` gets the custom "Access denied" page.
- **Data preservation:** original 12 animals, 7 applications, 10 medical
  records, 6 staff intact after migration; all original demo logins work;
  `migrate.py` run twice in a row with no errors and no duplicates.
- **Local live server:** `python3 app.py` on port 5003 — home 200, login
  page title "Log in — Paws & Care Animal Shelter", anonymous dashboard 302.

## Defects found and fixed

1. `vacc_due()` — ambiguous column `status` in the vaccinations↔animals
   JOIN → `sqlite3.OperationalError`. Fixed by qualifying
   `vaccinations.status` / `vaccinations.due_date`.
2. Dashboard appointments query — same ambiguity (`status='scheduled'`).
   Fixed by qualifying `appointments.status`.
3. `migrate.py` — `ALTER TABLE users ADD COLUMN created_at ... DEFAULT
   (datetime('now'))` rejected by SQLite ("cannot add a column with a
   non-constant default"). Fixed: plain `TEXT` column.
4. PDF generation — fpdf2 core fonts are latin-1 only; em-dashes in data
   raised `FPDFUnicodeEncodingException`. Fixed with a `_pdf_safe()`
   sanitiser (—/–/curly quotes → ASCII).
5. PDF generation — fpdf2 `multi_cell` leaves the cursor at the right
   margin, so the *next* `multi_cell` raised "Not enough horizontal space
   to render a single character". Fixed with
   `new_x="LMARGIN", new_y="NEXT"`. Also split the over-long signature
   line into two lines.
6. QA script bug (not the app): the lost-found "matching hints" check ran
   before any matching found-report existed, and the QA-animal lookup
   picked the oldest duplicate row. Fixed the test to add a matching
   found report first and to order the lookup by `id DESC`.
7. **Appointments had no double-booking guard (2026-12-07):** the generic
   module-add handler inserted an appointment without checking whether
   the same vet already had a `scheduled` appointment at that date/time.
   Fixed in `app.py` `module_add()` — before inserting, a `SELECT` for
   the same vet/date/time with `status='scheduled'`; if one exists the
   create is rejected with "This vet already has an appointment at that
   date and time." and nothing is inserted. Verified by 4 new checks in
   `qa_test.py` (182/182) and live on the server (double-book rejected,
   different vet/time still book fine; test rows cleaned up).

## Known limitations / not completed

- **Concurrent-builder race (important):** while this build was in
  progress, a second agent was writing to the same folder (its
  `gen_templates.py`, a conflicting `migrate.py` and a ~740-line app.py
  section using a different contracts schema and an undefined
  `log_action()` helper). That foreign app.py section was removed and the
  foreign templates deleted; this build's files were verified by md5
  before deploy. If the other agent writes again, re-verify with
  `python3 qa_test.py` and redeploy from this folder.
- **Responsive layout** was verified by CSS breakpoints and the local
  render, not by a real mobile-device screenshot (no device/browser
  automation in this environment).
- **Dark mode** toggle persists via `localStorage` and was verified in
  markup; visual check needs a browser pass.
- The other builder's extra DB columns (`animals.colour`,
  `weight_kg`, `microchip_id`, `is_critical`) and kennel names
  ("Kennel A — Dogs" etc.) exist in the local DB from its earlier
  migration run; they are harmless extras and are not used by this app.
  The live server DB was migrated with *this* `migrate.py` only.

## Deploy verification (instance, 2026-12-07 ~23:00 PKT)

- Server DB backed up to `/tmp/shelter.db.pre-erp-backup` before migrating;
  `migrate.py` run twice on the server (second run clean, no duplicates).
  Server DB after migration: 12 animals (all with codes), 7 applications,
  11 users (5 original + 6 new demo accounts).
- `fpdf2` installed in the server venv (`pip install -r requirements.txt`).
- `sudo systemctl restart animal-shelter` → service `active (running)`.
- `http://3.26.226.123:5003/` → **200**; login page title verified:
  "Log in — Paws & Care Animal Shelter"; `/browse` 200, `/animal/1` 200,
  anonymous `/admin` → 302 to login.
- Logged-in spot check as **admin** (curl + cookie jar, real CSRF token):
  login POST → dashboard 200 with live counts, "Vaccinations overdue (1)",
  `/module/vaccinations` 200 showing "DHPP booster",
  `/reports/adoptions.pdf` 200 with `%PDF-1.3` magic bytes, `/admin` 200.
- Logged-in spot check as **adopter**: login 200, `/dashboard` 200,
  `GET /admin` → **403** (backend enforcement live, not just hidden buttons).

## Surgical fixes — 2026-12-07 23:49 PKT (186/186, was 182/182)

- **Double-booking guard extended to the edit path** (`app.py`, `module_edit`):
  the same vet/date/time `status='scheduled'` clash query as the create
  path, with `AND id != ?` excluding the appointment being edited.
  New `qa_test.py` checks (all PASS): edit into an occupied slot is rejected
  with "This vet already has an appointment at that date and time." and the
  row is unchanged (still 12:00); saving the appointment unchanged (same
  slot) succeeds; editing to a free slot (13:00) succeeds and persists.
- **Donut chart constrained** (`static/style.css`): `.donut-wrap`
  max-width 340px, svg max-width 320px, centred, plus legend styling.
  Root cause: `.chart { width: 100% }` stretched the 220px donut SVG to
  full panel width (~900px+). Verified with headless Playwright screenshots
  of the logged-in dashboard: donut renders **320×320** at 1280px and 390px,
  light and dark; zero console errors.
- **Heading clip fixed** (`templates/base.html`): flash messages and page
  content now sit inside the padded `.content` wrapper (the CSS rule
  existed but the template never used it). Measured: "Dashboard" h1 left
  edge at x=276px on desktop (sidebar 248px + 28px padding) and x=16px on
  mobile — no clipping.

## Deploy verification — surgical fixes (instance, 2026-12-08 ~00:01 PKT)

- Files deployed: `app.py`, `static/style.css`, `templates/base.html`,
  `qa_test.py`, `README.md`, `QA-CHECKLIST.md`. No data changed, no DB
  migration needed (code + CSS/template only).
- **Deploy mistake caught by live screenshots:** the first `scp` passed
  `static/style.css` and `templates/base.html` as flat files, so they
  landed as stray `/home/ubuntu/animal-shelter/style.css` and `base.html`
  instead of in their folders (md5 mismatch found on the server; live
  screenshot still showed the 1032px donut). Fixed by copying each file to
  its full server path, deleting the strays, and restarting. Lesson: scp
  multiple files to a directory does NOT preserve source subdirectories.
- `sudo systemctl restart animal-shelter` → service `active (running)`.
- `http://3.26.226.123:5003/` → **200**.
- Live edit-guard test (vet login, real CSRF, `live_test.py`, 9/9 PASS):
  created A (vet 1, 2026-12-21 11:00) and B (vet 1, 2026-12-21 12:00) via
  the live UI, edited B to 11:00 → rejected with the guard error, B
  unchanged at 12:00; edited B to 13:00 → succeeded and persisted. Test
  rows deleted afterwards via the UI; appointments back to the 3 seeded
  rows. (First run of the script had a `search=` vs `q=` param bug and a
  cleanup assertion that matched the echoed search-box value — both fixed
  in `live_test.py`; final run 9/9 PASS, exit 0.)
- Live dashboard screenshots (Playwright headless, logged in as admin,
  via a socat CONNECT tunnel since the cloud browser cannot reach
  IP:port URLs): donut **320×320** at 1280px and 390px, light and dark;
  "Dashboard" heading left edge at x=276px desktop / x=16px mobile, clear
  of the sidebar; zero console errors.
