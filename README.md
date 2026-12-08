# Paws & Care — Animal Welfare, Veterinary & Shelter Management ERP

A production-style ERP for running an animal shelter: animal registration
with unique IDs, veterinary care, vaccinations, prescriptions, appointments,
adoption workflow with printable/PDF contracts, foster homes, rescue &
intake, feeding, inventory, donations & finance, capacity monitoring,
lost & found with matching hints, health analytics (server-rendered SVG
charts), critical-care tracking, notifications, activity feed, audit log,
global search, and role-based access for seven roles.

**For:** Fiza Naeem (SAP 70187394). This replaces the old Campus Lost & Found
app on port 5003.

**Live:** http://3.26.226.123:5003

**Stack:** Python Flask + SQLite (plain `sqlite3`, no ORM) + Jinja templates +
custom plain CSS (no Bootstrap, no chart CDN). PDF reports via `fpdf2`.

## Project structure

```
animal-shelter/
├── app.py               # the whole ERP: auth, roles, CSRF, animals, vet modules,
│                        # adoptions + contracts, foster, intake, feeding, inventory,
│                        # donations/finance, capacity, lost & found, critical care,
│                        # analytics, notifications, audit log, settings, PDFs
├── schema.sql           # full schema with real FOREIGN KEYs on every relation
├── migrate.py           # in-place migration (ALTER TABLE / CREATE TABLE IF NOT
│                        # EXISTS) — NEVER wipes shelter.db; safe to re-run
├── seed.py              # original demo data (5 users, 12 animals, 7 applications,
│                        # 10 medical records, 6 staff) — kept for fresh installs
├── shelter.db           # SQLite database (created by seed.py / migrate.py)
├── requirements.txt     # flask, fpdf2
├── qa_test.py           # automated QA: 178 checks (routes, forms, roles, PDFs)
├── QA-CHECKLIST.md      # what was tested and fixed
├── static/style.css     # enterprise design: warm white / forest green, dark mode
└── templates/           # base (sidebar), dashboard, module list/form, contracts,
                         # analytics, capacity, settings, audit, users, …
```

Photos uploaded for animals are stored **outside the web root** in
`../animal-shelter-uploads/` (sibling of the app folder), served only to
logged-in users via `/uploads/<filename>`. Only PNG/JPG/JPEG/WebP, max 2 MB,
safe filenames.

## Roles (backend-enforced, not just hidden buttons)

| Role | What they can do |
| --- | --- |
| Super Admin | Everything, including granting the Super Admin role and system settings |
| Admin | Everything except granting Super Admin; users & roles, settings, audit log |
| Shelter Manager | Animals, medical, vet modules, adoptions, foster, inventory, finance, contracts |
| Veterinarian | Medical, vaccinations, prescriptions, appointments, critical care (no finance/users/settings) |
| Staff | Animals, medical, vet modules, foster, intake, feeding, inventory, donations, lost & found |
| Volunteer | Browse, apply, lost & found viewing; no admin/module editing |
| Adopter | Browse, apply to adopt, own applications/contracts, profile, notifications |

Every protected route checks the role on the server; a direct URL as the
wrong role returns **403**. The dashboard is per-role (adopters see their own
applications; staff see vaccinations due, critical cases, low stock, finance).

## Demo logins (created by `migrate.py`, idempotent)

| Role | Email | Password |
| --- | --- | --- |
| Super Admin | `superadmin@shelter.local` | `super123` |
| Admin | `admin@shelter.local` | `admin123` |
| Shelter Manager | `manager@shelter.local` | `manager123` |
| Veterinarian | `vet@shelter.local` | `vet123` |
| Staff | `staff@shelter.local` | `staff123` |
| Volunteer | `volunteer@shelter.local` | `volunteer123` |
| Adopter | `adopter@shelter.local` | `adopter123` |
| Adopter (student) | `ayesha@student.uol.edu.pk` | `student123` |
| Adopter (student) | `bilal@student.uol.edu.pk` | `student123` |
| Adopter (student) | `hira@student.uol.edu.pk` | `student123` |
| Adopter (student) | `danish@student.uol.edu.pk` | `student123` |

New sign-ups join as Adopters; an admin promotes them under **Users & Roles**.

## Security

- Passwords hashed with `werkzeug.security` (`generate/check_password_hash`).
- **CSRF:** a per-session token, validated on **every** POST (missing/wrong
  token → 403). All forms carry the token.
- **Secret key:** set the `SHELTER_SECRET_KEY` environment variable. If it is
  not set, a random 256-bit key is generated once and persisted to
  `.secret_key` (mode 0600) — never hardcoded. Admin setup: create that env
  var in the systemd unit (`Environment=SHELTER_SECRET_KEY=...`) and restart.
