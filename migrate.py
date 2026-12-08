"""Migrate the live shelter.db in place — NEVER wipe it.
Adds the role column, new tables (real FOREIGN KEYs, from schema.sql),
new columns, demo accounts for every role, and idempotent seed rows
for the new modules. Safe to run repeatedly. Run: python3 migrate.py
NOTE: this file matches app.py's schema (contracts.adopter_id,
vaccinations.status in scheduled/administered/overdue/cancelled).
"""
import os, sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "shelter.db")

def cols(db, table):
    return [r[1] for r in db.execute(f"PRAGMA table_info({table})")]

def add_col(db, table, coldef):
    name = coldef.split()[0]
    if name not in cols(db, table):
        db.execute(f"ALTER TABLE {table} ADD COLUMN {coldef}")
        print(f"  + column {table}.{name}")

def migrate():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(BASE_DIR, "schema.sql")) as f:
        db.executescript(f.read())
    add_col(db, "users", "role TEXT NOT NULL DEFAULT 'adopter'")
    add_col(db, "users", "phone TEXT")
    add_col(db, "users", "created_at TEXT")
    add_col(db, "staff", "status TEXT NOT NULL DEFAULT 'active'")
    add_col(db, "staff", "user_id INTEGER REFERENCES users(id)")
    add_col(db, "animals", "animal_code TEXT")  # UNIQUE enforced via index below (SQLite forbids UNIQUE in ADD COLUMN)
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_animals_code ON animals(animal_code) WHERE animal_code IS NOT NULL")
    add_col(db, "animals", "kennel_id INTEGER REFERENCES kennels(id)")
    add_col(db, "animals", "photo_filename TEXT")
    add_col(db, "medical_records", "vet_id INTEGER REFERENCES vets(id)")
    db.commit()
    db.execute("UPDATE users SET role='admin' WHERE is_admin=1 AND (role IS NULL OR role='adopter')")
    db.execute("UPDATE users SET role='adopter' WHERE is_admin=0 AND role NOT IN ('super_admin','admin','manager','veterinarian','staff','volunteer','adopter')")
    for (aid,) in db.execute("SELECT id FROM animals WHERE animal_code IS NULL OR animal_code=''").fetchall():
        db.execute("UPDATE animals SET animal_code=? WHERE id=?", (f"AS-2026-{aid:03d}", aid))
    demos = [
        ("Super Admin", "superadmin@shelter.local", "super123", "super_admin", 1),
        ("Admin", "admin@shelter.local", "admin123", "admin", 1),
        ("Shelter Manager", "manager@shelter.local", "manager123", "manager", 0),
        ("Dr. Sana Iqbal", "vet@shelter.local", "vet123", "veterinarian", 0),
        ("Daniyal Abbas", "staff@shelter.local", "staff123", "staff", 0),
        ("Nishwa Javed", "volunteer@shelter.local", "volunteer123", "volunteer", 0),
        ("Adopter Demo", "adopter@shelter.local", "adopter123", "adopter", 0),
    ]
    for name, email, pw, role, is_admin in demos:
        row = db.execute("SELECT id, role FROM users WHERE email=?", (email,)).fetchone()
        if row is None:
            db.execute("INSERT INTO users (name,email,password_hash,is_admin,role) VALUES (?,?,?,?,?)",
                       (name, email, generate_password_hash(pw), is_admin, role))
            print(f"  + demo user {email} ({role})")
        elif row["role"] != role:
            db.execute("UPDATE users SET role=?, is_admin=? WHERE email=?", (role, is_admin, email))
    for e in ("ayesha@student.uol.edu.pk", "bilal@student.uol.edu.pk", "hira@student.uol.edu.pk", "danish@student.uol.edu.pk"):
        db.execute("UPDATE users SET role='adopter' WHERE email=? AND is_admin=0", (e,))
    db.commit()
    def has(table):
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0
    aid = {r[1]: r[0] for r in db.execute("SELECT id, name FROM animals")}
    if not has("kennels"):
        for n, a, c in [("Kennel Block A", "Dogs — indoor runs", 12), ("Kennel Block B", "Dogs — outdoor runs", 10),
                        ("Cattery", "Cats", 15), ("Small Animals", "Rabbits & birds", 8)]:
            db.execute("INSERT INTO kennels (name,area,capacity) VALUES (?,?,?)", (n, a, c))
        db.execute("UPDATE animals SET kennel_id=1 WHERE species='dog'")
        db.execute("UPDATE animals SET kennel_id=3 WHERE species='cat'")
        db.execute("UPDATE animals SET kennel_id=4 WHERE species IN ('rabbit','parrot')")
    if not has("vets"):
        db.execute("INSERT INTO vets (name,specialization,phone,email,license_no) VALUES (?,?,?,?,?)",
                   ("Dr. Sana Iqbal", "Small-animal surgery", "0300-5551111", "sana.vet@shelter.local", "PVMC-1042"))
        db.execute("INSERT INTO vets (name,specialization,phone,email,license_no) VALUES (?,?,?,?,?)",
                   ("Dr. Ahmed Raza", "General veterinary medicine", "0301-5552222", "ahmed.vet@shelter.local", "PVMC-2087"))
    vid = {r[1]: r[0] for r in db.execute("SELECT id, name FROM vets")}
    if not has("vaccinations"):
        for name, vac, due, adm, st, v in [
            ("Luna", "DHPP booster", "2026-12-12", None, "scheduled", vid.get("Dr. Sana Iqbal")),
            ("Coco", "FVRCP second dose", "2026-12-07", None, "scheduled", vid.get("Dr. Sana Iqbal")),
            ("Sheru", "Rabies booster", "2026-11-20", None, "overdue", vid.get("Dr. Ahmed Raza")),
            ("Moti", "DHPP booster", "2027-10-13", None, "scheduled", vid.get("Dr. Ahmed Raza")),
            ("Tommy", "Rabies + DHPP", "2026-11-02", "2026-11-02", "administered", vid.get("Dr. Sana Iqbal")),
            ("Kalu", "FVRCP first dose", "2026-12-15", None, "scheduled", vid.get("Dr. Ahmed Raza"))]:
            if name in aid:
                db.execute("INSERT INTO vaccinations (animal_id,vaccine_name,due_date,administered_date,status,vet_id) VALUES (?,?,?,?,?,?)",
                           (aid[name], vac, due, adm, st, v))
    if not has("prescriptions"):
        for name, med, dose, freq, s, e, out, v in [
            ("Tommy", "Calcium + joint supplement", "1 tablet", "twice daily", "2026-11-18", "2026-12-18", "Improving — leg healing well", vid.get("Dr. Sana Iqbal")),
            ("Kalu", "Multivitamin syrup", "2 ml", "once daily", "2026-12-03", "2026-12-31", "Gaining weight steadily", vid.get("Dr. Ahmed Raza")),
            ("Bruno", "Medicated shampoo", "As directed", "weekly", "2026-09-20", "2027-03-20", "Allergy under control", vid.get("Dr. Ahmed Raza"))]:
            if name in aid:
                db.execute("INSERT INTO prescriptions (animal_id,vet_id,medicine,dosage,frequency,start_date,end_date,outcome) VALUES (?,?,?,?,?,?,?,?)",
                           (aid[name], v, med, dose, freq, s, e, out))
    if not has("appointments"):
        for name, d, t, reason, st, v in [
            ("Tommy", "2026-12-09", "10:00", "X-ray follow-up — leg fracture", "scheduled", vid.get("Dr. Sana Iqbal")),
            ("Kalu", "2026-12-10", "11:30", "Weight check + vaccination", "scheduled", vid.get("Dr. Ahmed Raza")),
            ("Luna", "2026-12-12", "09:00", "DHPP booster", "scheduled", vid.get("Dr. Sana Iqbal"))]:
            if name in aid:
                db.execute("INSERT INTO appointments (animal_id,vet_id,appt_date,appt_time,reason,status) VALUES (?,?,?,?,?,?)",
                           (aid[name], v, d, t, reason, st))
    if not has("foster_families"):
        db.execute("INSERT INTO foster_families (name,phone,email,address,capacity) VALUES (?,?,?,?,?)",
                   ("Khan Family", "0300-7771111", "khan.family@example.com", "House 8, Gulberg III, Lahore", 2))
        db.execute("INSERT INTO foster_families (name,phone,email,address,capacity) VALUES (?,?,?,?,?)",
                   ("Ayesha Bird Keeper", "0322-7772222", "birdkeeper@example.com", "Flat 3, Model Town, Lahore", 3))
        fam = {r[1]: r[0] for r in db.execute("SELECT id, name FROM foster_families")}
        if "Bruno" in aid:
            db.execute("INSERT INTO foster_placements (animal_id,family_id,start_date,status,notes) VALUES (?,?,?,?,?)",
                       (aid["Bruno"], fam["Khan Family"], "2026-10-01", "active", "Bruno naps most of the day; weekly check-in."))
        if "Mithu" in aid:
            db.execute("INSERT INTO foster_placements (animal_id,family_id,start_date,status,notes) VALUES (?,?,?,?,?)",
                       (aid["Mithu"], fam["Ayesha Bird Keeper"], "2026-11-01", "active", "Experienced bird keeper."))
    if not has("intakes"):
        for name, loc, resc, ph, cond, d, notes in [
            ("Sheru", "Liberty Market, Lahore", "Street volunteer", "0300-1110000", "Healthy, scared", "2026-10-05", "Found near Liberty Market gate."),
            ("Tommy", "Ferozepur Road, Lahore", "Traffic warden", "0321-2220000", "Leg fracture", "2026-11-02", "Hit by a car; rushed to the clinic."),
            ("Kalu", "Behind UOL hostel, Lahore", "Student", "0333-3330000", "Underweight, weak", "2026-11-28", "Tiny kitten, found hungry behind the hostel.")]:
            if name in aid:
                db.execute("INSERT INTO intakes (animal_id,found_location,rescuer_name,rescuer_phone,condition,intake_date,notes) VALUES (?,?,?,?,?,?,?)",
                           (aid[name], loc, resc, ph, cond, d, notes))
    if not has("feeding"):
        for name, food, amt, times, notes in [
            ("Sheru", "Dry dog food + rice", "400 g", "08:00, 18:00", "Add boiled chicken twice a week."),
            ("Moti", "Dry dog food", "350 g", "08:00, 18:00", ""),
            ("Billi", "Wet cat food", "200 g", "08:00, 13:00, 18:00", "Prefers fish flavour."),
            ("Kalu", "Kitten recovery food", "120 g", "08:00, 12:00, 16:00, 20:00", "Small frequent meals — recovery diet."),
            ("Chintu", "Hay + pellets + carrots", "Unlimited hay", "08:00, 18:00", "Fresh water daily."),
            ("Mithu", "Seed mix + fruit", "50 g", "08:00, 17:00", "Apple slices twice a week.")]:
            if name in aid:
                db.execute("INSERT INTO feeding (animal_id,food,amount,times,notes) VALUES (?,?,?,?,?)",
                           (aid[name], food, amt, times, notes))
    if not has("inventory"):
        for n, c, q, u, low, exp, p in [
            ("Rabies vaccine", "Medicine", 24, "doses", 10, "2027-06-30", 450.0),
            ("DHPP vaccine", "Medicine", 8, "doses", 10, "2027-03-31", 600.0),
            ("Deworming tablets", "Medicine", 40, "tablets", 15, "2027-12-31", 80.0),
            ("Dog food 15kg", "Food", 3, "bags", 5, "2027-02-28", 6500.0),
            ("Cat litter 10kg", "Supplies", 12, "bags", 5, "2028-01-31", 1200.0),
            ("Bandages & dressing kit", "Supplies", 6, "kits", 8, None, 950.0)]:
            db.execute("INSERT INTO inventory (name,category,quantity,unit,low_threshold,expiry_date,price) VALUES (?,?,?,?,?,?,?)",
                       (n, c, q, u, low, exp, p))
    if not has("donors"):
        db.execute("INSERT INTO donors (name,email,phone,address) VALUES (?,?,?,?)",
                   ("Ahmed Family", "ahmed.family@example.com", "0301-8881111", "DHA Phase 5, Lahore"))
        db.execute("INSERT INTO donors (name,email,phone,address) VALUES (?,?,?,?)",
                   ("Fatima Family", "fatima.family@example.com", "0333-8882222", "Model Town, Lahore"))
        db.execute("INSERT INTO donors (name,email,phone,address) VALUES (?,?,?,?)",
                   ("Anonymous Well-wisher", None, "0300-8883333", None))
        did = {r[1]: r[0] for r in db.execute("SELECT id, name FROM donors")}
        for dname, amt, date, method, notes in [
            ("Ahmed Family", 25000, "2026-11-10", "bank transfer", "Monthly supporter — food fund."),
            ("Fatima Family", 10000, "2026-11-22", "cash", "After adopting Rani."),
            ("Anonymous Well-wisher", 5000, "2026-12-01", "cash", "For Tommy's treatment."),
            ("Ahmed Family", 15000, "2026-12-05", "bank transfer", "Winter blankets fund.")]:
            db.execute("INSERT INTO donations (donor_id,amount,donation_date,method,notes) VALUES (?,?,?,?,?)",
                       (did[dname], amt, date, method, notes))
    if not has("finances"):
        for kind, cat, amt, d, desc in [
            ("income", "Donations", 55000, "2026-12-05", "Donations received (Nov–Dec)"),
            ("income", "Adoption fees", 6000, "2026-11-15", "Adoption fees — Simba & Rani"),
            ("expense", "Food", 18000, "2026-12-01", "Dog & cat food, monthly stock"),
            ("expense", "Veterinary care", 12000, "2026-11-20", "Tommy's X-ray and treatment"),
            ("expense", "Medicine", 7500, "2026-11-25", "Vaccines and deworming stock")]:
            db.execute("INSERT INTO finances (kind,category,amount,txn_date,description) VALUES (?,?,?,?,?)",
                       (kind, cat, amt, d, desc))
    if not has("lost_found"):
        for rt, sp, br, col, loc, rn, ph, d, st, desc in [
            ("lost", "dog", "Labrador", "Golden", "Gulberg III, Lahore", "Usman Ali", "0300-9991111", "2026-12-02", "open", "Golden Labrador, answers to 'Max', blue collar."),
            ("found", "cat", "Desi", "Black & white", "Model Town, Lahore", "Sara Khan", "0321-9992222", "2026-12-04", "open", "Friendly cat found near the park, no collar."),
            ("lost", "parrot", "Ring-necked", "Green", "DHA Phase 4, Lahore", "Bilal Ahmed", "0321-9993333", "2026-11-30", "matched", "Green parakeet, talks.")]:
            db.execute("INSERT INTO lost_found (report_type,species,breed,color,location,reporter_name,reporter_phone,report_date,status,description) VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (rt, sp, br, col, loc, rn, ph, d, st, desc))
    if not has("critical_cases"):
        for name, sev, desc, st, d, v in [
            ("Tommy", "critical", "Leg fracture — post-accident recovery, splint in place.", "in treatment", "2026-11-02", vid.get("Dr. Sana Iqbal")),
            ("Kalu", "serious", "Severely underweight on arrival; on recovery diet and monitoring.", "in treatment", "2026-11-28", vid.get("Dr. Ahmed Raza"))]:
            if name in aid:
                db.execute("INSERT INTO critical_cases (animal_id,severity,description,status,reported_date,assigned_vet_id) VALUES (?,?,?,?,?,?)",
                           (aid[name], sev, desc, st, d, v))
    if not has("settings"):
        for k, v in [("shelter_name", "Paws & Care Animal Shelter"), ("shelter_phone", "0300-1234567"),
                     ("shelter_email", "hello@pawsandcare.local"), ("shelter_address", "12 Rescue Road, Gulberg III, Lahore"),
                     ("adoption_fee", "3000"), ("currency", "PKR")]:
            db.execute("INSERT OR IGNORE INTO settings (key,value) VALUES (?,?)", (k, v))
    db.commit(); db.close()
    print("Migration complete.")

if __name__ == "__main__":
    migrate()
