"""QA: exercise every route/form/role via Flask test client. Prints PASS/FAIL lines."""
import re, sys
sys.path.insert(0, ".")
import app as appmod
appmod.app.config["TESTING"] = True
appmod.app.config["WTF_CSRF_ENABLED"] = False
client = appmod.app.test_client()

LOGINS = {
    "super_admin": ("superadmin@shelter.local", "super123"),
    "admin": ("admin@shelter.local", "admin123"),
    "manager": ("manager@shelter.local", "manager123"),
    "veterinarian": ("vet@shelter.local", "vet123"),
    "staff": ("staff@shelter.local", "staff123"),
    "volunteer": ("volunteer@shelter.local", "volunteer123"),
    "adopter": ("adopter@shelter.local", "adopter123"),
    "student": ("ayesha@student.uol.edu.pk", "student123"),
}
results = []
def check(name, cond, extra=""):
    results.append((name, bool(cond), extra))
    print(("PASS " if cond else "FAIL ") + name + (f" — {extra}" if extra and not cond else ""))

def login(email, pw):
    c = appmod.app.test_client()
    r = c.get("/login")
    m = re.search(r'name="csrf_token" value="([^"]+)"', r.get_data(as_text=True))
    tok = m.group(1) if m else ""
    r = c.post("/login", data={"email": email, "password": pw, "csrf_token": tok}, follow_redirects=True)
    return c, r.status_code

def csrf(c, url):
    r = c.get(url)
    m = re.search(r'name="csrf_token" value="([^"]+)"', r.get_data(as_text=True))
    return m.group(1) if m else ""

# --- public routes (no login)
for url in ["/", "/browse", "/browse?q=Moti", "/browse?species=dog&status=available", "/animal/1",
            "/animal/999", "/staff", "/login", "/register"]:
    r = client.get(url)
    check(f"GET {url}", r.status_code in (200, 404), str(r.status_code))
check("GET /animal/999 is 404", client.get("/animal/999").status_code == 404)
check("POST without CSRF is 403", client.post("/login", data={"email": "x", "password": "y"}).status_code == 403)

# --- logins for every role
sessions = {}
for role, (email, pw) in LOGINS.items():
    c, code = login(email, pw)
    sessions[role] = c
    check(f"login {role} ({email})", code == 200, str(code))

# --- role enforcement: direct URL access
# NOTE (2026-12-08 security fix): /activity is super_admin-only — it
# mirrors the audit log (including login events), so no other role may
# open it. The adopter check below asserts 403, and super_admin 200.
denied = {
    "adopter": ["/admin", "/users", "/audit-log", "/settings", "/module/vets", "/module/inventory",
                "/module/finances", "/module/donations", "/analytics", "/reports/adoptions.pdf", "/activity"],
    "volunteer": ["/admin", "/users", "/audit-log", "/settings", "/module/vets", "/module/finances", "/analytics", "/activity"],
    "veterinarian": ["/admin", "/users", "/audit-log", "/settings", "/module/finances", "/activity"],
    "staff": ["/users", "/audit-log", "/settings", "/module/finances", "/activity"],
    "manager": ["/users", "/audit-log", "/settings", "/activity"],
    "admin": ["/activity"],
    "student": ["/activity"],
}
for role, urls in denied.items():
    for u in urls:
        r = sessions[role].get(u)
        check(f"{role} denied {u}", r.status_code == 403, str(r.status_code))
for role in ["super_admin", "admin", "manager"]:
    r = sessions[role].get("/admin")
    check(f"{role} can open /admin", r.status_code == 200, str(r.status_code))
for role in ["super_admin", "admin"]:
    for u in ["/users", "/audit-log", "/settings"]:
        check(f"{role} can open {u}", sessions[role].get(u).status_code == 200)
for role in ["super_admin", "admin", "manager", "veterinarian", "staff"]:
    for slug in ["vets", "vaccinations", "prescriptions", "appointments", "foster-families",
                 "foster-placements", "intakes", "feeding", "inventory", "donors", "donations",
                 "kennels", "critical", "lost-found"]:
        r = sessions[role].get(f"/module/{slug}")
        check(f"{role} opens /module/{slug}", r.status_code == 200, str(r.status_code))
    check(f"{role} opens /analytics", sessions[role].get("/analytics").status_code == 200)
    check(f"{role} opens /dashboard", sessions[role].get("/dashboard").status_code == 200)
    check(f"{role} opens /capacity", sessions[role].get("/capacity").status_code == 200)
