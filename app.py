"""
Animal Welfare, Veterinary & Shelter Management ERP.
Flask + SQLite + Jinja + plain CSS. Port 5003.
For: Fiza Naeem (SAP 70187394).
Roles: super_admin, admin, manager, veterinarian, staff, volunteer, adopter.
Run: python3 migrate.py && python3 app.py  (or gunicorn -b 0.0.0.0:5003 app:app)
SECRET_KEY: set SHELTER_SECRET_KEY env var; otherwise a random key is
generated once and persisted to .secret_key (never committed / never hardcoded).
"""
import io, os, re, secrets, sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template,
                   request, send_file, send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "shelter.db")
UPLOAD_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "animal-shelter-uploads"))
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EXTS = {"png", "jpg", "jpeg", "webp"}
MAX_UPLOAD = 2 * 1024 * 1024

app = Flask(__name__)

def _secret_key():
    env = os.environ.get("SHELTER_SECRET_KEY")
    if env:
        return env
    path = os.path.join(BASE_DIR, ".secret_key")
    if os.path.exists(path):
        with open(path) as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    with open(path, "w") as f:
        f.write(key)
    os.chmod(path, 0o600)
    return key

app.config["SECRET_KEY"] = _secret_key()
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = False  # plain HTTP on EC2; set True behind HTTPS
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD

SPECIES = ["dog", "cat", "rabbit", "parrot", "other"]
STATUSES = ["available", "adopted", "foster", "medical hold"]
VACCINATION = ["vaccinated", "partially vaccinated", "not vaccinated"]
ROLES = ["super_admin", "admin", "manager", "veterinarian", "staff", "volunteer", "adopter"]
ROLE_LABEL = {"super_admin": "Super Admin", "admin": "Admin", "manager": "Shelter Manager",
              "veterinarian": "Veterinarian", "staff": "Staff", "volunteer": "Volunteer", "adopter": "Adopter"}
ROLE_RANK = {"super_admin": 7, "admin": 6, "manager": 5, "veterinarian": 4, "staff": 3, "volunteer": 2, "adopter": 1}
# who may do staff-level work (animals, medical, vets, foster, intake, feeding, inventory, lost&found, critical)
STAFF_ROLES = ["super_admin", "admin", "manager", "veterinarian", "staff"]
MANAGE_ROLES = ["super_admin", "admin", "manager"]

# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    if not os.path.exists(DATABASE):
        db = sqlite3.connect(DATABASE)
        with open(os.path.join(BASE_DIR, "schema.sql")) as f:
            db.executescript(f.read())
        db.commit(); db.close()

def table_cols(table):
    return [r[1] for r in get_db().execute(f"PRAGMA table_info({table})")]

def has_col(table, col):
    return col in table_cols(table)

# ---------------------------------------------------------------- helpers
def clean(s, maxlen=500):
    if s is None:
        return ""
    return re.sub(r"\s+", " ", str(s)).strip()[:maxlen]

def valid_email(e):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", e or ""))

def today():
    return date.today().isoformat()

def current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    u = db.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    if u is None:
        return None
    return u

def role_of(user):
    if user is None:
        return None
    try:
        return user["role"] or ("admin" if user["is_admin"] else "adopter")
    except (KeyError, IndexError):
        return "admin" if user["is_admin"] else "adopter"

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def deco(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if user is None:
                flash("Please log in first.", "error")
                return redirect(url_for("login"))
            if role_of(user) not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return deco

def admin_required(view):
    return roles_required("super_admin", "admin")(view)

# CSRF: per-session token, validated on every POST
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]

@app.before_request
def check_csrf():
    if request.method == "POST":
        token = request.form.get("csrf_token", "")
        if not token or token != session.get("_csrf"):
            abort(403)

@app.context_processor
def inject_globals():
    user = current_user()
    unread = 0
    if user:
        try:
            unread = get_db().execute(
                "SELECT COUNT(*) FROM notifications WHERE (user_id IS NULL OR user_id=?) AND is_read=0",
                (user["id"],)).fetchone()[0]
        except Exception:
            unread = 0
    settings = {}
    try:
        for r in get_db().execute("SELECT key, value FROM settings"):
            settings[r["key"]] = r["value"]
    except Exception:
        pass
    return {"user": user, "csrf_token": csrf_token(), "unread_notif": unread,
            "role_label": ROLE_LABEL.get(role_of(user), "") if user else "",
            "user_role": role_of(user) if user else None,
            "shelter_name": settings.get("shelter_name", "Paws & Care Animal Shelter")}

def audit(action, entity=None, entity_id=None, details=""):
    user = current_user()
    db = get_db()
    try:
        db.execute("INSERT INTO audit_log (user_id, action, entity, entity_id, details) VALUES (?,?,?,?,?)",
                   (user["id"] if user else None, action, entity, entity_id, details))
        db.execute("INSERT INTO activity (user_id, action, details) VALUES (?,?,?)",
                   (user["id"] if user else None, action, details))
        db.commit()
    except Exception:
        db.rollback()

def notify(user_id, title, message, link=None):
    db = get_db()
    try:
        db.execute("INSERT INTO notifications (user_id, title, message, link) VALUES (?,?,?,?)",
                   (user_id, title, message, link))
        db.commit()
    except Exception:
        db.rollback()

def notify_all_staff(title, message, link=None):
    db = get_db()
    try:
        for r in db.execute("SELECT id FROM users WHERE role IN ('super_admin','admin','manager','staff')"):
            db.execute("INSERT INTO notifications (user_id, title, message, link) VALUES (?,?,?,?)",
                       (r["id"], title, message, link))
        db.commit()
    except Exception:
        db.rollback()

def status_counts(db):
    return db.execute(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN status='available' THEN 1 ELSE 0 END) AS available, "
        "SUM(CASE WHEN status='adopted' THEN 1 ELSE 0 END) AS adopted, "
        "SUM(CASE WHEN status='foster' THEN 1 ELSE 0 END) AS foster, "
        "SUM(CASE WHEN status='medical hold' THEN 1 ELSE 0 END) AS medical_hold, "
        "(SELECT COUNT(*) FROM applications WHERE status='pending') AS pending_apps "
        "FROM animals").fetchone()

def vacc_due(db):
    """(due soon within 14 days, overdue) vaccination rows with animal names."""
    due = db.execute(
        "SELECT vaccinations.*, animals.name AS animal_name FROM vaccinations "
        "JOIN animals ON animals.id=vaccinations.animal_id "
        "WHERE vaccinations.status='scheduled' AND vaccinations.due_date BETWEEN date('now') AND date('now','+14 days') "
        "ORDER BY vaccinations.due_date").fetchall()
    over = db.execute(
        "SELECT vaccinations.*, animals.name AS animal_name FROM vaccinations "
        "JOIN animals ON animals.id=vaccinations.animal_id "
        "WHERE (vaccinations.status='scheduled' AND vaccinations.due_date < date('now')) OR vaccinations.status='overdue' "
        "ORDER BY due_date").fetchall()
    return due, over

def capacity(db):
    rows = db.execute(
        "SELECT kennels.*, (SELECT COUNT(*) FROM animals WHERE kennel_id=kennels.id "
        "AND status != 'adopted') AS occupied FROM kennels ORDER BY name").fetchall()
    return rows

def paginate(query, params, page, per_page=10):
    db = get_db()
    total = db.execute(f"SELECT COUNT(*) FROM ({query})", params).fetchone()[0]
    pages = max(1, (total + per_page - 1) // per_page)
    page = max(1, min(page, pages))
    rows = db.execute(query + " LIMIT ? OFFSET ?", params + [per_page, (page - 1) * per_page]).fetchall()
    return rows, total, pages, page

def sort_param(default, allowed):
    s = request.args.get("sort", default)
    d = request.args.get("dir", "desc" if default in ("created_at", "id") else "asc")
    if s not in allowed:
        s = default
    if d not in ("asc", "desc"):
        d = "asc"
    return s, d

# ---- server-rendered SVG charts (live DB data, no CDN) ----
def svg_bar_chart(items, width=560, height=220):
    """items: list of (label, value). Returns inline SVG string."""
    if not items:
        return '<p class="hint">No data yet.</p>'
    mx = max(v for _, v in items) or 1
    bw = width / max(len(items), 1)
    bars = []
    for i, (label, v) in enumerate(items):
        h = max(4, (v / mx) * (height - 50))
        x = i * bw + 8
        y = height - 30 - h
        bars.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{bw-16:.0f}" height="{h:.0f}" rx="4" fill="#2d6a4f"/>'
                    f'<text x="{x + (bw-16)/2:.0f}" y="{height-12}" font-size="11" text-anchor="middle" fill="currentColor">{label}</text>'
                    f'<text x="{x + (bw-16)/2:.0f}" y="{y-6:.0f}" font-size="12" font-weight="700" text-anchor="middle" fill="currentColor">{v}</text>')
    return f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="Bar chart">{"".join(bars)}</svg>'