- Sessions hardened: 8-hour permanent lifetime, `HttpOnly`, `SameSite=Lax`.
- All queries parameterised; inputs validated and length-limited server-side.
- **Audit log:** every important change (animal add/edit/delete, approvals,
  contracts, role changes, settings) is written to `audit_log` and shown in
  **Audit Log** (admin) plus the **Activity Feed**.
- **Notifications:** real DB rows — new applications notify staff, approvals
  notify the applicant; mark read / mark all read.

## Features (all database-backed, every button works)

- **Animals:** unique ID (`AS-2026-001`…), breed, age, gender, health,
  vaccination, kennel, photo upload, full profile with medical history,
  vaccinations, prescriptions, feeding and rescue/intake details.
- **Veterinary:** managed vets (licence, specialisation), linked to medical
  records, prescriptions and appointments.
- **Vaccinations:** due dates; dashboard shows due-in-14-days and overdue;
  "Mark given" action; list filters for due/overdue.
- **Prescriptions & treatments:** medicine, dosage, frequency, dates, outcome.
- **Appointments:** animal + vet + date/time + reason + status.
  **Double-booking guard (2026-12-07):** creating an appointment is rejected
  with "This vet already has an appointment at that date and time." when the
  same vet already has a `scheduled` appointment at that date and time.
  Completed/cancelled/no-show slots do not block; a different vet or a
  different time still books fine. **Extended 2026-12-07 (23:49 PKT) to the
  edit path:** moving an existing appointment into an occupied slot is
  rejected with the same error and the appointment is left unchanged; the
  appointment being edited is excluded from the clash check, so saving it
  unchanged still works.
- **Adoptions:** apply → approve/reject → animal auto-marked adopted →
  **adoption contract** generated from the real application (printable page
  and PDF download).
- **Foster:** foster families (capacity) and placements (animal → family,
  dates, status).
- **Rescue & intake:** found location, rescuer, condition, intake date,
  linked to the animal.
- **Feeding:** per-animal food, amount, times, notes.
- **Inventory & medicine:** stock quantities, low-stock alerts (badge +
  dashboard + filter), expiry, price; medicines linked to treatments via
  prescription records.
- **Donations & finance:** donor profiles with donation history and totals,
  donations, and an income/expense ledger with totals and net.
- **Capacity:** per-kennel capacity vs occupancy with progress bars, on the
  dashboard and a dedicated page.
- **Lost & found:** lost/found reports with **matching hints** (same species,
  opposite report type, open) shown under each report.
- **Health analytics:** animals by health status, by species, treatments over
  time — server-rendered SVG charts from live DB data.
- **Critical care:** severity, status workflow (open → in treatment →
  stable → resolved), dedicated board and dashboard section.
- **Reports (PDF):** medical report per animal, adoption contract, adoption
  applications report — all `fpdf2`, real data.
- **Search & tables:** global search (animals, people, donations); every
  table has search, sorting and pagination.
- **Design:** sidebar navigation, warm white / forest green, Fraunces +
  Inter typography, dark/light toggle persisted in the browser, responsive
  desktop/tablet/mobile, loading/empty states, 404/403/500 pages.
  **Dashboard layout fix (2026-12-07, 23:49 PKT):** the "Animals by status"
  donut is capped at 320px (`.donut-wrap` max-width 340px) so it can no
  longer blow out to full panel width; page content now sits inside the
  padded `.content` wrapper in `base.html`, so headings no longer sit
  flush against the sidebar edge. Verified with headless screenshots of
  the logged-in dashboard at 1280px and 390px, light and dark.

## Run locally

```bash
cd animal-shelter
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt   # flask, fpdf2
python3 seed.py                   # fresh DB + original demo data (only if no DB)
python3 migrate.py                # roles, new tables, demo accounts, new-module seed
python3 app.py
```

Open **http://localhost:5003**

To start fresh, delete `shelter.db` and run `python3 seed.py && python3 migrate.py`.
Never delete the live database to "fix" it — run `migrate.py` instead.

## Deploy on the class EC2 instance (port 5003, service `animal-shelter`)

```bash
# from this folder, via the egress proxy (see DEPLOY notes in the repo root)
scp -o ProxyCommand="socat - PROXY:hatch-egress-proxy:%h:%p,proxyport=3128,proxyauth=$auth" \
    -i ~/.ssh/id_ed25519 -r app.py schema.sql migrate.py seed.py requirements.txt \
    static templates ubuntu@3.26.226.123:/home/ubuntu/animal-shelter/
ssh -o ProxyCommand="..." -i ~/.ssh/id_ed25519 ubuntu@3.26.226.123 \
    'cd /home/ubuntu/animal-shelter && ./venv/bin/pip install -q -r requirements.txt \
     && ./venv/bin/python migrate.py && sudo systemctl restart animal-shelter'
curl -s -o /dev/null -w "%{http_code}\n" http://3.26.226.123:5003/
```