check("adopter opens /dashboard", sessions["adopter"].get("/dashboard").status_code == 200)
check("adopter opens /search", sessions["adopter"].get("/search?q=Sheru").status_code == 200)
check("adopter opens /notifications", sessions["adopter"].get("/notifications").status_code == 200)
check("adopter opens /profile", sessions["adopter"].get("/profile").status_code == 200)
check("adopter /activity is 403 (super_admin-only since 2026-12-08)", sessions["adopter"].get("/activity").status_code == 403)
check("super_admin opens /activity", sessions["super_admin"].get("/activity").status_code == 200)
check("adopter opens /contracts", sessions["adopter"].get("/contracts").status_code == 200)
check("adopter opens /my-applications", sessions["adopter"].get("/my-applications").status_code == 200)

# --- POST workflows as admin
admin = sessions["admin"]
tok = csrf(admin, "/admin/add-animal")
r = admin.post("/admin/add-animal", data={"csrf_token": tok, "name": "QA Pup", "species": "dog", "breed": "Desi",
    "age": "1", "gender": "male", "health_status": "Healthy", "vaccination_status": "vaccinated",
    "intake_date": "2026-12-07", "status": "available", "description": "QA test animal", "kennel_id": "1"}, follow_redirects=True)
check("admin adds animal", r.status_code == 200 and b"QA Pup" in r.data)
import sqlite3
db = sqlite3.connect("shelter.db"); db.row_factory = sqlite3.Row
qa = db.execute("SELECT id FROM animals WHERE name='QA Pup' ORDER BY id DESC").fetchone()
check("QA animal has code", qa is not None and db.execute("SELECT animal_code FROM animals WHERE id=?", (qa["id"],)).fetchone()["animal_code"].startswith("AS-"))
qa_id = qa["id"]

# apply as adopter for QA Pup
ad = sessions["adopter"]
tok = csrf(ad, f"/animal/{qa_id}/apply")
r = ad.post(f"/animal/{qa_id}/apply", data={"csrf_token": tok, "name": "Adopter Demo", "phone": "0300-0000000",
    "address": "Test address, Lahore", "reason": "QA adoption test"}, follow_redirects=True)
check("adopter applies", r.status_code == 200 and b"Application submitted" in r.data)
app_row = db.execute("SELECT id FROM applications WHERE animal_id=? ORDER BY id DESC LIMIT 1", (qa_id,)).fetchone()
app_id = app_row["id"]
# approve as admin
tok = csrf(admin, "/admin")
r = admin.post(f"/admin/application/{app_id}/approve", data={"csrf_token": tok}, follow_redirects=True)
check("admin approves application", r.status_code == 200 and b"approved" in r.data.lower())
check("animal now adopted", db.execute("SELECT status FROM animals WHERE id=?", (qa_id,)).fetchone()["status"] == "adopted")
# contract create
tok = csrf(admin, f"/contracts/create/{app_id}")
r = admin.post(f"/contracts/create/{app_id}", data={"csrf_token": tok, "terms": "QA contract terms.", "signed_date": "2026-12-07"}, follow_redirects=True)
check("contract created", r.status_code == 200 and b"Contract" in r.data)
cid = db.execute("SELECT id FROM contracts WHERE application_id=?", (app_id,)).fetchone()["id"]
r = admin.get(f"/contracts/{cid}.pdf")
check("contract PDF downloads", r.status_code == 200 and r.mimetype == "application/pdf" and len(r.data) > 500, f"{r.status_code} {len(r.data)}")
r = admin.get(f"/reports/medical/{qa_id}.pdf")
check("medical PDF downloads", r.status_code == 200 and r.mimetype == "application/pdf" and len(r.data) > 500, f"{r.status_code} {len(r.data)}")
r = admin.get("/reports/adoptions.pdf")
check("adoption report PDF", r.status_code == 200 and r.mimetype == "application/pdf", str(r.status_code))