def svg_donut(items, size=220):
    """items: list of (label, value, colour). Returns inline SVG donut + legend."""
    total = sum(v for _, v, _ in items) or 1
    import math
    cx = cy = size // 2
    r = size // 2 - 18
    circ = 2 * math.pi * r
    offset = 0
    parts = []
    for label, v, colour in items:
        frac = v / total
        dash = frac * circ
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{colour}" stroke-width="26" '
                     f'stroke-dasharray="{dash:.1f} {circ-dash:.1f}" stroke-dashoffset="{-offset:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        offset += dash
    legend = "".join(f'<div class="legend-item"><span class="dot" style="background:{c}"></span>{l}: <strong>{v}</strong></div>'
                     for l, v, c in items)
    return (f'<div class="donut-wrap"><svg viewBox="0 0 {size} {size}" class="chart" width="{size}" height="{size}">'
            f'{"".join(parts)}<text x="{cx}" y="{cy-4}" text-anchor="middle" font-size="22" font-weight="800" fill="currentColor">{total}</text>'
            f'<text x="{cx}" y="{cy+16}" text-anchor="middle" font-size="11" fill="currentColor">animals</text></svg>'
            f'<div class="legend">{legend}</div></div>')

# ---- PDF reports (fpdf2, real data) ----
def _pdf_safe(s):
    return (str(s).replace("—", "-").replace("–", "-").replace("“", '"').replace("”", '"')
            .replace("‘", "'").replace("’", "'").replace("…", "...").encode("latin-1", "replace").decode("latin-1"))

def make_pdf(title, lines):
    from fpdf import FPDF
    title = _pdf_safe(title)
    lines = [_pdf_safe(l) for l in lines]
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(27, 67, 50)
    pdf.cell(0, 12, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 8, f"Paws & Care Animal Shelter  |  Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_draw_color(45, 106, 79)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(6)
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 11)
    for line in lines:
        if line.startswith("## "):
            pdf.set_font("Helvetica", "B", 13)
            pdf.set_text_color(27, 67, 50)
            pdf.cell(0, 9, line[3:], new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 11)
            pdf.set_text_color(30, 30, 30)
        elif line == "":
            pdf.ln(3)
        else:
            pdf.multi_cell(0, 6.5, line, new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())

@app.errorhandler(404)
def err404(e):
    return render_template("error.html", code=404, title="Page not found",
                           message="That page does not exist. Check the address or use the sidebar."), 404

@app.errorhandler(403)
def err403(e):
    return render_template("error.html", code=403, title="Access denied",
                           message="Your role does not allow this page. If you need access, ask a Super Admin."), 403

@app.errorhandler(500)
def err500(e):
    return render_template("error.html", code=500, title="Something went wrong",
                           message="An unexpected error occurred. Your data is safe — please try again."), 500

# ---------------------------------------------------------------- public pages
@app.route("/")
def index():
    db = get_db()
    counts = status_counts(db)
    available = db.execute("SELECT * FROM animals WHERE status='available' ORDER BY intake_date DESC LIMIT 6").fetchall()
    recent = db.execute("SELECT * FROM animals ORDER BY intake_date DESC LIMIT 4").fetchall()
    due, over = vacc_due(db)
    crit = db.execute("SELECT critical_cases.*, animals.name AS animal_name FROM critical_cases "
                      "JOIN animals ON animals.id=critical_cases.animal_id WHERE critical_cases.status IN ('open','in treatment') "
                      "ORDER BY reported_date DESC LIMIT 5").fetchall()
    return render_template("index.html", counts=counts, available=available, recent=recent,
                           vacc_due=due, vacc_overdue=over, critical=crit, kennels=capacity(db))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = clean(request.form.get("name"), 100)
        email = clean(request.form.get("email"), 120).lower()
        password = request.form.get("password", "")
        if not name or not valid_email(email) or len(password) < 6:
            flash("Please give your name, a valid email and a password of at least 6 characters.", "error")
        else:
            db = get_db()
            if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
                flash("That email is already registered. Try logging in.", "error")
            else:
                db.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?,?,?, 'adopter')",
                           (name, email, generate_password_hash(password)))
                db.commit()
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = clean(request.form.get("email"), 120).lower()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Wrong email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))

@app.route("/browse")
def browse():
    keyword = clean(request.args.get("q", ""), 100)
    species = request.args.get("species", "")
    status = request.args.get("status", "")
    sort, direction = sort_param("intake_date", ["name", "age_years", "intake_date", "species"])
    page = request.args.get("page", 1, type=int)
    query = "SELECT * FROM animals WHERE 1=1"
    params = []
    if keyword:
        query += " AND (name LIKE ? OR breed LIKE ? OR description LIKE ? OR species LIKE ?)"
        params += [f"%{keyword}%"] * 4
    if species in SPECIES:
        query += " AND species=?"; params.append(species)
    if status in STATUSES:
        query += " AND status=?"; params.append(status)
    query += f" ORDER BY {sort} {direction.upper()}"
    animals, total, pages, page = paginate(query, params, page, 9)
    return render_template("browse.html", animals=animals, species_list=SPECIES, statuses=STATUSES,
                           filters={"q": keyword, "species": species, "status": status},
                           total=total, pages=pages, page=page, sort=sort, direction=direction)

