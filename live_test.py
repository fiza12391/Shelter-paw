"""Live verification of the edit-path double-booking guard on 3.26.226.123:5003.
Creates two test appointments, tries the conflicting edit, then a free edit,
then deletes both test rows. Prints PASS/FAIL per step."""
import re, sys
import requests

BASE = "http://3.26.226.123:5003"
s = requests.Session()
fails = []

def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        fails.append(name)

def csrf(html):
    m = re.search(r'name="csrf_token" value="([^"]+)"', html)
    return m.group(1) if m else ""

def row_id(reason):
    r = s.get(f"{BASE}/module/appointments", params={"q": reason})
    ids = re.findall(r'/module/appointments/(\d+)/edit', r.text)
    return int(ids[0]) if ids else None

# login as vet
r = s.get(f"{BASE}/login")
tok = csrf(r.text)
r = s.post(f"{BASE}/login", data={"email": "vet@shelter.local", "password": "vet123", "csrf_token": tok}, allow_redirects=True)
check("live vet login", r.status_code == 200 and "My Dashboard" in r.text, r.url)

DATE = "2026-12-21"
def add(reason, t):
    r = s.get(f"{BASE}/module/appointments/add")
    return s.post(f"{BASE}/module/appointments/add", data={
        "csrf_token": csrf(r.text), "animal_id": "1", "vet_id": "1",
        "appt_date": DATE, "appt_time": t, "reason": reason, "status": "scheduled"}, allow_redirects=True)

r = add("QA live edit-guard A", "11:00")
check("live create A 11:00", "QA live edit-guard A" in r.text)
r = add("QA live edit-guard B", "12:00")
check("live create B 12:00", "QA live edit-guard B" in r.text)
aid, bid = row_id("QA live edit-guard A"), row_id("QA live edit-guard B")
check("live test rows found", aid and bid, f"aid={aid} bid={bid}")

def edit(rid, t, reason):
    r = s.get(f"{BASE}/module/appointments/{rid}/edit")
    return s.post(f"{BASE}/module/appointments/{rid}/edit", data={
        "csrf_token": csrf(r.text), "animal_id": "2", "vet_id": "1",
        "appt_date": DATE, "appt_time": t, "reason": reason, "status": "scheduled"}, allow_redirects=True)

r = edit(bid, "11:00", "QA live edit-guard B")
check("live edit B into occupied 11:00 rejected",
      "already has an appointment at that date and time" in r.text)
r = s.get(f"{BASE}/module/appointments", params={"q": "QA live edit-guard B"})
check("live B unchanged at 12:00 after rejected edit", "12:00" in r.text and "11:00" not in r.text.split("QA live edit-guard B")[0][-200:] if "QA live edit-guard B" in r.text else False)
r = edit(bid, "13:00", "QA live edit-guard B")
check("live edit B to free 13:00 succeeds", "Record updated" in r.text)
r = s.get(f"{BASE}/module/appointments", params={"q": "QA live edit-guard B"})
check("live B now at 13:00", "13:00" in r.text)

# cleanup: delete both test rows via the UI delete endpoint
for rid in (aid, bid):
    r = s.get(f"{BASE}/module/appointments")
    s.post(f"{BASE}/module/appointments/{rid}/delete", data={"csrf_token": csrf(r.text)}, allow_redirects=True)
r = s.get(f"{BASE}/module/appointments", params={"q": "QA live edit-guard"})
# note: the bare query string is echoed in the search box, so check for row text/links
check("live test rows deleted", not re.search(r"QA live edit-guard [AB]", r.text) and
      not re.findall(r"/module/appointments/\d+/edit", r.text))

print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