# --- module CRUD as vet/staff
vet = sessions["veterinarian"]
tok = csrf(vet, "/module/vaccinations/add")
r = vet.post("/module/vaccinations/add", data={"csrf_token": tok, "animal_id": "1", "vaccine_name": "QA Vaccine",
    "due_date": "2026-12-20", "status": "scheduled", "vet_id": "1"}, follow_redirects=True)
check("vet adds vaccination", r.status_code == 200 and b"QA Vaccine" in r.data)
vid = db.execute("SELECT id FROM vaccinations WHERE vaccine_name='QA Vaccine'").fetchone()["id"]
tok = csrf(vet, "/module/vaccinations")
r = vet.post(f"/module/vaccinations/{vid}/mark-administered", data={"csrf_token": tok}, follow_redirects=True)
check("vaccination marked administered", db.execute("SELECT status FROM vaccinations WHERE id=?", (vid,)).fetchone()["status"] == "administered")
tok = csrf(vet, "/module/prescriptions/add")
r = vet.post("/module/prescriptions/add", data={"csrf_token": tok, "animal_id": "1", "vet_id": "1", "medicine": "QA Med",
    "dosage": "1 tablet", "frequency": "daily", "start_date": "2026-12-07", "end_date": "2026-12-14", "outcome": "QA"}, follow_redirects=True)
check("vet adds prescription", r.status_code == 200 and b"QA Med" in r.data)
tok = csrf(vet, "/module/appointments/add")
r = vet.post("/module/appointments/add", data={"csrf_token": tok, "animal_id": "1", "vet_id": "1", "appt_date": "2026-12-15",
    "appt_time": "10:00", "reason": "QA checkup", "status": "scheduled"}, follow_redirects=True)
check("vet adds appointment", r.status_code == 200 and b"QA checkup" in r.data)
# double-booking guard: same vet/date/time rejected, different vet/time accepted
tok = csrf(vet, "/module/appointments/add")
r = vet.post("/module/appointments/add", data={"csrf_token": tok, "animal_id": "1", "vet_id": "1", "appt_date": "2026-12-16",
    "appt_time": "11:00", "reason": "QA double-book", "status": "scheduled"}, follow_redirects=True)
check("vet adds appointment (guard test slot)", r.status_code == 200 and b"QA double-book" in r.data)
n_before = db.execute("SELECT COUNT(*) FROM appointments WHERE vet_id=1 AND appt_date='2026-12-16' AND appt_time='11:00' AND status='scheduled'").fetchone()[0]
tok = csrf(vet, "/module/appointments/add")
r = vet.post("/module/appointments/add", data={"csrf_token": tok, "animal_id": "2", "vet_id": "1", "appt_date": "2026-12-16",
    "appt_time": "11:00", "reason": "QA double-book clash", "status": "scheduled"}, follow_redirects=True)
n_after = db.execute("SELECT COUNT(*) FROM appointments WHERE vet_id=1 AND appt_date='2026-12-16' AND appt_time='11:00' AND status='scheduled'").fetchone()[0]
check("double-booking same vet/date/time rejected", b"already has an appointment at that date and time" in r.data and n_before == 1 and n_after == 1,
      f"rows before={n_before} after={n_after}")
tok = csrf(vet, "/module/appointments/add")
r = vet.post("/module/appointments/add", data={"csrf_token": tok, "animal_id": "2", "vet_id": "2", "appt_date": "2026-12-16",
    "appt_time": "11:00", "reason": "QA double-book other vet", "status": "scheduled"}, follow_redirects=True)
check("different vet same slot books fine", r.status_code == 200 and b"QA double-book other vet" in r.data)
tok = csrf(vet, "/module/appointments/add")
r = vet.post("/module/appointments/add", data={"csrf_token": tok, "animal_id": "2", "vet_id": "1", "appt_date": "2026-12-16",
    "appt_time": "12:00", "reason": "QA double-book other time", "status": "scheduled"}, follow_redirects=True)
check("same vet different time books fine", r.status_code == 200 and b"QA double-book other time" in r.data)
# double-booking guard on EDIT: moving B into A's slot rejected, free slot OK
a_row = db.execute("SELECT id FROM appointments WHERE reason='QA double-book'").fetchone()
b_row = db.execute("SELECT id FROM appointments WHERE reason='QA double-book other time'").fetchone()
check("guard edit-test appointments exist", a_row is not None and b_row is not None)
aid, bid = a_row["id"], b_row["id"]
tok = csrf(vet, f"/module/appointments/{bid}/edit")
r = vet.post(f"/module/appointments/{bid}/edit", data={"csrf_token": tok, "animal_id": "2", "vet_id": "1",
    "appt_date": "2026-12-16", "appt_time": "11:00", "reason": "QA double-book other time", "status": "scheduled"}, follow_redirects=True)