@app.route("/animal/<int:animal_id>")
def animal_detail(animal_id):
    db = get_db()
    animal = db.execute("SELECT animals.*, kennels.name AS kennel_name FROM animals "
                        "LEFT JOIN kennels ON kennels.id=animals.kennel_id WHERE animals.id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    records = db.execute("SELECT * FROM medical_records WHERE animal_id=? ORDER BY record_date DESC", (animal_id,)).fetchall()
    vacs = db.execute("SELECT vaccinations.*, vets.name AS vet_name FROM vaccinations LEFT JOIN vets ON vets.id=vaccinations.vet_id "
                      "WHERE animal_id=? ORDER BY due_date", (animal_id,)).fetchall()
    presc = db.execute("SELECT prescriptions.*, vets.name AS vet_name FROM prescriptions LEFT JOIN vets ON vets.id=prescriptions.vet_id "
                       "WHERE animal_id=? ORDER BY start_date DESC", (animal_id,)).fetchall()
    feed = db.execute("SELECT * FROM feeding WHERE animal_id=?", (animal_id,)).fetchall()
    intake = db.execute("SELECT * FROM intakes WHERE animal_id=? ORDER BY intake_date DESC LIMIT 1", (animal_id,)).fetchone()
    foster = db.execute("SELECT foster_placements.*, foster_families.name AS family_name FROM foster_placements "
                        "JOIN foster_families ON foster_families.id=foster_placements.family_id "
                        "WHERE animal_id=? AND foster_placements.status='active' LIMIT 1", (animal_id,)).fetchone()
    crit = db.execute("SELECT * FROM critical_cases WHERE animal_id=? AND status IN ('open','in treatment')", (animal_id,)).fetchall()
    my_application = None
    user = current_user()
    if user:
        my_application = db.execute("SELECT * FROM applications WHERE animal_id=? AND user_id=? ORDER BY created_at DESC LIMIT 1",
                                    (animal_id, user["id"])).fetchone()
    return render_template("animal.html", animal=animal, records=records, my_application=my_application, user=user,
                           vacs=vacs, presc=presc, feed=feed, intake=intake, foster=foster, crit=crit)

@app.route("/uploads/<filename>")
@login_required
def uploaded_file(filename):
    if ".." in filename or "/" in filename:
        abort(404)
    return send_from_directory(UPLOAD_DIR, filename)

@app.route("/animal/<int:animal_id>/photo", methods=["POST"])
@roles_required(*STAFF_ROLES)
def upload_photo(animal_id):
    db = get_db()
    animal = db.execute("SELECT * FROM animals WHERE id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    f = request.files.get("photo")
    if not f or not f.filename:
        flash("Choose a photo first.", "error")
        return redirect(url_for("animal_detail", animal_id=animal_id))
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED_EXTS:
        flash("Only PNG, JPG, JPEG or WebP photos are allowed.", "error")
        return redirect(url_for("animal_detail", animal_id=animal_id))
    fname = f"animal-{animal_id}-{secrets.token_hex(6)}.{ext}"
    f.save(os.path.join(UPLOAD_DIR, secure_filename(fname)))
    db.execute("UPDATE animals SET photo_filename=? WHERE id=?", (fname, animal_id))
    db.commit()
    audit("photo_upload", "animal", animal_id, f"Photo uploaded for {animal['name']}")
    flash("Photo uploaded.", "success")
    return redirect(url_for("animal_detail", animal_id=animal_id))

@app.route("/animal/<int:animal_id>/apply", methods=["GET", "POST"])
@login_required
def apply(animal_id):
    db = get_db()
    animal = db.execute("SELECT * FROM animals WHERE id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    if animal["status"] != "available":
        flash("This animal is not available for adoption right now.", "error")
        return redirect(url_for("animal_detail", animal_id=animal_id))
    if request.method == "POST":
        name = clean(request.form.get("name"), 100)
        phone = clean(request.form.get("phone"), 30)
        address = clean(request.form.get("address"), 300)
        reason = clean(request.form.get("reason"), 1000)
        if not name or not phone or not address or not reason:
            flash("Please fill in every field.", "error")
            return render_template("apply.html", animal=animal)
        db.execute("INSERT INTO applications (user_id, animal_id, applicant_name, phone, address, reason) VALUES (?,?,?,?,?,?)",
                   (session["user_id"], animal_id, name, phone, address, reason))
        db.commit()
        audit("application_submit", "animal", animal_id, f"Adoption application for {animal['name']}")
        notify_all_staff("New adoption application", f"{name} applied to adopt {animal['name']}.", url_for("admin"))
        flash(f"Application submitted for {animal['name']}. The shelter will contact you.", "success")
        return redirect(url_for("my_applications"))
    return render_template("apply.html", animal=animal)

@app.route("/my-applications")
@login_required
def my_applications():
    db = get_db()
    mine = db.execute(
        "SELECT applications.*, animals.name AS animal_name, animals.species, animals.breed FROM applications "
        "JOIN animals ON animals.id=applications.animal_id WHERE applications.user_id=? ORDER BY applications.created_at DESC",
        (session["user_id"],)).fetchall()
    contracts = db.execute(
        "SELECT contracts.*, animals.name AS animal_name FROM contracts JOIN animals ON animals.id=contracts.animal_id "
        "WHERE contracts.adopter_id=? ORDER BY contracts.id DESC", (session["user_id"],)).fetchall()
    return render_template("my_applications.html", applications=mine, contracts=contracts)

@app.route("/staff")
def staff_list():
    db = get_db()
    page = request.args.get("page", 1, type=int)
    q = clean(request.args.get("q", ""), 100)
    query = "SELECT * FROM staff WHERE 1=1"
    params = []
    if q:
        query += " AND (name LIKE ? OR role LIKE ?)"; params += [f"%{q}%", f"%{q}%"]
    query += " ORDER BY is_volunteer, name"
    staff, total, pages, page = paginate(query, params, page, 10)
    return render_template("staff.html", staff=staff, total=total, pages=pages, page=page, q=q)

@app.route("/search")
@login_required
def global_search():
    q = clean(request.args.get("q", ""), 100)
    db = get_db()
    animals = users = donations = []
    if q:
        like = f"%{q}%"
        animals = db.execute("SELECT * FROM animals WHERE name LIKE ? OR breed LIKE ? OR animal_code LIKE ? LIMIT 10", (like, like, like)).fetchall()
        users = db.execute("SELECT id, name, email, role FROM users WHERE name LIKE ? OR email LIKE ? LIMIT 10", (like, like)).fetchall()
        donations = db.execute("SELECT donations.*, donors.name AS donor_name FROM donations JOIN donors ON donors.id=donations.donor_id "
                               "WHERE donors.name LIKE ? OR donations.notes LIKE ? LIMIT 10", (like, like)).fetchall()
    return render_template("search.html", q=q, animals=animals, users=users, donations=donations)

# ---------------------------------------------------------------- dashboards
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user = current_user()
    role = role_of(user)
    counts = status_counts(db)
    due, over = vacc_due(db)
    crit = db.execute("SELECT critical_cases.*, animals.name AS animal_name FROM critical_cases "
                      "JOIN animals ON animals.id=critical_cases.animal_id WHERE critical_cases.status IN ('open','in treatment') ORDER BY reported_date DESC").fetchall()
    low = db.execute("SELECT * FROM inventory WHERE quantity <= low_threshold ORDER BY quantity").fetchall()
    appts = db.execute("SELECT appointments.*, animals.name AS animal_name, vets.name AS vet_name FROM appointments "
                       "LEFT JOIN animals ON animals.id=appointments.animal_id LEFT JOIN vets ON vets.id=appointments.vet_id "
                       "WHERE appt_date >= date('now') AND appointments.status='scheduled' ORDER BY appt_date, appt_time LIMIT 8").fetchall()
    feed = db.execute("SELECT activity.*, users.name AS user_name FROM activity LEFT JOIN users ON users.id=activity.user_id ORDER BY activity.created_at DESC LIMIT 10").fetchall()
    totals = db.execute("SELECT (SELECT COALESCE(SUM(amount),0) FROM donations) AS donations, "
                        "(SELECT COALESCE(SUM(amount),0) FROM finances WHERE kind='income') AS income, "
                        "(SELECT COALESCE(SUM(amount),0) FROM finances WHERE kind='expense') AS expense").fetchone()
    health = db.execute("SELECT health_status, COUNT(*) AS c FROM animals GROUP BY health_status ORDER BY c DESC").fetchall()
    by_status = [(s, db.execute("SELECT COUNT(*) FROM animals WHERE status=?", (s,)).fetchone()[0]) for s in STATUSES]
    monthly = db.execute("SELECT strftime('%Y-%m', record_date) AS m, COUNT(*) AS c FROM medical_records GROUP BY m ORDER BY m DESC LIMIT 6").fetchall()
    my_apps = []
    if role == "adopter":
        my_apps = db.execute("SELECT applications.*, animals.name AS animal_name FROM applications JOIN animals ON animals.id=applications.animal_id "
                             "WHERE applications.user_id=? ORDER BY applications.created_at DESC LIMIT 5", (user["id"],)).fetchall()
    return render_template("dashboard.html", counts=counts, vacc_due=due, vacc_overdue=over, critical=crit,
                           low_stock=low, appts=appts, feed=feed, totals=totals, health=health,
                           by_status=by_status, monthly=list(reversed(monthly)), kennels=capacity(db),
                           my_apps=my_apps, role=role,
                           bar_svg=svg_bar_chart([(m["m"], m["c"]) for m in monthly] or [("—", 0)]),
                           donut_svg=svg_donut([(s, c, col) for (s, c), col in zip(by_status, ["#2d6a4f", "#40916c", "#b7e4c7", "#d00000"])]))

@app.route("/notifications")
@login_required
def notifications():
    db = get_db()
    user = current_user()
    rows = db.execute("SELECT * FROM notifications WHERE user_id IS NULL OR user_id=? ORDER BY created_at DESC LIMIT 50",
                      (user["id"],)).fetchall()
    return render_template("notifications.html", rows=rows)

@app.route("/notifications/read/<int:nid>", methods=["POST"])
@login_required
def notif_read(nid):
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE id=?", (nid,))
    db.commit()
    return redirect(url_for("notifications"))

@app.route("/notifications/read-all", methods=["POST"])
@login_required
def notif_read_all():
    db = get_db()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id IS NULL OR user_id=?", (current_user()["id"],))
    db.commit()
    return redirect(url_for("notifications"))

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    db = get_db()
    user = current_user()
    if request.method == "POST":
        name = clean(request.form.get("name"), 100)
        phone = clean(request.form.get("phone"), 30)
        newpw = request.form.get("new_password", "")
        if not name:
            flash("Name is required.", "error")
        elif newpw and len(newpw) < 6:
            flash("New password must be at least 6 characters.", "error")
        else:
            if newpw:
                db.execute("UPDATE users SET name=?, phone=?, password_hash=? WHERE id=?",
                           (name, phone, generate_password_hash(newpw), user["id"]))
            else:
                db.execute("UPDATE users SET name=?, phone=? WHERE id=?", (name, phone, user["id"]))
            db.commit()
            audit("profile_update", "user", user["id"], "Profile updated")
            flash("Profile updated.", "success")
            return redirect(url_for("profile"))
    return render_template("profile.html", user=user)

@app.route("/activity")
@roles_required("super_admin")
def activity_feed():
    db = get_db()
    page = request.args.get("page", 1, type=int)
    rows, total, pages, page = paginate(
        "SELECT activity.*, users.name AS user_name FROM activity LEFT JOIN users ON users.id=activity.user_id ORDER BY activity.created_at DESC",
        [], page, 15)
    return render_template("activity.html", rows=rows, total=total, pages=pages, page=page)

# ---------------------------------------------------------------- admin (original routes, role-enforced + audited)
@app.route("/admin")
@roles_required(*MANAGE_ROLES)
def admin():
    db = get_db()
    counts = status_counts(db)
    animals = db.execute("SELECT animals.*, kennels.name AS kennel_name FROM animals LEFT JOIN kennels ON kennels.id=animals.kennel_id ORDER BY intake_date DESC").fetchall()
    applications = db.execute(
        "SELECT applications.*, animals.name AS animal_name, animals.species, users.name AS user_name FROM applications "
        "JOIN animals ON animals.id=applications.animal_id JOIN users ON users.id=applications.user_id "
        "ORDER BY applications.created_at DESC").fetchall()
    staff = db.execute("SELECT * FROM staff ORDER BY is_volunteer, name").fetchall()
    return render_template("admin.html", counts=counts, animals=animals, applications=applications, staff=staff)

def _animal_form_data():
    return {"species_list": SPECIES, "statuses": STATUSES, "vaccination": VACCINATION,
            "kennels": get_db().execute("SELECT * FROM kennels ORDER BY name").fetchall()}

def _validate_animal(form):
    name = clean(form.get("name"), 100); species = form.get("species", "")
    breed = clean(form.get("breed"), 100); gender = form.get("gender", "")
    health = clean(form.get("health_status"), 200); vaccination = form.get("vaccination_status", "")
    intake = form.get("intake_date", ""); status = form.get("status", "")
    description = clean(form.get("description"), 2000)
    try:
        age_val = float(form.get("age", ""))
    except ValueError:
        age_val = None
    kennel = form.get("kennel_id") or None
    if kennel:
        try: kennel = int(kennel)
        except ValueError: kennel = None
    ok = (name and species in SPECIES and breed and age_val is not None and age_val >= 0 and age_val < 40
          and gender in ("male", "female") and health and vaccination in VACCINATION and intake and status in STATUSES and description)
    return ok, (name, species, breed, age_val, gender, health, vaccination, intake, status, description, kennel)

@app.route("/admin/add-animal", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def admin_add_animal():
    if request.method == "POST":
        ok, vals = _validate_animal(request.form)
        if not ok:
            flash("Please fill in every field correctly.", "error")
            return render_template("add_animal.html", **_animal_form_data())
        db = get_db()
        cur = db.execute("INSERT INTO animals (name, species, breed, age_years, gender, health_status, vaccination_status, intake_date, status, description, added_by, kennel_id) "
                         "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (*vals, session["user_id"]))
        aid = cur.lastrowid
        db.execute("UPDATE animals SET animal_code=? WHERE id=?", (f"AS-2026-{aid:03d}", aid))
        db.commit()
        audit("animal_add", "animal", aid, f"Added {vals[0]}")
        flash(f"{vals[0]} has been added to the shelter.", "success")
        return redirect(url_for("admin"))
    return render_template("add_animal.html", **_animal_form_data())

@app.route("/admin/animal/<int:animal_id>/status", methods=["POST"])
@roles_required(*STAFF_ROLES)
def admin_set_status(animal_id):
    status = request.form.get("status", "")
    if status not in STATUSES:
        abort(400)
    db = get_db()
    db.execute("UPDATE animals SET status=? WHERE id=?", (status, animal_id))
    db.commit()
    audit("animal_status", "animal", animal_id, f"Status -> {status}")
    flash("Animal status updated.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/application/<int:app_id>/approve", methods=["POST"])
@roles_required(*MANAGE_ROLES)
def admin_approve_application(app_id):
    db = get_db()
    app_row = db.execute("SELECT * FROM applications WHERE id=?", (app_id,)).fetchone()
    if app_row is None:
        abort(404)
    db.execute("UPDATE applications SET status='approved', decided_at=datetime('now') WHERE id=?", (app_id,))
    db.execute("UPDATE animals SET status='adopted' WHERE id=?", (app_row["animal_id"],))
    db.commit()
    audit("application_approve", "application", app_id, f"Approved application {app_id}")
    notify(app_row["user_id"], "Adoption approved!", f"Your application was approved. Please sign the adoption contract.", url_for("my_applications"))
    flash("Application approved — the animal is now marked adopted.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/application/<int:app_id>/reject", methods=["POST"])
@roles_required(*MANAGE_ROLES)
def admin_reject_application(app_id):
    db = get_db()
    row = db.execute("SELECT * FROM applications WHERE id=?", (app_id,)).fetchone()
    if row is None:
        abort(404)
    db.execute("UPDATE applications SET status='rejected', decided_at=datetime('now') WHERE id=?", (app_id,))
    db.commit()
    audit("application_reject", "application", app_id, "Application rejected")
    notify(row["user_id"], "Adoption application update", "Your application was not approved this time.", url_for("my_applications"))
    flash("Application rejected.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/animal/<int:animal_id>/medical", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def admin_add_medical(animal_id):
    db = get_db()
    animal = db.execute("SELECT * FROM animals WHERE id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    if request.method == "POST":
        date_ = request.form.get("record_date", ""); treatment = clean(request.form.get("treatment"), 300)
        vet = clean(request.form.get("vet"), 100); notes = clean(request.form.get("notes"), 1000)
        vet_id = request.form.get("vet_id") or None
        if not date_ or not treatment or not vet:
            flash("Date, treatment and vet are required.", "error")
            return render_template("add_medical.html", animal=animal, vets=db.execute("SELECT * FROM vets WHERE active=1").fetchall())
        db.execute("INSERT INTO medical_records (animal_id, record_date, treatment, vet, vet_id, notes) VALUES (?,?,?,?,?,?)",
                   (animal_id, date_, treatment, vet, vet_id, notes))
        db.commit()
        audit("medical_add", "animal", animal_id, f"Medical record: {treatment}")
        flash(f"Medical record added for {animal['name']}.", "success")
        return redirect(url_for("animal_detail", animal_id=animal_id))
    return render_template("add_medical.html", animal=animal, vets=db.execute("SELECT * FROM vets WHERE active=1").fetchall())

@app.route("/admin/staff/add", methods=["GET", "POST"])
@roles_required(*MANAGE_ROLES)
def admin_add_staff():
    if request.method == "POST":
        name = clean(request.form.get("name"), 100); role = clean(request.form.get("role"), 100)
        phone = clean(request.form.get("phone"), 30); email = clean(request.form.get("email"), 120)
        shift = request.form.get("shift", ""); status = request.form.get("status", "active")
        is_volunteer = 1 if request.form.get("is_volunteer") else 0
        if not name or not role or not phone or shift not in ("Morning", "Evening", "Night") or status not in ("active", "on leave", "inactive"):
            flash("Name, role, phone, a valid shift and status are required.", "error")
            return render_template("add_staff.html")
        db = get_db()
        db.execute("INSERT INTO staff (name, role, phone, email, shift, is_volunteer, status) VALUES (?,?,?,?,?,?,?)",
                   (name, role, phone, email or None, shift, is_volunteer, status))
        db.commit()
        audit("staff_add", "staff", None, f"Added {name} ({role})")
        flash(f"{name} added to the team.", "success")
        return redirect(url_for("admin"))
    return render_template("add_staff.html")

@app.route("/admin/staff/<int:staff_id>/delete", methods=["POST"])
@roles_required(*MANAGE_ROLES)
def admin_delete_staff(staff_id):
    db = get_db()
    db.execute("DELETE FROM staff WHERE id=?", (staff_id,))
    db.commit()
    audit("staff_delete", "staff", staff_id, "Team member removed")
    flash("Team member removed.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/animal/<int:animal_id>/edit", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def admin_edit_animal(animal_id):
    db = get_db()
    animal = db.execute("SELECT * FROM animals WHERE id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    if request.method == "POST":
        ok, vals = _validate_animal(request.form)
        if not ok:
            flash("Please fill in every field correctly.", "error")
            return render_template("edit_animal.html", animal=animal, **_animal_form_data())
        db.execute("UPDATE animals SET name=?, species=?, breed=?, age_years=?, gender=?, health_status=?, vaccination_status=?, intake_date=?, status=?, description=?, kennel_id=? WHERE id=?",
                   (*vals, animal_id))
        db.commit()
        audit("animal_edit", "animal", animal_id, f"Edited {vals[0]}")
        flash(f"{vals[0]}'s details updated.", "success")
        return redirect(url_for("animal_detail", animal_id=animal_id))
    return render_template("edit_animal.html", animal=animal, **_animal_form_data())

@app.route("/admin/animal/<int:animal_id>/delete", methods=["POST"])
@roles_required(*MANAGE_ROLES)
def admin_delete_animal(animal_id):
    db = get_db()
    animal = db.execute("SELECT * FROM animals WHERE id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    db.execute("DELETE FROM animals WHERE id=?", (animal_id,))  # FK cascades clear children
    db.commit()
    audit("animal_delete", "animal", animal_id, f"Deleted {animal['name']}")
    flash(f"{animal['name']} removed from the shelter records.", "success")
    return redirect(url_for("admin"))

@app.route("/application/<int:app_id>/edit", methods=["GET", "POST"])
@login_required
def edit_application(app_id):
    db = get_db()
    app_row = db.execute("SELECT applications.*, animals.name AS animal_name FROM applications "
                         "JOIN animals ON animals.id=applications.animal_id WHERE applications.id=?", (app_id,)).fetchone()
    if app_row is None:
        abort(404)
    if app_row["user_id"] != session["user_id"] or app_row["status"] != "pending":
        flash("Only your own pending applications can be edited.", "error")
        return redirect(url_for("my_applications"))
    if request.method == "POST":
        name = clean(request.form.get("name"), 100); phone = clean(request.form.get("phone"), 30)
        address = clean(request.form.get("address"), 300); reason = clean(request.form.get("reason"), 1000)
        if not name or not phone or not address or not reason:
            flash("Please fill in every field.", "error")
            return render_template("edit_application.html", app_row=app_row)
        db.execute("UPDATE applications SET applicant_name=?, phone=?, address=?, reason=? WHERE id=?",
                   (name, phone, address, reason, app_id))
        db.commit()
        flash("Application updated.", "success")
        return redirect(url_for("my_applications"))
    return render_template("edit_application.html", app_row=app_row)

@app.route("/application/<int:app_id>/cancel", methods=["POST"])
@login_required
def cancel_application(app_id):
    db = get_db()
    app_row = db.execute("SELECT * FROM applications WHERE id=?", (app_id,)).fetchone()
    if app_row is None:
        abort(404)
    if app_row["user_id"] != session["user_id"] or app_row["status"] != "pending":
        flash("Only your own pending applications can be withdrawn.", "error")
        return redirect(url_for("my_applications"))
    db.execute("DELETE FROM applications WHERE id=?", (app_id,))
    db.commit()
    flash("Application withdrawn.", "success")
    return redirect(url_for("my_applications"))

@app.route("/admin/application/<int:app_id>/delete", methods=["POST"])
@roles_required(*MANAGE_ROLES)
def admin_delete_application(app_id):
    db = get_db()
    db.execute("DELETE FROM applications WHERE id=?", (app_id,))
    db.commit()
    audit("application_delete", "application", app_id, "Application deleted")
    flash("Application deleted.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/medical/<int:record_id>/edit", methods=["GET", "POST"])
@roles_required(*STAFF_ROLES)
def admin_edit_medical(record_id):
    db = get_db()
    record = db.execute("SELECT medical_records.*, animals.name AS animal_name FROM medical_records "
                        "JOIN animals ON animals.id=medical_records.animal_id WHERE medical_records.id=?", (record_id,)).fetchone()
    if record is None:
        abort(404)
    if request.method == "POST":
        date_ = request.form.get("record_date", ""); treatment = clean(request.form.get("treatment"), 300)
        vet = clean(request.form.get("vet"), 100); notes = clean(request.form.get("notes"), 1000)
        if not date_ or not treatment or not vet:
            flash("Date, treatment and vet are required.", "error")
            return render_template("edit_medical.html", record=record)
        db.execute("UPDATE medical_records SET record_date=?, treatment=?, vet=?, notes=? WHERE id=?",
                   (date_, treatment, vet, notes, record_id))
        db.commit()
        flash("Medical record updated.", "success")
        return redirect(url_for("animal_detail", animal_id=record["animal_id"]))
    return render_template("edit_medical.html", record=record)

@app.route("/admin/medical/<int:record_id>/delete", methods=["POST"])
@roles_required(*STAFF_ROLES)
def admin_delete_medical(record_id):
    db = get_db()
    record = db.execute("SELECT * FROM medical_records WHERE id=?", (record_id,)).fetchone()
    if record is None:
        abort(404)
    animal_id = record["animal_id"]
    db.execute("DELETE FROM medical_records WHERE id=?", (record_id,))
    db.commit()
    flash("Medical record deleted.", "success")
    return redirect(url_for("animal_detail", animal_id=animal_id))

@app.route("/admin/staff/<int:staff_id>/edit", methods=["GET", "POST"])
@roles_required(*MANAGE_ROLES)
def admin_edit_staff(staff_id):
    db = get_db()
    member = db.execute("SELECT * FROM staff WHERE id=?", (staff_id,)).fetchone()
    if member is None:
        abort(404)
    if request.method == "POST":
        name = clean(request.form.get("name"), 100); role = clean(request.form.get("role"), 100)
        phone = clean(request.form.get("phone"), 30); email = clean(request.form.get("email"), 120)
        shift = request.form.get("shift", ""); status = request.form.get("status", "active")
        is_volunteer = 1 if request.form.get("is_volunteer") else 0
        if not name or not role or not phone or shift not in ("Morning", "Evening", "Night") or status not in ("active", "on leave", "inactive"):
            flash("Name, role, phone, a valid shift and status are required.", "error")
            return render_template("edit_staff.html", member=member)
        db.execute("UPDATE staff SET name=?, role=?, phone=?, email=?, shift=?, is_volunteer=?, status=? WHERE id=?",
                   (name, role, phone, email or None, shift, is_volunteer, status, staff_id))
        db.commit()
        flash(f"{name}'s details updated.", "success")
        return redirect(url_for("admin"))
    return render_template("edit_staff.html", member=member)

# ---------------------------------------------------------------- generic CRUD modules
# field spec: (name, label, type, required, options-or-source)
# types: text, number, date, time, textarea, select, animal, vet, donor, family
MODULES = {
 "vets": {"title": "Veterinarians", "table": "vets", "roles": STAFF_ROLES,
          "list": ["name", "specialization", "phone", "email", "license_no", "active"],
          "search": ["name", "specialization", "email"],
          "fields": [("name", "Full name", "text", 1, None), ("specialization", "Specialization", "text", 0, None),
                     ("phone", "Phone", "text", 0, None), ("email", "Email", "text", 0, None),
                     ("license_no", "Licence no.", "text", 0, None), ("active", "Active?", "select", 1, [("1", "Yes"), ("0", "No")])]},
 "vaccinations": {"title": "Vaccination Schedules", "table": "vaccinations", "roles": STAFF_ROLES,
          "list": ["animal_name", "vaccine_name", "due_date", "administered_date", "status", "vet_name"],
          "search": ["vaccine_name"],
          "fields": [("animal_id", "Animal", "animal", 1, None), ("vaccine_name", "Vaccine", "text", 1, None),
                     ("due_date", "Due date", "date", 1, None), ("administered_date", "Administered date", "date", 0, None),
                     ("status", "Status", "select", 1, [("scheduled", "Scheduled"), ("administered", "Administered"), ("overdue", "Overdue"), ("cancelled", "Cancelled")]),
                     ("vet_id", "Vet", "vet", 0, None), ("notes", "Notes", "textarea", 0, None)]},
 "prescriptions": {"title": "Prescriptions & Treatments", "table": "prescriptions", "roles": STAFF_ROLES,
          "list": ["animal_name", "medicine", "dosage", "frequency", "start_date", "end_date", "outcome", "vet_name"],
          "search": ["medicine", "dosage"],
          "fields": [("animal_id", "Animal", "animal", 1, None), ("vet_id", "Vet", "vet", 0, None),
                     ("medicine", "Medicine", "text", 1, None), ("dosage", "Dosage", "text", 1, None),
                     ("frequency", "Frequency", "text", 0, None), ("start_date", "Start date", "date", 0, None),
                     ("end_date", "End date", "date", 0, None), ("outcome", "Outcome", "text", 0, None), ("notes", "Notes", "textarea", 0, None)]},
 "appointments": {"title": "Vet Appointments", "table": "appointments", "roles": STAFF_ROLES,
          "list": ["animal_name", "vet_name", "appt_date", "appt_time", "reason", "status"],
          "search": ["reason"],
          "fields": [("animal_id", "Animal", "animal", 1, None), ("vet_id", "Vet", "vet", 1, None),
                     ("appt_date", "Date", "date", 1, None), ("appt_time", "Time", "time", 1, None),
                     ("reason", "Reason", "text", 1, None),
                     ("status", "Status", "select", 1, [("scheduled", "Scheduled"), ("completed", "Completed"), ("cancelled", "Cancelled"), ("no-show", "No-show")])]},
 "foster-families": {"title": "Foster Families", "table": "foster_families", "roles": STAFF_ROLES,
          "list": ["name", "phone", "email", "address", "capacity", "active"],
          "search": ["name", "email"],
          "fields": [("name", "Family / contact name", "text", 1, None), ("phone", "Phone", "text", 1, None),
                     ("email", "Email", "text", 0, None), ("address", "Address", "text", 0, None),
                     ("capacity", "Capacity (animals)", "number", 1, None), ("active", "Active?", "select", 1, [("1", "Yes"), ("0", "No")])]},
 "foster-placements": {"title": "Foster Placements", "table": "foster_placements", "roles": STAFF_ROLES,
          "list": ["animal_name", "family_name", "start_date", "end_date", "status"],
          "search": [],
          "fields": [("animal_id", "Animal", "animal", 1, None), ("family_id", "Foster family", "family", 1, None),
                     ("start_date", "Start date", "date", 1, None), ("end_date", "End date", "date", 0, None),
                     ("status", "Status", "select", 1, [("active", "Active"), ("completed", "Completed"), ("ended", "Ended")]),
                     ("notes", "Notes", "textarea", 0, None)]},
 "intakes": {"title": "Rescue & Intake", "table": "intakes", "roles": STAFF_ROLES,
          "list": ["animal_name", "found_location", "rescuer_name", "condition", "intake_date"],
          "search": ["found_location", "rescuer_name", "condition"],
          "fields": [("animal_id", "Animal", "animal", 1, None), ("found_location", "Found location", "text", 1, None),
                     ("rescuer_name", "Rescuer name", "text", 0, None), ("rescuer_phone", "Rescuer phone", "text", 0, None),
                     ("condition", "Condition on arrival", "text", 0, None), ("intake_date", "Intake date", "date", 1, None),
                     ("notes", "Notes", "textarea", 0, None)]},
 "feeding": {"title": "Feeding Schedules", "table": "feeding", "roles": STAFF_ROLES,
          "list": ["animal_name", "food", "amount", "times"],
          "search": ["food"],
          "fields": [("animal_id", "Animal", "animal", 1, None), ("food", "Food", "text", 1, None),
                     ("amount", "Amount", "text", 0, None), ("times", "Feeding times (e.g. 08:00, 18:00)", "text", 1, None),
                     ("notes", "Notes", "textarea", 0, None)]},
 "inventory": {"title": "Inventory & Medicine Stock", "table": "inventory", "roles": STAFF_ROLES,
          "list": ["name", "category", "quantity", "unit", "low_threshold", "expiry_date", "price"],
          "search": ["name", "category"],
          "fields": [("name", "Item name", "text", 1, None), ("category", "Category", "select", 1, [("Medicine", "Medicine"), ("Food", "Food"), ("Supplies", "Supplies"), ("Equipment", "Equipment")]),
                     ("quantity", "Quantity", "number", 1, None), ("unit", "Unit", "text", 1, None),
                     ("low_threshold", "Low-stock threshold", "number", 1, None), ("expiry_date", "Expiry date", "date", 0, None),
                     ("price", "Unit price (PKR)", "number", 0, None)]},
 "donors": {"title": "Donors", "table": "donors", "roles": STAFF_ROLES,
          "list": ["name", "email", "phone", "address"],
          "search": ["name", "email"],
          "fields": [("name", "Donor name", "text", 1, None), ("email", "Email", "text", 0, None),
                     ("phone", "Phone", "text", 0, None), ("address", "Address", "text", 0, None)]},
 "donations": {"title": "Donations", "table": "donations", "roles": STAFF_ROLES,
          "list": ["donor_name", "amount", "donation_date", "method", "notes"],
          "search": ["notes"],
          "fields": [("donor_id", "Donor", "donor", 1, None), ("amount", "Amount (PKR)", "number", 1, None),
                     ("donation_date", "Date", "date", 1, None),
                     ("method", "Method", "select", 1, [("cash", "Cash"), ("bank transfer", "Bank transfer"), ("card", "Card"), ("online", "Online")]),
                     ("notes", "Notes", "textarea", 0, None)]},
 "finances": {"title": "Income & Expense Ledger", "table": "finances", "roles": MANAGE_ROLES,
          "list": ["kind", "category", "amount", "txn_date", "description"],
          "search": ["category", "description"],
          "fields": [("kind", "Type", "select", 1, [("income", "Income"), ("expense", "Expense")]),
                     ("category", "Category", "text", 1, None), ("amount", "Amount (PKR)", "number", 1, None),
                     ("txn_date", "Date", "date", 1, None), ("description", "Description", "textarea", 0, None)]},
 "kennels": {"title": "Kennels & Capacity", "table": "kennels", "roles": STAFF_ROLES,
          "list": ["name", "area", "capacity", "occupied"],
          "search": ["name", "area"],
          "fields": [("name", "Kennel / area name", "text", 1, None), ("area", "Area description", "text", 1, None),
                     ("capacity", "Capacity", "number", 1, None)]},
 "lost-found": {"title": "Lost & Found Animals", "table": "lost_found", "roles": STAFF_ROLES,
          "list": ["report_type", "species", "breed", "color", "location", "reporter_name", "report_date", "status"],
          "search": ["breed", "color", "location", "reporter_name"],
          "fields": [("report_type", "Report type", "select", 1, [("lost", "Lost"), ("found", "Found")]),
                     ("species", "Species", "select", 1, [(s, s.capitalize()) for s in SPECIES]),
                     ("breed", "Breed", "text", 0, None), ("color", "Colour / markings", "text", 0, None),
                     ("location", "Location", "text", 1, None), ("reporter_name", "Reporter name", "text", 1, None),
                     ("reporter_phone", "Reporter phone", "text", 0, None), ("report_date", "Report date", "date", 1, None),
                     ("status", "Status", "select", 1, [("open", "Open"), ("matched", "Matched"), ("reunited", "Reunited"), ("closed", "Closed")]),
                     ("description", "Description", "textarea", 0, None)]},
 "critical": {"title": "Emergency & Critical Care", "table": "critical_cases", "roles": STAFF_ROLES,
          "list": ["animal_name", "severity", "description", "status", "reported_date", "vet_name"],
          "search": ["description"],
          "fields": [("animal_id", "Animal", "animal", 1, None),
                     ("severity", "Severity", "select", 1, [("critical", "Critical"), ("serious", "Serious"), ("watch", "Watch")]),
                     ("description", "Description", "textarea", 1, None),
                     ("status", "Status", "select", 1, [("open", "Open"), ("in treatment", "In treatment"), ("stable", "Stable"), ("resolved", "Resolved")]),
                     ("reported_date", "Reported date", "date", 1, None), ("assigned_vet_id", "Assigned vet", "vet", 0, None)]},
}

LIST_JOINS = {
 "vaccinations": "LEFT JOIN animals ON animals.id=vaccinations.animal_id LEFT JOIN vets ON vets.id=vaccinations.vet_id",
 "prescriptions": "LEFT JOIN animals ON animals.id=prescriptions.animal_id LEFT JOIN vets ON vets.id=prescriptions.vet_id",
 "appointments": "LEFT JOIN animals ON animals.id=appointments.animal_id LEFT JOIN vets ON vets.id=appointments.vet_id",
 "foster-placements": "LEFT JOIN animals ON animals.id=foster_placements.animal_id LEFT JOIN foster_families ON foster_families.id=foster_placements.family_id",
 "intakes": "LEFT JOIN animals ON animals.id=intakes.animal_id",
 "feeding": "LEFT JOIN animals ON animals.id=feeding.animal_id",
 "donations": "LEFT JOIN donors ON donors.id=donations.donor_id",
 "lost_found": "",
 "critical": "LEFT JOIN animals ON animals.id=critical_cases.animal_id LEFT JOIN vets ON vets.id=critical_cases.assigned_vet_id",
 "kennels": "",
}
LIST_SELECT = {
 "vaccinations": "vaccinations.*, animals.name AS animal_name, vets.name AS vet_name",
 "prescriptions": "prescriptions.*, animals.name AS animal_name, vets.name AS vet_name",
 "appointments": "appointments.*, animals.name AS animal_name, vets.name AS vet_name",
 "foster-placements": "foster_placements.*, animals.name AS animal_name, foster_families.name AS family_name",
 "intakes": "intakes.*, animals.name AS animal_name",
 "feeding": "feeding.*, animals.name AS animal_name",
 "donations": "donations.*, donors.name AS donor_name",
 "critical": "critical_cases.*, animals.name AS animal_name, vets.name AS vet_name",
 "kennels": "kennels.*, (SELECT COUNT(*) FROM animals WHERE kennel_id=kennels.id AND status != 'adopted') AS occupied",
}

def _fk_options(db):
    return {
        "animal": [(r["id"], f"{r['name']} ({r['animal_code'] or ''})") for r in db.execute("SELECT id, name, animal_code FROM animals ORDER BY name")],
        "vet": [(r["id"], r["name"]) for r in db.execute("SELECT id, name FROM vets WHERE active=1 ORDER BY name")],
        "donor": [(r["id"], r["name"]) for r in db.execute("SELECT id, name FROM donors ORDER BY name")],
        "family": [(r["id"], r["name"]) for r in db.execute("SELECT id, name FROM foster_families WHERE active=1 ORDER BY name")],
    }

def _read_module_form(mod, form):
    values, errors = {}, []
    for name, label, ftype, req, opts in mod["fields"]:
        raw = form.get(name, "")
        if ftype == "number":
            try:
                values[name] = float(raw) if raw not in ("", None) else None
                if req and values[name] is None:
                    errors.append(label)
                elif values[name] is not None and values[name] < 0:
                    errors.append(label + " (must be 0 or more)")
            except ValueError:
                errors.append(label)
        elif ftype in ("animal", "vet", "donor", "family"):
            try:
                values[name] = int(raw) if raw else None
            except ValueError:
                values[name] = None
            if req and not values[name]:
                errors.append(label)
        else:
            values[name] = clean(raw, 2000) if ftype == "textarea" else clean(raw, 300)
            if req and not values[name]:
                errors.append(label)
            if opts and values[name] and values[name] not in [o[0] for o in opts]:
                errors.append(label)
    # created_by for donations/finances/appointments
    return values, errors

@app.route("/module/<slug>")
@login_required
def module_list(slug):
    mod = MODULES.get(slug)
    if not mod:
        abort(404)
    if role_of(current_user()) not in mod["roles"] and role_of(current_user()) not in ("super_admin", "admin"):
        # adopters/volunteers may view lost-found only
        if not (slug == "lost-found" and role_of(current_user()) in ("volunteer", "adopter")):
            abort(403)
    db = get_db()
    q = clean(request.args.get("q", ""), 100)
    sort, direction = sort_param("id", mod["list"] + ["id"])
    page = request.args.get("page", 1, type=int)
    table = mod["table"]
    sel = LIST_SELECT.get(slug, f"{table}.*")
    base = f"SELECT {sel} FROM {table} {LIST_JOINS.get(slug, '')}"
    where, params = [], []
    if q and mod["search"]:
        where.append("(" + " OR ".join(f"{c} LIKE ?" for c in mod["search"]) + ")")
        params += [f"%{q}%"] * len(mod["search"])
    if slug == "vaccinations" and request.args.get("filter") in ("due", "overdue"):
        if request.args["filter"] == "due":
            where.append("vaccinations.status='scheduled' AND due_date BETWEEN date('now') AND date('now','+14 days')")
        else:
            where.append("((vaccinations.status='scheduled' AND due_date < date('now')) OR vaccinations.status='overdue')")
    if slug == "inventory" and request.args.get("filter") == "low":
        where.append("quantity <= low_threshold")
    if slug == "critical" and request.args.get("filter") == "open":
        where.append("critical_cases.status IN ('open','in treatment')")
    if where:
        base += " WHERE " + " AND ".join(where)
    sort_col = sort if "." not in sort else sort
    # sort only on real columns of the base table or safe aliases
    allowed_sort = set(mod["list"]) | {"id"}
    if sort not in allowed_sort:
        sort = "id"
    base += f" ORDER BY {sort} {direction.upper()}"
    rows, total, pages, page = paginate(base, params, page, 10)
    extra = {}
    if slug == "lost-found":
        # matching hints: lost vs found with same species/breed/location words
        hints = []
        for r in rows:
            other = "found" if r["report_type"] == "lost" else "lost"
            m = db.execute("SELECT * FROM lost_found WHERE report_type=? AND species=? AND status='open' AND id != ? LIMIT 3",
                           (other, r["species"], r["id"])).fetchall()
            hints.append(m)
        extra["hints"] = hints
    if slug == "donations":
        extra["donor_totals"] = db.execute("SELECT donors.name, COALESCE(SUM(donations.amount),0) AS total, COUNT(donations.id) AS n "
                                           "FROM donors LEFT JOIN donations ON donations.donor_id=donors.id GROUP BY donors.id ORDER BY total DESC").fetchall()
        extra["donation_total"] = db.execute("SELECT COALESCE(SUM(amount),0) FROM donations").fetchone()[0]
    if slug == "finances":
        extra["fin_total"] = db.execute("SELECT COALESCE(SUM(CASE WHEN kind='income' THEN amount ELSE 0 END),0) AS income, "
                                        "COALESCE(SUM(CASE WHEN kind='expense' THEN amount ELSE 0 END),0) AS expense FROM finances").fetchone()
    return render_template("module_list.html", slug=slug, mod=mod, rows=rows, total=total, pages=pages, page=page,
                           q=q, sort=sort, direction=direction, can_edit=role_of(current_user()) in mod["roles"], **extra)

@app.route("/module/<slug>/add", methods=["GET", "POST"])
@login_required
def module_add(slug):
    mod = MODULES.get(slug)
    if not mod:
        abort(404)
    if role_of(current_user()) not in mod["roles"]:
        abort(403)
    db = get_db()
    if request.method == "POST":
        values, errors = _read_module_form(mod, request.form)
        if errors:
            flash("Please fill in correctly: " + ", ".join(errors) + ".", "error")
            return render_template("module_form.html", slug=slug, mod=mod, row=None, options=_fk_options(db))
        if slug == "donations":
            values["created_by"] = current_user()["id"]
        if slug == "finances":
            values["created_by"] = current_user()["id"]
        if slug == "appointments":
            values["created_by"] = current_user()["id"]
            # Double-booking guard: a vet cannot have two scheduled appointments
            # at the same date and time. Completed/cancelled/no-show slots do not block.
            clash = db.execute(
                "SELECT id FROM appointments WHERE vet_id=? AND appt_date=? AND appt_time=? AND status='scheduled'",
                (values.get("vet_id"), values.get("appt_date"), values.get("appt_time"))).fetchone()
            if clash:
                flash("This vet already has an appointment at that date and time.", "error")
                return render_template("module_form.html", slug=slug, mod=mod, row=None, options=_fk_options(db))
        cols = ", ".join(values.keys())
        db.execute(f"INSERT INTO {mod['table']} ({cols}) VALUES ({','.join('?' * len(values))})", list(values.values()))
        db.commit()
        audit(f"{slug}_add", mod["table"], None, f"Added {mod['title']} record")
        flash(f"{mod['title']} record added.", "success")
        return redirect(url_for("module_list", slug=slug))
    return render_template("module_form.html", slug=slug, mod=mod, row=None, options=_fk_options(db))

@app.route("/module/<slug>/<int:rid>/edit", methods=["GET", "POST"])
@login_required
def module_edit(slug, rid):
    mod = MODULES.get(slug)
    if not mod:
        abort(404)
    if role_of(current_user()) not in mod["roles"]:
        abort(403)
    db = get_db()
    row = db.execute(f"SELECT * FROM {mod['table']} WHERE id=?", (rid,)).fetchone()
    if row is None:
        abort(404)
    if request.method == "POST":
        values, errors = _read_module_form(mod, request.form)
        if errors:
            flash("Please fill in correctly: " + ", ".join(errors) + ".", "error")
            return render_template("module_form.html", slug=slug, mod=mod, row=row, options=_fk_options(db))
        if slug == "appointments":
            # Double-booking guard (edit path): same check as add, but exclude
            # the appointment being edited so saving it unchanged is allowed.
            clash = db.execute(
                "SELECT id FROM appointments WHERE vet_id=? AND appt_date=? AND appt_time=? AND status='scheduled' AND id != ?",
                (values.get("vet_id"), values.get("appt_date"), values.get("appt_time"), rid)).fetchone()
            if clash:
                flash("This vet already has an appointment at that date and time.", "error")
                return render_template("module_form.html", slug=slug, mod=mod, row=row, options=_fk_options(db))
        sets = ", ".join(f"{k}=?" for k in values)
        db.execute(f"UPDATE {mod['table']} SET {sets} WHERE id=?", list(values.values()) + [rid])
        db.commit()
        audit(f"{slug}_edit", mod["table"], rid, f"Edited {mod['title']} #{rid}")
        flash("Record updated.", "success")
        return redirect(url_for("module_list", slug=slug))
    return render_template("module_form.html", slug=slug, mod=mod, row=row, options=_fk_options(db))

@app.route("/module/<slug>/<int:rid>/delete", methods=["POST"])
@login_required
def module_delete(slug, rid):
    mod = MODULES.get(slug)
    if not mod:
        abort(404)
    if role_of(current_user()) not in mod["roles"]:
        abort(403)
    db = get_db()
    db.execute(f"DELETE FROM {mod['table']} WHERE id=?", (rid,))
    db.commit()
    audit(f"{slug}_delete", mod["table"], rid, f"Deleted {mod['title']} #{rid}")
    flash("Record deleted.", "success")
    return redirect(url_for("module_list", slug=slug))

@app.route("/module/<slug>/<int:rid>/mark-administered", methods=["POST"])
@login_required
def vacc_mark(slug, rid):
    if slug != "vaccinations" or role_of(current_user()) not in STAFF_ROLES:
        abort(403)
    db = get_db()
    db.execute("UPDATE vaccinations SET status='administered', administered_date=date('now') WHERE id=?", (rid,))
    db.commit()
    flash("Vaccination marked as administered.", "success")
    return redirect(url_for("module_list", slug=slug))

# ---------------------------------------------------------------- contracts
@app.route("/contracts")
@login_required
def contracts_list():
    db = get_db()
    user = current_user()
    if role_of(user) == "adopter":
        rows = db.execute("SELECT contracts.*, animals.name AS animal_name, users.name AS adopter_name FROM contracts "
                          "JOIN animals ON animals.id=contracts.animal_id JOIN users ON users.id=contracts.adopter_id "
                          "WHERE contracts.adopter_id=? ORDER BY contracts.id DESC", (user["id"],)).fetchall()
    elif role_of(user) in MANAGE_ROLES + ["staff"]:
        rows = db.execute("SELECT contracts.*, animals.name AS animal_name, users.name AS adopter_name FROM contracts "
                          "JOIN animals ON animals.id=contracts.animal_id JOIN users ON users.id=contracts.adopter_id "
                          "ORDER BY contracts.id DESC").fetchall()
    else:
        abort(403)
    return render_template("contracts.html", rows=rows)

@app.route("/contracts/create/<int:app_id>", methods=["GET", "POST"])
@roles_required(*MANAGE_ROLES)
def contract_create(app_id):
    db = get_db()
    app_row = db.execute("SELECT applications.*, animals.name AS animal_name, animals.species, animals.breed, users.name AS adopter_name, users.email AS adopter_email "
                         "FROM applications JOIN animals ON animals.id=applications.animal_id JOIN users ON users.id=applications.user_id "
                         "WHERE applications.id=?", (app_id,)).fetchone()
    if app_row is None:
        abort(404)
    if app_row["status"] != "approved":
        flash("Contracts can only be created for approved applications.", "error")
        return redirect(url_for("admin"))
    existing = db.execute("SELECT * FROM contracts WHERE application_id=?", (app_id,)).fetchone()
    if existing:
        return redirect(url_for("contract_view", cid=existing["id"]))
    fee = db.execute("SELECT value FROM settings WHERE key='adoption_fee'").fetchone()
    fee = fee["value"] if fee else "3000"
    terms = (f"Adoption Contract — {app_row['animal_name']} ({app_row['species']}, {app_row['breed']}). "
             f"Adopter {app_row['adopter_name']} ({app_row['adopter_email']}) agrees to provide food, shelter, "
             f"veterinary care and a safe home; never to abandon, sell or use the animal for breeding or fighting; "
             f"to return the animal to Paws & Care Animal Shelter if they can no longer care for it; and to allow "
             f"a follow-up welfare visit. Adoption fee: PKR {fee}.")
    if request.method == "POST":
        terms = clean(request.form.get("terms"), 5000)
        signed = request.form.get("signed_date") or today()
        cur = db.execute("INSERT INTO contracts (application_id, animal_id, adopter_id, terms, signed_date, status) VALUES (?,?,?,?,?,'signed')",
                         (app_id, app_row["animal_id"], app_row["user_id"], terms, signed))
        db.commit()
        audit("contract_create", "contract", cur.lastrowid, f"Contract for {app_row['animal_name']}")
        flash("Adoption contract created and signed.", "success")
        return redirect(url_for("contract_view", cid=cur.lastrowid))
    return render_template("contract_form.html", app_row=app_row, terms=terms, fee=fee)

@app.route("/contracts/<int:cid>")
@login_required
def contract_view(cid):
    db = get_db()
    c = db.execute("SELECT contracts.*, animals.name AS animal_name, animals.species, animals.breed, animals.animal_code, "
                   "users.name AS adopter_name, users.email AS adopter_email, applications.applicant_name, applications.phone, applications.address "
                   "FROM contracts JOIN animals ON animals.id=contracts.animal_id JOIN users ON users.id=contracts.adopter_id "
                   "JOIN applications ON applications.id=contracts.application_id WHERE contracts.id=?", (cid,)).fetchone()
    if c is None:
        abort(404)
    user = current_user()
    if role_of(user) == "adopter" and c["adopter_id"] != user["id"]:
        abort(403)
    return render_template("contract.html", c=c)

@app.route("/contracts/<int:cid>.pdf")
@login_required
def contract_pdf(cid):
    db = get_db()
    c = db.execute("SELECT contracts.*, animals.name AS animal_name, animals.species, animals.breed, users.name AS adopter_name, users.email AS adopter_email "
                   "FROM contracts JOIN animals ON animals.id=contracts.animal_id JOIN users ON users.id=contracts.adopter_id WHERE contracts.id=?", (cid,)).fetchone()
    if c is None:
        abort(404)
    user = current_user()
    if role_of(user) == "adopter" and c["adopter_id"] != user["id"]:
        abort(403)
    lines = ["## Adoption Contract", f"Contract #{c['id']}  |  Status: {c['status']}  |  Signed: {c['signed_date'] or '—'}", "",
             f"Animal: {c['animal_name']} ({c['species']}, {c['breed']})",
             f"Adopter: {c['adopter_name']} — {c['adopter_email']}", "", "## Terms", c["terms"], "",
             "Adopter signature: ______________________", "Shelter signature: ______________________"]
    data = make_pdf("Adoption Contract", lines)
    return send_file(io.BytesIO(data), mimetype="application/pdf", as_attachment=True,
                     download_name=f"adoption-contract-{c['id']}.pdf")

@app.route("/reports/medical/<int:animal_id>.pdf")
@login_required
def medical_pdf(animal_id):
    if role_of(current_user()) not in STAFF_ROLES + ["adopter"]:
        abort(403)
    db = get_db()
    animal = db.execute("SELECT * FROM animals WHERE id=?", (animal_id,)).fetchone()
    if animal is None:
        abort(404)
    records = db.execute("SELECT * FROM medical_records WHERE animal_id=? ORDER BY record_date DESC", (animal_id,)).fetchall()
    vacs = db.execute("SELECT * FROM vaccinations WHERE animal_id=? ORDER BY due_date", (animal_id,)).fetchall()
    lines = ["## Medical Report", f"{animal['name']} ({animal['animal_code'] or ''}) — {animal['species']}, {animal['breed']}, "
             f"{animal['age_years']} yrs, {animal['gender']}. Health: {animal['health_status']}. Vaccination: {animal['vaccination_status']}.", "",
             "## Medical records"]
    for r in records:
        lines.append(f"{r['record_date']}: {r['treatment']} — {r['vet']}. {r['notes'] or ''}")
    lines += ["", "## Vaccinations"]
    for v in vacs:
        lines.append(f"{v['vaccine_name']}: due {v['due_date']}, status {v['status']}" + (f", given {v['administered_date']}" if v['administered_date'] else ""))
    data = make_pdf(f"Medical Report — {animal['name']}", lines)
    return send_file(io.BytesIO(data), mimetype="application/pdf", as_attachment=True,
                     download_name=f"medical-report-{animal['name'].lower()}.pdf")

@app.route("/reports/adoptions.pdf")
@roles_required(*MANAGE_ROLES)
def adoptions_pdf():
    db = get_db()
    rows = db.execute("SELECT applications.*, animals.name AS animal_name, users.name AS user_name FROM applications "
                      "JOIN animals ON animals.id=applications.animal_id JOIN users ON users.id=applications.user_id ORDER BY applications.created_at DESC").fetchall()
    lines = ["## Adoption Applications Report", f"Total applications: {len(rows)}", ""]
    for r in rows:
        lines.append(f"#{r['id']} {r['created_at'][:10]}: {r['applicant_name']} ({r['user_name']}) — {r['animal_name']} — {r['status']}")
    data = make_pdf("Adoption Applications Report", lines)
    return send_file(io.BytesIO(data), mimetype="application/pdf", as_attachment=True, download_name="adoption-report.pdf")

# ---------------------------------------------------------------- analytics / capacity / settings / audit / users
@app.route("/analytics")
@roles_required(*STAFF_ROLES)
def analytics():
    db = get_db()
    health = db.execute("SELECT health_status, COUNT(*) AS c FROM animals GROUP BY health_status ORDER BY c DESC").fetchall()
    by_species = db.execute("SELECT species, COUNT(*) AS c FROM animals GROUP BY species").fetchall()
    monthly = db.execute("SELECT strftime('%Y-%m', record_date) AS m, COUNT(*) AS c FROM medical_records GROUP BY m ORDER BY m DESC LIMIT 8").fetchall()
    monthly = list(reversed(monthly))
    due, over = vacc_due(db)
    return render_template("analytics.html", health=health, by_species=by_species, monthly=monthly,
                           due=due, over=over,
                           health_svg=svg_bar_chart([(h["health_status"][:18], h["c"]) for h in health]),
                           species_svg=svg_bar_chart([(s["species"], s["c"]) for s in by_species]),
                           monthly_svg=svg_bar_chart([(m["m"], m["c"]) for m in monthly] or [("—", 0)]))

@app.route("/capacity")
@login_required
def capacity_page():
    db = get_db()
    rows = capacity(db)
    total_cap = sum(r["capacity"] for r in rows)
    total_occ = sum(r["occupied"] for r in rows)
    return render_template("capacity.html", rows=rows, total_cap=total_cap, total_occ=total_occ)

@app.route("/settings", methods=["GET", "POST"])
@roles_required("super_admin", "admin")
def settings_page():
    db = get_db()
    if request.method == "POST":
        for key in ("shelter_name", "shelter_phone", "shelter_email", "shelter_address", "adoption_fee", "currency"):
            val = clean(request.form.get(key), 300)
            if val:
                db.execute("INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, val))
        db.commit()
        audit("settings_update", "settings", None, "System configuration updated")
        flash("Settings saved.", "success")
        return redirect(url_for("settings_page"))
    settings = {r["key"]: r["value"] for r in db.execute("SELECT key, value FROM settings")}
    return render_template("settings.html", settings=settings)

@app.route("/audit-log")
@roles_required("super_admin", "admin")
def audit_log():
    db = get_db()
    page = request.args.get("page", 1, type=int)
    rows, total, pages, page = paginate(
        "SELECT audit_log.*, users.name AS user_name FROM audit_log LEFT JOIN users ON users.id=audit_log.user_id ORDER BY audit_log.created_at DESC",
        [], page, 20)
    return render_template("audit.html", rows=rows, total=total, pages=pages, page=page)

@app.route("/users")
@roles_required("super_admin", "admin")
def users_list():
    db = get_db()
    page = request.args.get("page", 1, type=int)
    q = clean(request.args.get("q", ""), 100)
    query = "SELECT * FROM users WHERE 1=1"
    params = []
    if q:
        query += " AND (name LIKE ? OR email LIKE ?)"; params += [f"%{q}%", f"%{q}%"]
    query += " ORDER BY name"
    rows, total, pages, page = paginate(query, params, page, 10)
    return render_template("users.html", rows=rows, total=total, pages=pages, page=page, q=q, roles=ROLES, labels=ROLE_LABEL)

@app.route("/users/<int:uid>/role", methods=["POST"])
@roles_required("super_admin", "admin")
def user_set_role(uid):
    role = request.form.get("role", "")
    if role not in ROLES:
        abort(400)
    db = get_db()
    target = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if target is None:
        abort(404)
    # only super_admin may grant/revoke super_admin
    if role == "super_admin" and role_of(current_user()) != "super_admin":
        abort(403)
    db.execute("UPDATE users SET role=?, is_admin=? WHERE id=?", (role, 1 if role in ("super_admin", "admin") else 0, uid))
    db.commit()
    audit("user_role_change", "user", uid, f"Role -> {role}")
    flash(f"{target['name']} is now {ROLE_LABEL[role]}.", "success")
    return redirect(url_for("users_list"))

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5003)), debug=False)
