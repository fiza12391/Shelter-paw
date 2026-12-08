# AUDIT — Animal Shelter Management System (2026-12-07)

Live: http://3.26.226.123:5003 (port 5003, service animal-shelter). Stack: Flask + SQLite + Jinja + plain CSS. app.py 623 lines, 25 routes, schema.sql 63 lines, seed.py 208 lines.

## What is already good (keep, do not break)
- Passwords are hashed with werkzeug `generate_password_hash` / `check_password_hash`.
- `PRAGMA foreign_keys = ON` is set — but see below, the schema declares no FKs.
- Parameterised queries (`?` placeholders) throughout.
- Ownership checks exist on adoption applications (only the owner can edit/cancel a pending application).
- Seeded demo data is real and coherent: 12 animals (6 available, 2 adopted, 2 foster, 2 medical hold), 7 adoption applications (4 pending, 2 approved, 1 rejected), 10 medical records, 6 staff/volunteers.

## Gaps found (fix in the upgrade)
1. **No CSRF protection anywhere** (0 matches). Add a per-session token, validate on every POST.
2. **Hardcoded secret key**: `app.config["SECRET_KEY"] = "animal-shelter-secret-key"`. Move to env var with a generated persisted fallback; document admin setup.
3. **Zero FOREIGN KEY declarations in schema.sql** (grep count 0). Add real FKs (medical.animal_id → animals, applications.animal_id/user_id → animals/users, etc.).
4. **No user roles at all**: the users table has NO role column (the only "role" in the code is the staff job title). Add a full role system (Super Admin, Admin, Shelter Manager, Veterinarian, Staff, Volunteer, Adopter) with backend decorators, per-role dashboards, and backend enforcement — not just hidden buttons.
5. **Sessions unhardened**: no PERMANENT_SESSION_LIFETIME, no cookie flags. Harden.
6. **No audit logging table** — no record of who changed what (adoptions approved, animals deleted, etc.).
7. **Design**: 97-line plain CSS, system-ui font, top nav only. Needs full enterprise redesign: sidebar, warm white / forest green / soft neutrals identity, dark/light mode, real charts from DB data.
8. **Missing modules** (per upgrade brief): vaccination schedules + reminders, prescriptions & treatment records, appointment scheduling, adoption contracts, foster home management, rescue/intake management, feeding schedules, inventory & medicine management, donations & financial management with donor profiles/history, shelter capacity monitoring, lost & found animals, health analytics, emergency/critical-care tracking, printable medical & adoption reports (PDF), notifications/activity feed, global search, sorting + pagination on all tables.
9. **No file-upload handling yet** — if animal photos are added, enforce whitelist, size limit, safe filenames.

## Data to preserve
- Existing SQLite DB (`shelter.db`) and all seeded rows. Migrate with ALTER TABLE / new tables; never wipe. Seed additions must be idempotent.
- Existing demo logins must keep working (admin admin@shelter.local / admin123; students ayesha@, bilal@, hira@, danish@student.uol.edu.pk / student123).
