-- Animal Shelter ERP — database schema (fresh installs)
-- Run: sqlite3 shelter.db < schema.sql  (or python3 seed.py / migrate.py)
-- All tables declare real FOREIGN KEYs. Existing live DBs are upgraded
-- by migrate.py (ALTER TABLE / CREATE TABLE IF NOT EXISTS), never wiped.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    role          TEXT NOT NULL DEFAULT 'adopter'
                  CHECK (role IN ('super_admin','admin','manager','veterinarian','staff','volunteer','adopter')),
    phone         TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS staff (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    role         TEXT NOT NULL,
    phone        TEXT NOT NULL,
    email        TEXT,
    shift        TEXT NOT NULL DEFAULT 'Morning',
    is_volunteer INTEGER NOT NULL DEFAULT 0,
    status       TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','on leave','inactive')),
    user_id      INTEGER REFERENCES users(id) ON DELETE SET NULL,
    joined_at    TEXT NOT NULL DEFAULT (date('now'))
);

CREATE TABLE IF NOT EXISTS kennels (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL UNIQUE,
    area     TEXT NOT NULL,
    capacity INTEGER NOT NULL DEFAULT 10 CHECK (capacity >= 0)
);

CREATE TABLE IF NOT EXISTS animals (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_code         TEXT UNIQUE,
    name                TEXT NOT NULL,
    species             TEXT NOT NULL CHECK (species IN ('dog','cat','rabbit','parrot','other')),
    breed               TEXT NOT NULL,
    age_years           REAL NOT NULL,
    gender              TEXT NOT NULL CHECK (gender IN ('male','female')),
    health_status       TEXT NOT NULL,
    vaccination_status  TEXT NOT NULL CHECK (vaccination_status IN ('vaccinated','partially vaccinated','not vaccinated')),
    intake_date         TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'available'
                        CHECK (status IN ('available','adopted','foster','medical hold')),
    description         TEXT NOT NULL,
    kennel_id           INTEGER REFERENCES kennels(id) ON DELETE SET NULL,
    photo_filename      TEXT,
    added_by            INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at          TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS applications (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    animal_id      INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    applicant_name TEXT NOT NULL,
    phone          TEXT NOT NULL,
    address        TEXT NOT NULL,
    reason         TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','approved','rejected')),
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    decided_at     TEXT
);

CREATE TABLE IF NOT EXISTS vets (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL,
    specialization TEXT,
    phone          TEXT,
    email          TEXT,
    license_no     TEXT,
    active         INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS medical_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id   INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    record_date TEXT NOT NULL,
    treatment   TEXT NOT NULL,
    vet         TEXT NOT NULL,
    vet_id      INTEGER REFERENCES vets(id) ON DELETE SET NULL,
    notes       TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS vaccinations (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id         INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vaccine_name      TEXT NOT NULL,
    due_date          TEXT NOT NULL,
    administered_date TEXT,
    status            TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled','administered','overdue','cancelled')),
    vet_id            INTEGER REFERENCES vets(id) ON DELETE SET NULL,
    notes             TEXT
);

CREATE TABLE IF NOT EXISTS prescriptions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id   INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vet_id      INTEGER REFERENCES vets(id) ON DELETE SET NULL,
    medicine    TEXT NOT NULL,
    dosage      TEXT NOT NULL,
    frequency   TEXT,
    start_date  TEXT,
    end_date    TEXT,
    outcome     TEXT,
    notes       TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id   INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vet_id      INTEGER REFERENCES vets(id) ON DELETE SET NULL,
    appt_date   TEXT NOT NULL,
    appt_time   TEXT NOT NULL,
    reason      TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled','completed','cancelled','no-show')),
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS contracts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    animal_id      INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    adopter_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    terms          TEXT NOT NULL,
    signed_date    TEXT,
    status         TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','signed','cancelled'))
);

CREATE TABLE IF NOT EXISTS foster_families (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL,
    phone    TEXT NOT NULL,
    email    TEXT,
    address  TEXT,
    capacity INTEGER NOT NULL DEFAULT 1,
    active   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS foster_placements (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id  INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    family_id  INTEGER NOT NULL REFERENCES foster_families(id) ON DELETE CASCADE,
    start_date TEXT NOT NULL,
    end_date   TEXT,
    status     TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','completed','ended')),
    notes      TEXT
);

CREATE TABLE IF NOT EXISTS intakes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id      INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    found_location TEXT NOT NULL,
    rescuer_name   TEXT,
    rescuer_phone  TEXT,
    condition      TEXT,
    intake_date    TEXT NOT NULL,
    notes          TEXT
);

CREATE TABLE IF NOT EXISTS feeding (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    food      TEXT NOT NULL,
    amount    TEXT,
    times     TEXT NOT NULL,
    notes     TEXT
);

CREATE TABLE IF NOT EXISTS inventory (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    category      TEXT NOT NULL,
    quantity      INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    unit          TEXT NOT NULL DEFAULT 'units',
    low_threshold INTEGER NOT NULL DEFAULT 5,
    expiry_date   TEXT,
    price         REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS donors (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL,
    email   TEXT,
    phone   TEXT,
    address TEXT
);

CREATE TABLE IF NOT EXISTS donations (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id      INTEGER NOT NULL REFERENCES donors(id) ON DELETE CASCADE,
    amount        REAL NOT NULL CHECK (amount > 0),
    donation_date TEXT NOT NULL,
    method        TEXT NOT NULL DEFAULT 'cash',
    notes         TEXT,
    created_by    INTEGER REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS finances (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL CHECK (kind IN ('income','expense')),
    category    TEXT NOT NULL,
    amount      REAL NOT NULL CHECK (amount > 0),
    txn_date    TEXT NOT NULL,
    description TEXT,
    created_by  INTEGER REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS lost_found (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    report_type    TEXT NOT NULL CHECK (report_type IN ('lost','found')),
    species        TEXT NOT NULL,
    breed          TEXT,
    color          TEXT,
    location       TEXT NOT NULL,
    reporter_name  TEXT NOT NULL,
    reporter_phone TEXT,
    report_date    TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','matched','reunited','closed')),
    description    TEXT,
    animal_id      INTEGER REFERENCES animals(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS critical_cases (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id       INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    severity        TEXT NOT NULL CHECK (severity IN ('critical','serious','watch')),
    description     TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','in treatment','stable','resolved')),
    reported_date   TEXT NOT NULL,
    resolved_date   TEXT,
    assigned_vet_id INTEGER REFERENCES vets(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
    title      TEXT NOT NULL,
    message    TEXT NOT NULL,
    link       TEXT,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS activity (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     TEXT NOT NULL,
    details    TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     TEXT NOT NULL,
    entity     TEXT,
    entity_id  INTEGER,
    details    TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
