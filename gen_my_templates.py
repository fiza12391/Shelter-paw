"""Generate Jinja templates for MY app.py (module/<slug> design, csrf_token string, unread_notif, user_role)."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(BASE, "templates")
def w(name, content):
    with open(os.path.join(T, name), "w") as f:
        f.write(content)
    print("wrote", name)

CSRF = '<input type="hidden" name="csrf_token" value="{{ csrf_token }}">'

w("base.html", """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{% block title %}{{ shelter_name }} — Animal Welfare ERP{% endblock %}</title>
<link rel="stylesheet" href="{{ url_for('static', filename='style.css') }}">
<script>(function(){var t=localStorage.getItem('pc-theme');if(t){document.documentElement.setAttribute('data-theme',t);}})();
function toggleTheme(){var d=document.documentElement;var n=d.getAttribute('data-theme')==='dark'?'light':'dark';d.setAttribute('data-theme',n);localStorage.setItem('pc-theme',n);}</script>
</head>
<body><div class="layout">
<aside class="sidebar">
<a class="logo" href="{{ url_for('index') }}">&#128062; Paws &amp; Care<small>{{ shelter_name }} · Animal Welfare ERP</small></a>
<nav>
<a href="{{ url_for('index') }}">Home</a>
<a href="{{ url_for('browse') }}">Find a Pet</a>
<a href="{{ url_for('module_list', slug='lost-found') }}">Lost &amp; Found</a>
<a href="{{ url_for('staff_list') }}">Our Team</a>
{% if user %}
<div class="nav-section">My space</div>
<a href="{{ url_for('dashboard') }}">My Dashboard</a>
<a href="{{ url_for('my_applications') }}">My Applications</a>
<a href="{{ url_for('contracts_list') }}">My Contracts</a>
<a href="{{ url_for('notifications') }}">Notifications{% if unread_notif %} ({{ unread_notif }}){% endif %}</a>
<a href="{{ url_for('profile') }}">Profile &amp; Settings</a>
{% if user_role in ['super_admin','admin','manager','veterinarian','staff'] %}
<div class="nav-section">Shelter</div>
<a href="{{ url_for('admin') }}">Admin Panel</a>
<a href="{{ url_for('module_list', slug='vets') }}">Veterinarians</a>
<a href="{{ url_for('module_list', slug='vaccinations') }}">Vaccinations</a>
<a href="{{ url_for('module_list', slug='prescriptions') }}">Prescriptions</a>
<a href="{{ url_for('module_list', slug='appointments') }}">Appointments</a>
<a href="{{ url_for('module_list', slug='foster-families') }}">Foster Families</a>
<a href="{{ url_for('module_list', slug='foster-placements') }}">Foster Placements</a>
<a href="{{ url_for('module_list', slug='intakes') }}">Rescue &amp; Intake</a>
<a href="{{ url_for('module_list', slug='feeding') }}">Feeding</a>
<a href="{{ url_for('module_list', slug='inventory') }}">Inventory</a>
<a href="{{ url_for('module_list', slug='donors') }}">Donors</a>
<a href="{{ url_for('module_list', slug='donations') }}">Donations</a>
<a href="{{ url_for('module_list', slug='finances') }}">Finance Ledger</a>
<a href="{{ url_for('module_list', slug='kennels') }}">Kennels</a>
<a href="{{ url_for('module_list', slug='critical') }}">Critical Care</a>
<a href="{{ url_for('analytics') }}">Health Analytics</a>
<a href="{{ url_for('capacity_page') }}">Capacity</a>
{% endif %}
{% if user_role in ['super_admin','admin'] %}
<div class="nav-section">Administration</div>
<a href="{{ url_for('users_list') }}">Users &amp; Roles</a>
<a href="{{ url_for('audit_log') }}">Audit Log</a>
<a href="{{ url_for('settings_page') }}">System Settings</a>
{% endif %}
<a href="{{ url_for('activity_feed') }}">Activity Feed</a>
{% endif %}
</nav>
</aside>
<main class="main"><div class="container">
<div class="topbar">
<form class="searchbar" method="get" action="{{ url_for('global_search') if user else url_for('browse') }}">
<input type="text" name="q" placeholder="Search animals, people, donations…" aria-label="Search">
<button class="btn btn-small" type="submit">Search</button></form>
<span class="spacer"></span>
<button class="btn btn-small btn-ghost" type="button" onclick="toggleTheme()">&#9788; Dark / Light</button>
{% if user %}<span class="hint">Hi, {{ user.name }} · {{ role_label }}</span>
<a class="btn btn-small btn-outline" href="{{ url_for('logout') }}">Log out</a>
{% else %}<a class="btn btn-small" href="{{ url_for('login') }}">Log in</a>
<a class="btn btn-small btn-outline" href="{{ url_for('register') }}">Sign up</a>{% endif %}
</div>
{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}
<div class="flash {{ category }}">{{ message }}</div>{% endfor %}{% endif %}{% endwith %}
{% block content %}{% endblock %}
<footer>{{ shelter_name }} — every animal deserves a home. Built with Flask + SQLite.</footer>
</div></main></div></body></html>
""")

w("error.html", """{% extends "base.html" %}{% block title %}{{ code }} — {{ title }}{% endblock %}
{% block content %}<div class="panel" style="text-align:center;padding:40px">
<h1>{{ code }} — {{ title }}</h1><p>{{ message }}</p>
<p><a class="btn" href="{{ url_for('index') }}">Back home</a></p></div>{% endblock %}
""")

w("index.html", """{% extends "base.html" %}{% block title %}Home — {{ shelter_name }}{% endblock %}
{% block content %}
<section class="hero"><h1>Every animal deserves a home</h1>
<p>Rescued dogs, cats, a rabbit and a parrot are waiting for a family. Browse them, meet them, and apply to adopt.</p>
<div class="hero-buttons"><a class="btn" href="{{ url_for('browse') }}">Find a Pet</a>
<a class="btn btn-secondary" href="{{ url_for('staff_list') }}">Meet Our Team</a>
{% if user %}<a class="btn btn-outline" href="{{ url_for('dashboard') }}">Open Dashboard</a>{% endif %}</div>
<div class="stats">
<div class="stat"><strong>{{ counts.total or 0 }}</strong><span>animals in care</span></div>
<div class="stat"><strong>{{ counts.available or 0 }}</strong><span>available to adopt</span></div>
<div class="stat"><strong>{{ counts.adopted or 0 }}</strong><span>adopted</span></div>
<div class="stat"><strong>{{ counts.foster or 0 }}</strong><span>in foster care</span></div>
<div class="stat"><strong>{{ counts.medical_hold or 0 }}</strong><span>on medical hold</span></div>
<div class="stat"><strong>{{ counts.pending_apps or 0 }}</strong><span>pending applications</span></div>
</div></section>
{% if vacc_overdue %}<div class="panel"><h2>⚠ Vaccinations overdue ({{ vacc_overdue|length }})</h2>
{% for v in vacc_overdue %}<p><a href="{{ url_for('animal_detail', animal_id=v.animal_id) }}">{{ v.animal_name }}</a> — {{ v.vaccine_name }}, due {{ v.due_date }}</p>{% endfor %}</div>{% endif %}
{% if critical %}<div class="panel"><h2>🚨 Critical care cases</h2>
{% for c in critical %}<p><a href="{{ url_for('animal_detail', animal_id=c.animal_id) }}">{{ c.animal_name }}</a> — {{ c.severity }}: {{ c.description }}</p>{% endfor %}</div>{% endif %}
<div class="panel"><h2>Shelter capacity</h2>
{% for k in kennels %}<p>{{ k.name }} — {{ k.occupied }}/{{ k.capacity }} occupied</p>
<div class="cap-bar"><i style="width:{{ (100*k.occupied/k.capacity)|int if k.capacity else 0 }}%"></i></div>{% endfor %}</div>
<h2>Available now</h2>
{% if available %}<div class="grid">{% for animal in available %}{% include "animal_card.html" %}{% endfor %}</div>
{% else %}<div class="empty">No animals are available for adoption right now. Please check back soon.</div>{% endif %}
<h2>New arrivals</h2>
{% if recent %}<div class="grid">{% for animal in recent %}{% include "animal_card.html" %}{% endfor %}</div>{% endif %}
{% endblock %}
""")

w("animal_card.html", """<div class="card">
{% if animal.photo_filename %}<img src="{{ url_for('uploaded_file', filename=animal.photo_filename) }}" alt="{{ animal.name }}">{% endif %}
<div class="card-body">
<span class="badge species">{{ animal.species | capitalize }}</span>
<span class="badge status-{{ animal.status | replace(' ', '-') }}">{{ animal.status }}</span>
{% if animal.animal_code %}<span class="hint">{{ animal.animal_code }}</span>{% endif %}
<h3><a href="{{ url_for('animal_detail', animal_id=animal.id) }}">{{ animal.name }}</a></h3>
<p class="meta">{{ animal.breed }} · {{ animal.age_years }} yr{{ 's' if animal.age_years != 1 }} · {{ animal.gender }}</p>
<p class="meta">Health: {{ animal.health_status }} · {{ animal.vaccination_status | capitalize }}</p>
<p>{{ animal.description[:120] }}{% if animal.description|length > 120 %}…{% endif %}</p>
<a class="btn btn-small" href="{{ url_for('animal_detail', animal_id=animal.id) }}">View details</a>
</div></div>
""")

w("login.html", """{% extends "base.html" %}{% block title %}Log in — {{ shelter_name }}{% endblock %}
{% block content %}<div class="auth"><div class="panel"><h1>Welcome back</h1>
<p class="hint">Log in to apply to adopt, or to run the shelter.</p>
<form class="form" method="post" action="{{ url_for('login') }}">
""" + CSRF + """
<label>Email<input type="email" name="email" required></label>
<label>Password<input type="password" name="password" required></label>
<button class="btn" type="submit">Log in</button></form>
<p class="hint">No account yet? <a href="{{ url_for('register') }}">Sign up</a>.</p>
<p class="hint">Demo: admin@shelter.local / admin123 · vet@shelter.local / vet123 · adopter@shelter.local / adopter123</p>
</div></div>{% endblock %}
""")

w("register.html", """{% extends "base.html" %}{% block title %}Sign up — {{ shelter_name }}{% endblock %}
{% block content %}<div class="auth"><div class="panel"><h1>Create an account</h1>
<p class="hint">New accounts join as Adopters. Staff roles are assigned by an admin.</p>
<form class="form" method="post" action="{{ url_for('register') }}">
""" + CSRF + """
<label>Full name<input type="text" name="name" required></label>
<label>Email<input type="email" name="email" required></label>
<label>Password (at least 6 characters)<input type="password" name="password" required minlength="6"></label>
<button class="btn" type="submit">Create account</button></form>
<p class="hint">Already have an account? <a href="{{ url_for('login') }}">Log in</a>.</p>
</div></div>{% endblock %}
""")

w("browse.html", """{% extends "base.html" %}{% block title %}Find a Pet — {{ shelter_name }}{% endblock %}
{% block content %}<h1>Find a pet</h1><p>Search by name or breed, or filter by species and status.</p>
<form class="filters" method="get" action="{{ url_for('browse') }}">
<label>Search<input type="text" name="q" value="{{ filters.q }}" placeholder="e.g. Sheru, Labrador…"></label>
<label>Species<select name="species"><option value="">All species</option>
{% for s in species_list %}<option value="{{ s }}" {% if filters.species == s %}selected{% endif %}>{{ s | capitalize }}</option>{% endfor %}</select></label>
<label>Status<select name="status"><option value="">All statuses</option>
{% for st in statuses %}<option value="{{ st }}" {% if filters.status == st %}selected{% endif %}>{{ st | capitalize }}</option>{% endfor %}</select></label>
<label>Sort by<select name="sort">
<option value="intake_date" {% if sort=='intake_date' %}selected{% endif %}>Newest intake</option>
<option value="name" {% if sort=='name' %}selected{% endif %}>Name</option>
<option value="age_years" {% if sort=='age_years' %}selected{% endif %}>Age</option>
<option value="species" {% if sort=='species' %}selected{% endif %}>Species</option></select></label>
<label>Direction<select name="dir"><option value="desc" {% if direction=='desc' %}selected{% endif %}>Descending</option>
<option value="asc" {% if direction=='asc' %}selected{% endif %}>Ascending</option></select></label>
<button class="btn" type="submit">Search</button><a class="btn btn-outline" href="{{ url_for('browse') }}">Clear</a></form>
{% if animals %}<p class="hint">{{ total }} animal{{ 's' if total != 1 }} found.</p>
<div class="grid">{% for animal in animals %}{% include "animal_card.html" %}{% endfor %}</div>
<div class="pagination">{% if page > 1 %}<a href="{{ url_for('browse', q=filters.q, species=filters.species, status=filters.status, sort=sort, dir=direction, page=page-1) }}">← Previous</a>{% endif %}
<span class="current">Page {{ page }} of {{ pages }}</span>
{% if page < pages %}<a href="{{ url_for('browse', q=filters.q, species=filters.species, status=filters.status, sort=sort, dir=direction, page=page+1) }}">Next →</a>{% endif %}</div>
{% else %}<div class="empty">No animals match your search. <a href="{{ url_for('browse') }}">Clear the filters</a> to see them all.</div>{% endif %}
{% endblock %}
""")

w("animal.html", """{% extends "base.html" %}{% block title %}{{ animal.name }} — {{ shelter_name }}{% endblock %}
{% block content %}
<h1>{{ animal.name }}
<span class="badge species">{{ animal.species | capitalize }}</span>
<span class="badge status-{{ animal.status | replace(' ', '-') }}">{{ animal.status }}</span>
{% if animal.animal_code %}<span class="hint">{{ animal.animal_code }}</span>{% endif %}</h1>
<div class="detail"><div>
{% if animal.photo_filename %}<img src="{{ url_for('uploaded_file', filename=animal.photo_filename) }}" alt="{{ animal.name }}">{% endif %}
<ul class="facts">
<li><strong>Breed:</strong> {{ animal.breed }}</li>
<li><strong>Age:</strong> {{ animal.age_years }} year{{ 's' if animal.age_years != 1 }}</li>
<li><strong>Gender:</strong> {{ animal.gender | capitalize }}</li>
<li><strong>Health:</strong> {{ animal.health_status }}</li>
<li><strong>Vaccination:</strong> {{ animal.vaccination_status | capitalize }}</li>
<li><strong>Intake date:</strong> {{ animal.intake_date }}</li>
<li><strong>Status:</strong> {{ animal.status | capitalize }}</li>
<li><strong>Kennel:</strong> {{ animal.kennel_name or '—' }}</li>
</ul><p>{{ animal.description }}</p>
{% if intake %}<p class="hint"><strong>Rescue:</strong> found at {{ intake.found_location }} ({{ intake.intake_date }}), condition: {{ intake.condition or '—' }}. Rescuer: {{ intake.rescuer_name or '—' }}.</p>{% endif %}
{% if foster %}<p class="notice">In foster care with {{ foster.family_name }} since {{ foster.start_date }}.</p>{% endif %}
{% if crit %}<p class="notice"><strong>Critical care:</strong> {% for c in crit %}{{ c.severity }} — {{ c.description }} ({{ c.status }}). {% endfor %}</p>{% endif %}
</div><div>
{% if animal.status == 'available' %}
{% if my_application %}<div class="notice"><strong>Your application for {{ animal.name }} is {{ my_application.status }}.</strong>
<p class="hint">Submitted {{ my_application.created_at[:10] }}. Manage it from <a href="{{ url_for('my_applications') }}">My Applications</a>.</p></div>
{% elif user %}<a class="btn" href="{{ url_for('apply', animal_id=animal.id) }}">Apply to Adopt {{ animal.name }}</a>
{% else %}<div class="notice">Please <a href="{{ url_for('login') }}">log in</a> to apply to adopt {{ animal.name }}.</div>{% endif %}
{% elif animal.status == 'adopted' %}<div class="notice">{{ animal.name }} has found a forever home!</div>
{% elif animal.status == 'foster' %}<div class="notice">{{ animal.name }} is currently in foster care.</div>
{% else %}<div class="notice">{{ animal.name }} is on medical hold while recovering. Check back soon.</div>{% endif %}
{% if user and user_role in ['super_admin','admin','manager','veterinarian','staff'] %}
<p style="margin-top:16px"><a class="btn btn-small" href="{{ url_for('admin_edit_animal', animal_id=animal.id) }}">Edit details</a>
<a class="btn btn-small btn-secondary" href="{{ url_for('admin_add_medical', animal_id=animal.id) }}">Add medical record</a>
<a class="btn btn-small btn-outline" href="{{ url_for('medical_pdf', animal_id=animal.id) }}">Medical report (PDF)</a></p>
<form class="form" method="post" action="{{ url_for('upload_photo', animal_id=animal.id) }}" enctype="multipart/form-data" style="margin-top:14px">
""" + CSRF + """
<label>Animal photo (PNG/JPG/WebP, max 2 MB)<input type="file" name="photo" accept=".png,.jpg,.jpeg,.webp" required></label>
<button class="btn btn-small" type="submit">Upload photo</button></form>
{% endif %}</div></div>
<h2>Medical records</h2>
{% if records %}<div class="table-wrap"><table><tr><th>Date</th><th>Treatment</th><th>Vet</th><th>Notes</th>
{% if user and user_role in ['super_admin','admin','manager','veterinarian','staff'] %}<th>Actions</th>{% endif %}</tr>
{% for r in records %}<tr><td>{{ r.record_date }}</td><td>{{ r.treatment }}</td><td>{{ r.vet }}</td><td>{{ r.notes or '—' }}</td>
{% if user and user_role in ['super_admin','admin','manager','veterinarian','staff'] %}<td>
<a class="btn-small" href="{{ url_for('admin_edit_medical', record_id=r.id) }}">Edit</a>
<form class="inline-form" method="post" action="{{ url_for('admin_delete_medical', record_id=r.id) }}" onsubmit="return confirm('Delete this medical record?');">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Delete</button></form></td>{% endif %}</tr>{% endfor %}</table></div>
{% else %}<p>No medical records yet for {{ animal.name }}.</p>{% endif %}
<h2>Vaccinations</h2>
{% if vacs %}<div class="table-wrap"><table><tr><th>Vaccine</th><th>Due</th><th>Given</th><th>Status</th><th>Vet</th></tr>
{% for v in vacs %}<tr><td>{{ v.vaccine_name }}</td><td>{{ v.due_date }}</td><td>{{ v.administered_date or '—' }}</td><td><span class="badge {{ v.status }}">{{ v.status }}</span></td><td>{{ v.vet_name or '—' }}</td></tr>{% endfor %}</table></div>
{% else %}<p>No vaccination schedule yet.</p>{% endif %}
<h2>Prescriptions</h2>
{% if presc %}<div class="table-wrap"><table><tr><th>Medicine</th><th>Dosage</th><th>Frequency</th><th>Dates</th><th>Outcome</th><th>Vet</th></tr>
{% for p in presc %}<tr><td>{{ p.medicine }}</td><td>{{ p.dosage }}</td><td>{{ p.frequency or '—' }}</td><td>{{ p.start_date or '—' }} → {{ p.end_date or '—' }}</td><td>{{ p.outcome or '—' }}</td><td>{{ p.vet_name or '—' }}</td></tr>{% endfor %}</table></div>
{% else %}<p>No prescriptions yet.</p>{% endif %}
<h2>Feeding schedule</h2>
{% if feed %}<div class="table-wrap"><table><tr><th>Food</th><th>Amount</th><th>Times</th><th>Notes</th></tr>
{% for f in feed %}<tr><td>{{ f.food }}</td><td>{{ f.amount or '—' }}</td><td>{{ f.times }}</td><td>{{ f.notes or '—' }}</td></tr>{% endfor %}</table></div>
{% else %}<p>No feeding schedule yet.</p>{% endif %}
<p><a href="{{ url_for('browse') }}">← Back to all animals</a></p>
{% endblock %}
""")

w("apply.html", """{% extends "base.html" %}{% block title %}Apply to adopt {{ animal.name }}{% endblock %}
{% block content %}<h1>Apply to adopt {{ animal.name }}</h1>
<p>{{ animal.breed }} · {{ animal.age_years }} yr{{ 's' if animal.age_years != 1 }} · {{ animal.gender }} · {{ animal.health_status }} · {{ animal.vaccination_status | capitalize }}</p>
<form class="form" method="post" action="{{ url_for('apply', animal_id=animal.id) }}">
""" + CSRF + """
<label>Your full name<input type="text" name="name" value="{{ user.name }}" required></label>
<label>Phone number<input type="text" name="phone" placeholder="03xx-xxxxxxx" required></label>
<label>Home address<input type="text" name="address" placeholder="House, street, area, city" required></label>
<label>Why do you want to adopt {{ animal.name }}?<textarea name="reason" rows="4" required></textarea></label>
<button class="btn" type="submit">Submit application</button>
<a class="btn btn-outline" href="{{ url_for('animal_detail', animal_id=animal.id) }}">Cancel</a></form>
{% endblock %}
""")

w("my_applications.html", """{% extends "base.html" %}{% block title %}My Applications{% endblock %}
{% block content %}<h1>My adoption applications</h1>
{% if applications %}<div class="table-wrap"><table><tr><th>Animal</th><th>Applied</th><th>Status</th><th>Actions</th></tr>
{% for ap in applications %}<tr><td><a href="{{ url_for('animal_detail', animal_id=ap.animal_id) }}">{{ ap.animal_name }}</a> ({{ ap.species }})</td>
<td>{{ ap.created_at[:10] }}</td><td><span class="badge app-{{ ap.status }}">{{ ap.status }}</span></td>
<td>{% if ap.status == 'pending' %}
<a class="btn-small" href="{{ url_for('edit_application', app_id=ap.id) }}">Edit</a>
<form class="inline-form" method="post" action="{{ url_for('cancel_application', app_id=ap.id) }}" onsubmit="return confirm('Withdraw this application?');">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Withdraw</button></form>{% endif %}
{% if ap.status == 'approved' %}<a class="btn-small" href="{{ url_for('contracts_list') }}">View contract</a>{% endif %}</td></tr>{% endfor %}</table></div>
{% else %}<div class="empty">You have not applied to adopt any animal yet. <a href="{{ url_for('browse') }}">Find a pet</a>.</div>{% endif %}
<h2>My adoption contracts</h2>
{% if contracts %}<div class="table-wrap"><table><tr><th>Contract</th><th>Animal</th><th>Status</th><th>Signed</th><th></th></tr>
{% for c in contracts %}<tr><td>#{{ c.id }}</td><td>{{ c.animal_name }}</td><td>{{ c.status }}</td><td>{{ c.signed_date or '—' }}</td>
<td><a class="btn-small" href="{{ url_for('contract_view', cid=c.id) }}">View</a>
<a class="btn-small" href="{{ url_for('contract_pdf', cid=c.id) }}">PDF</a></td></tr>{% endfor %}</table></div>
{% else %}<p class="hint">No contracts yet — contracts appear once an application is approved.</p>{% endif %}
{% endblock %}
""")

w("edit_application.html", """{% extends "base.html" %}{% block title %}Edit application{% endblock %}
{% block content %}<h1>Edit application for {{ app_row.animal_name }}</h1>
<p class="hint">You can only edit an application while it is still pending.</p>
<form class="form" method="post" action="{{ url_for('edit_application', app_id=app_row.id) }}">
""" + CSRF + """
<label>Your full name<input type="text" name="name" value="{{ app_row.applicant_name }}" required></label>
<label>Phone number<input type="text" name="phone" value="{{ app_row.phone }}" required></label>
<label>Home address<input type="text" name="address" value="{{ app_row.address }}" required></label>
<label>Why do you want to adopt {{ app_row.animal_name }}?<textarea name="reason" rows="4" required>{{ app_row.reason }}</textarea></label>
<button class="btn" type="submit">Save changes</button>
<a class="btn btn-outline" href="{{ url_for('my_applications') }}">Cancel</a></form>{% endblock %}
""")

w("staff.html", """{% extends "base.html" %}{% block title %}Our Team{% endblock %}
{% block content %}<h1>Our team</h1><p>The staff and volunteers who run the shelter.</p>
<form class="filters" method="get" action="{{ url_for('staff_list') }}">
<label>Search<input type="text" name="q" value="{{ q }}" placeholder="Name or role…"></label>
<button class="btn" type="submit">Search</button></form>
{% if staff %}<div class="grid">{% for m in staff %}<div class="card"><div class="card-body">
<h3>{{ m.name }}</h3><span class="badge staff-role">{{ m.role }}</span>
{% if m.is_volunteer %}<span class="badge volunteer">Volunteer</span>{% endif %}
<span class="badge">{{ m.status or 'active' }}</span>
<p class="meta">Shift: {{ m.shift }}</p><p class="meta">Phone: {{ m.phone }}</p>
<p class="meta">{{ m.email or '' }}</p></div></div>{% endfor %}</div>
<div class="pagination">{% if page > 1 %}<a href="{{ url_for('staff_list', q=q, page=page-1) }}">← Previous</a>{% endif %}
<span class="current">Page {{ page }} of {{ pages }}</span>
{% if page < pages %}<a href="{{ url_for('staff_list', q=q, page=page+1) }}">Next →</a>{% endif %}</div>
{% else %}<div class="empty">No team members found.</div>{% endif %}{% endblock %}
""")
print("part 1 done")