check("edit into occupied slot rejected", b"already has an appointment at that date and time" in r.data and
      db.execute("SELECT appt_time FROM appointments WHERE id=?", (bid,)).fetchone()["appt_time"] == "12:00")
# saving A unchanged (same slot) must still succeed — self is excluded from the clash query
tok = csrf(vet, f"/module/appointments/{aid}/edit")
r = vet.post(f"/module/appointments/{aid}/edit", data={"csrf_token": tok, "animal_id": "1", "vet_id": "1",
    "appt_date": "2026-12-16", "appt_time": "11:00", "reason": "QA double-book", "status": "scheduled"}, follow_redirects=True)
check("edit keeping same slot succeeds", r.status_code == 200 and b"Record updated" in r.data)
# edit B to a free slot succeeds and persists
tok = csrf(vet, f"/module/appointments/{bid}/edit")
r = vet.post(f"/module/appointments/{bid}/edit", data={"csrf_token": tok, "animal_id": "2", "vet_id": "1",
    "appt_date": "2026-12-16", "appt_time": "13:00", "reason": "QA double-book other time", "status": "scheduled"}, follow_redirects=True)
check("edit to free slot succeeds", r.status_code == 200 and b"Record updated" in r.data and
      db.execute("SELECT appt_time FROM appointments WHERE id=?", (bid,)).fetchone()["appt_time"] == "13:00")
tok = csrf(vet, "/module/critical/add")
r = vet.post("/module/critical/add", data={"csrf_token": tok, "animal_id": "1", "severity": "watch",
    "description": "QA critical case", "status": "open", "reported_date": "2026-12-07", "assigned_vet_id": "1"}, follow_redirects=True)
check("vet adds critical case", r.status_code == 200 and b"QA critical case" in r.data)
tok = csrf(vet, "/module/lost-found/add")
r = vet.post("/module/lost-found/add", data={"csrf_token": tok, "report_type": "lost", "species": "dog", "breed": "Labrador",
    "color": "Golden", "location": "Gulberg, Lahore", "reporter_name": "QA Reporter", "report_date": "2026-12-07", "status": "open",
    "description": "QA lost dog"}, follow_redirects=True)
check("staff adds lost-found report", r.status_code == 200 and b"QA Reporter" in r.data)
tok = csrf(vet, "/module/lost-found/add")
r = vet.post("/module/lost-found/add", data={"csrf_token": tok, "report_type": "found", "species": "dog", "breed": "Labrador",
    "color": "Golden", "location": "Gulberg III, Lahore", "reporter_name": "QA Finder", "report_date": "2026-12-07", "status": "open",
    "description": "Found golden labrador"}, follow_redirects=True)
r = vet.get("/module/lost-found")
check("lost-found matching hints render", b"Matching hints" in r.data)
# inventory low-stock + donation + finance
st = sessions["staff"]
tok = csrf(st, "/module/inventory/add")
r = st.post("/module/inventory/add", data={"csrf_token": tok, "name": "QA Bandages", "category": "Supplies", "quantity": "2",
    "unit": "kits", "low_threshold": "5", "price": "100"}, follow_redirects=True)
check("staff adds inventory (low stock)", r.status_code == 200 and b"QA Bandages" in r.data and b"LOW" in r.data)
tok = csrf(st, "/module/donations/add")
r = st.post("/module/donations/add", data={"csrf_token": tok, "donor_id": "1", "amount": "1234",
    "donation_date": "2026-12-07", "method": "cash", "notes": "QA donation"}, follow_redirects=True)
check("staff adds donation", r.status_code == 200 and b"QA donation" in r.data)
mgr = sessions["manager"]
tok = csrf(mgr, "/module/finances/add")
r = mgr.post("/module/finances/add", data={"csrf_token": tok, "kind": "expense", "category": "QA test", "amount": "500",
    "txn_date": "2026-12-07", "description": "QA expense"}, follow_redirects=True)