The service runs `gunicorn -b 0.0.0.0:5003 app:app` from
`/home/ubuntu/animal-shelter` and restarts on boot (`Restart=always`).
**Run `migrate.py` on the server DB — never replace the live `shelter.db`.**

## 2-minute class demo script

> "This is the Animal Welfare ERP. Shelters still track animals on paper —
> who is available, who applied, who needs a vet. This puts all of it in one
> place, with roles so a volunteer cannot do an admin's job."
>
> 1. **Dashboard (20s):** log in as the manager. "Live counts, vaccinations
>    overdue, critical cases, low stock, capacity bars and finance — all from
>    the real database, with charts drawn on the server."
> 2. **Adopt (30s):** log in as an adopter, open Luna, apply. "As the admin
>    I approve it — Luna is marked adopted, the adopter is notified, and I
>    create the adoption contract and download it as a PDF."
> 3. **Vet (30s):** log in as the vet. "Vaccinations due this week, a
>    prescription with dosage and outcome, and tomorrow's appointments."
> 4. **Roles (20s):** open `/admin` as the adopter. "403 — the server
>    refuses, not just the button hiding."
> 5. **Money & stock (20s):** "Donors with their history, the income/expense
>    ledger, and inventory flagging the DHPP vaccine as low stock."

## Run with Docker

```bash
cd animal-shelter
# Build the offline wheelhouse first (the Dockerfile installs from it):
python3 -m pip wheel --no-cache-dir -w vendor -r requirements.txt
docker build -t animal-shelter:latest .
docker run -d --name animal-shelter -p 5003:5003 \
  -e SHELTER_SECRET_KEY='put-a-long-random-secret-here' \
  animal-shelter:latest
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5003/   # expect 200
```

- **Database bootstrap (automatic):** `app.py` only calls `init_db()` when
  run directly (`python3 app.py`), so under gunicorn the tables would never
  be created. The container therefore runs the app's own `migrate.py` first
  (same pre-start step as the EC2 deploy above): it applies `schema.sql`
  (`CREATE TABLE IF NOT EXISTS`) and adds the demo accounts and module seed
  rows. It never wipes `shelter.db`, so restarting the container is safe.
  `seed.py` is **not** run in the container — it deletes the database.
- **Secret key:** set `SHELTER_SECRET_KEY` (shown above). If it is unset,
  the app generates a random key and persists it to `.secret_key` inside
  the container — sessions then reset whenever the container is replaced.
  No secret is baked into the image.
- **Demo logins** in the container are the same as in the table above
  (created by `migrate.py` on first start).
- **Uploads:** animal photos are stored outside the app folder in
  `../animal-shelter-uploads/` (`/animal-shelter-uploads` in the container).
  For uploads to survive container replacement, mount it as a volume:
  `-v animal-shelter-uploads:/animal-shelter-uploads`. The SQLite file
  itself lives inside the container at `/app/shelter.db` and is likewise
  lost on replacement unless you mount `/app/shelter.db` or a volume on
  `/app` — for a demo this is fine; for anything real, mount a volume.
- **One worker only:** gunicorn runs with `--workers 1` because SQLite
  does not cope well with several writers; do not raise it.
- **No docker-compose.yml is shipped.** The `docker run` command above is
  the whole setup; if you want Compose, it is just that command written as
  a service (image `animal-shelter:latest`, port `5003:5003`, environment
  `SHELTER_SECRET_KEY`, optional volumes above).

## CI (Jenkins)

`Jenkinsfile` (declarative pipeline, `agent any`) runs five stages:

1. **Checkout** — `git url 'file:///home/hatch/workspace/projects/animal-shelter'`,
   branch `main`. (That `file://` URL only works while Jenkins runs on the
   same VM/host as this repo; on another host, point it at the GitHub remote.)
2. **Test** — creates a throwaway `.ci-venv`, installs `requirements.txt`,
   runs the documented fresh-install sequence (`seed.py && migrate.py`,
   because a fresh checkout has no `shelter.db` and the QA logins only
   exist after `migrate.py`), then runs `qa_test.py` (178 checks via the
   Flask test client) and saves its output to `qa-test.log`.
3. **Docker Build** — `docker build -t animal-shelter:latest .`
4. **Smoke Test** — runs the image detached as `animal-shelter-smoke` on
   port 5003, retries `curl http://localhost:5003/` for up to 30s, then
   requires `curl -f` (HTTP 200).
5. **Archive** — archives `qa-test.log` as a build artifact.

`post { always }` stops and removes the `animal-shelter-smoke` container,
even when a stage fails, so a failed run never leaves a container holding
port 5003.