check("manager adds finance entry", r.status_code == 200 and b"QA test" in r.data)
# medical record + photo upload validation
tok = csrf(admin, f"/admin/animal/{qa_id}/medical")
r = admin.post(f"/admin/animal/{qa_id}/medical", data={"csrf_token": tok, "record_date": "2026-12-07",
    "treatment": "QA treatment", "vet": "Dr. Sana Iqbal", "vet_id": "1", "notes": "QA"}, follow_redirects=True)
check("admin adds medical record", r.status_code == 200 and b"QA treatment" in r.data)
# bad photo extension rejected
r = admin.post(f"/animal/{qa_id}/photo", data={"csrf_token": tok, "photo": (io.BytesIO(b"evil"), "x.exe")},
               content_type="multipart/form-data", follow_redirects=True) if False else None
import io
tok = csrf(admin, f"/animal/{qa_id}")
r = admin.post(f"/animal/{qa_id}/photo", data={"csrf_token": tok, "photo": (io.BytesIO(b"not an image"), "x.exe")},
               content_type="multipart/form-data", follow_redirects=True)
check("bad photo extension rejected", b"Only PNG" in r.data)
# good photo upload (tiny valid PNG)
png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
r = admin.post(f"/animal/{qa_id}/photo", data={"csrf_token": tok, "photo": (io.BytesIO(png), "qa.png")},
               content_type="multipart/form-data", follow_redirects=True)
check("valid photo uploads", b"Photo uploaded" in r.data)
# profile + settings + role change
tok = csrf(ad, "/profile")
r = ad.post("/profile", data={"csrf_token": tok, "name": "Adopter Demo", "phone": "0300-1112222"}, follow_redirects=True)
check("profile update", r.status_code == 200 and b"Profile updated" in r.data)
tok = csrf(admin, "/settings")
r = admin.post("/settings", data={"csrf_token": tok, "shelter_name": "Paws & Care Animal Shelter", "shelter_phone": "0300-1234567",
    "shelter_email": "hello@pawsandcare.local", "shelter_address": "12 Rescue Road", "adoption_fee": "3000", "currency": "PKR"}, follow_redirects=True)
check("settings save", r.status_code == 200 and b"Settings saved" in r.data)
# audit log has entries
check("audit log populated", db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] > 0,
      str(db.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]))
check("notifications created", db.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] > 0)
# pagination + sorting
r = admin.get("/module/vaccinations?page=1&sort=due_date&dir=asc")
check("pagination/sorting on vaccinations", r.status_code == 200)
r = admin.get("/browse?page=2")
check("browse pagination page 2", r.status_code == 200)
# 403 page renders, 404 page renders
r = sessions["adopter"].get("/admin")
check("403 page renders", r.status_code == 403 and b"Access denied" in r.data)
# cleanup QA rows (keep DB clean for deploy demo data)
db.execute("DELETE FROM contracts WHERE application_id=?", (app_id,))
db.execute("DELETE FROM applications WHERE id=?", (app_id,))
db.execute("DELETE FROM vaccinations WHERE vaccine_name='QA Vaccine'")
db.execute("DELETE FROM prescriptions WHERE medicine='QA Med'")
db.execute("DELETE FROM appointments WHERE reason='QA checkup'")
db.execute("DELETE FROM appointments WHERE reason LIKE 'QA double-book%'")
db.execute("DELETE FROM critical_cases WHERE description='QA critical case'")
db.execute("DELETE FROM lost_found WHERE reporter_name IN ('QA Reporter','QA Finder')")
db.execute("DELETE FROM inventory WHERE name='QA Bandages'")
db.execute("DELETE FROM donations WHERE notes='QA donation'")
db.execute("DELETE FROM finances WHERE category='QA test'")
db.execute("DELETE FROM medical_records WHERE treatment='QA treatment'")
db.execute("DELETE FROM animals WHERE id=?", (qa_id,))
db.commit()
db.execute("UPDATE users SET phone=NULL WHERE email='adopter@shelter.local'")
db.commit()
db.close()
fails = [n for n, ok, _ in results if not ok]
print(f"\n{len(results)-len(fails)}/{len(results)} checks passed")
if fails:
    print("FAILED:", fails)
    sys.exit(1)
