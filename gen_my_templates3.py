"""Part 3: admin/add/edit templates for MY app.py."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(BASE, "templates")
def w(name, content):
    with open(os.path.join(T, name), "w") as f:
        f.write(content)
    print("wrote", name)
CSRF = '<input type="hidden" name="csrf_token" value="{{ csrf_token }}">'

w("admin.html", """{% extends "base.html" %}{% block title %}Admin — {{ shelter_name }}{% endblock %}
{% block content %}<h1>Admin dashboard</h1>
<div class="stats">
<div class="stat"><strong>{{ counts.total or 0 }}</strong><span>animals in care</span></div>
<div class="stat"><strong>{{ counts.available or 0 }}</strong><span>available</span></div>
<div class="stat"><strong>{{ counts.adopted or 0 }}</strong><span>adopted</span></div>
<div class="stat"><strong>{{ counts.foster or 0 }}</strong><span>foster</span></div>
<div class="stat"><strong>{{ counts.medical_hold or 0 }}</strong><span>medical hold</span></div>
<div class="stat"><strong>{{ counts.pending_apps or 0 }}</strong><span>pending applications</span></div></div>
<p><a class="btn" href="{{ url_for('admin_add_animal') }}">+ Add animal</a>
<a class="btn btn-secondary" href="{{ url_for('dashboard') }}">Full dashboard</a>
<a class="btn btn-outline" href="{{ url_for('adoptions_pdf') }}">Adoption report (PDF)</a></p>
<h2>Animals</h2>
<div class="table-wrap"><table><tr><th>Code</th><th>Name</th><th>Species</th><th>Breed</th><th>Age</th><th>Kennel</th><th>Status</th><th>Actions</th></tr>
{% for a in animals %}<tr>
<td>{{ a.animal_code or '—' }}</td>
<td><a href="{{ url_for('animal_detail', animal_id=a.id) }}">{{ a.name }}</a></td>
<td>{{ a.species | capitalize }}</td><td>{{ a.breed }}</td><td>{{ a.age_years }}</td><td>{{ a.kennel_name or '—' }}</td>
<td><form class="inline-form" method="post" action="{{ url_for('admin_set_status', animal_id=a.id) }}">
""" + CSRF + """<select name="status" onchange="this.form.submit()">
{% for st in ['available','adopted','foster','medical hold'] %}<option value="{{ st }}" {% if a.status == st %}selected{% endif %}>{{ st | capitalize }}</option>{% endfor %}</select></form></td>
<td><a class="btn-small" href="{{ url_for('admin_edit_animal', animal_id=a.id) }}">Edit</a>
<a class="btn-small" href="{{ url_for('admin_add_medical', animal_id=a.id) }}">+ Medical</a>
<a class="btn-small" href="{{ url_for('medical_pdf', animal_id=a.id) }}">PDF</a>
<form class="inline-form" method="post" action="{{ url_for('admin_delete_animal', animal_id=a.id) }}" onsubmit="return confirm('Delete {{ a.name }} and all its records and applications?');">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Delete</button></form></td></tr>{% endfor %}</table></div>
<h2>Adoption applications</h2>
{% if applications %}<div class="table-wrap"><table><tr><th>Applicant</th><th>Animal</th><th>Applied on</th><th>Status</th><th>Actions</th></tr>
{% for ap in applications %}<tr>
<td>{{ ap.applicant_name }} <span class="hint">({{ ap.user_name }}, {{ ap.phone }})</span><br><span class="hint">{{ ap.address }}</span><br><span class="hint">“{{ ap.reason }}”</span></td>
<td><a href="{{ url_for('animal_detail', animal_id=ap.animal_id) }}">{{ ap.animal_name }}</a> <span class="hint">({{ ap.species | capitalize }})</span></td>
<td>{{ ap.created_at[:10] }}</td><td><span class="badge app-{{ ap.status }}">{{ ap.status }}</span></td>
<td>{% if ap.status == 'pending' %}
<form class="inline-form" method="post" action="{{ url_for('admin_approve_application', app_id=ap.id) }}">
""" + CSRF + """<button class="btn btn-small btn-secondary" type="submit">Approve</button></form>
<form class="inline-form" method="post" action="{{ url_for('admin_reject_application', app_id=ap.id) }}">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Reject</button></form>{% endif %}
{% if ap.status == 'approved' %}<a class="btn-small" href="{{ url_for('contract_create', app_id=ap.id) }}">Create contract</a>{% endif %}
<form class="inline-form" method="post" action="{{ url_for('admin_delete_application', app_id=ap.id) }}" onsubmit="return confirm('Delete this application?');">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Delete</button></form></td></tr>{% endfor %}</table></div>
{% else %}<p>No applications yet.</p>{% endif %}
<h2>Staff &amp; volunteers <a class="btn btn-small" href="{{ url_for('admin_add_staff') }}">+ Add member</a></h2>
<div class="table-wrap"><table><tr><th>Name</th><th>Role</th><th>Phone</th><th>Email</th><th>Shift</th><th>Status</th><th>Type</th><th>Actions</th></tr>
{% for m in staff %}<tr><td>{{ m.name }}</td><td>{{ m.role }}</td><td>{{ m.phone }}</td><td>{{ m.email or '—' }}</td><td>{{ m.shift }}</td><td>{{ m.status or 'active' }}</td><td>{{ 'Volunteer' if m.is_volunteer else 'Staff' }}</td>
<td><a class="btn-small" href="{{ url_for('admin_edit_staff', staff_id=m.id) }}">Edit</a>
<form class="inline-form" method="post" action="{{ url_for('admin_delete_staff', staff_id=m.id) }}" onsubmit="return confirm('Remove {{ m.name }} from the team?');">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Remove</button></form></td></tr>{% endfor %}</table></div>
{% endblock %}
""")

w("add_animal.html", """{% extends "base.html" %}{% block title %}Add Animal{% endblock %}
{% block content %}<h1>Add a new animal</h1><p class="hint">A unique animal ID (e.g. AS-2026-013) is generated automatically.</p>
<form class="form" method="post" action="{{ url_for('admin_add_animal') }}">
""" + CSRF + """
<label>Name<input type="text" name="name" required></label>
<label>Species<select name="species" required>{% for s in species_list %}<option value="{{ s }}">{{ s | capitalize }}</option>{% endfor %}</select></label>
<label>Breed<input type="text" name="breed" required></label>
<label>Age (years)<input type="number" name="age" step="0.1" min="0" required></label>
<label>Gender<select name="gender" required><option value="male">Male</option><option value="female">Female</option></select></label>
<label>Health status<input type="text" name="health_status" placeholder="e.g. Healthy" required></label>
<label>Vaccination status<select name="vaccination_status" required>{% for v in vaccination %}<option value="{{ v }}">{{ v | capitalize }}</option>{% endfor %}</select></label>
<label>Intake date<input type="date" name="intake_date" required></label>
<label>Status<select name="status" required>{% for st in statuses %}<option value="{{ st }}">{{ st | capitalize }}</option>{% endfor %}</select></label>
<label>Kennel<select name="kennel_id"><option value="">— none —</option>{% for k in kennels %}<option value="{{ k.id }}">{{ k.name }} ({{ k.area }})</option>{% endfor %}</select></label>
<label>Description<textarea name="description" rows="4" required></textarea></label>
<button class="btn" type="submit">Add animal</button>
<a class="btn btn-outline" href="{{ url_for('admin') }}">Cancel</a></form>{% endblock %}
""")

w("edit_animal.html", """{% extends "base.html" %}{% block title %}Edit {{ animal.name }}{% endblock %}
{% block content %}<h1>Edit {{ animal.name }} <span class="hint">{{ animal.animal_code or '' }}</span></h1>
<form class="form" method="post" action="{{ url_for('admin_edit_animal', animal_id=animal.id) }}">
""" + CSRF + """
<label>Name<input type="text" name="name" value="{{ animal.name }}" required></label>
<label>Species<select name="species" required>{% for s in species_list %}<option value="{{ s }}" {% if animal.species == s %}selected{% endif %}>{{ s | capitalize }}</option>{% endfor %}</select></label>
<label>Breed<input type="text" name="breed" value="{{ animal.breed }}" required></label>
<label>Age (years)<input type="number" name="age" step="0.1" min="0" value="{{ animal.age_years }}" required></label>
<label>Gender<select name="gender" required><option value="male" {% if animal.gender == 'male' %}selected{% endif %}>Male</option><option value="female" {% if animal.gender == 'female' %}selected{% endif %}>Female</option></select></label>
<label>Health status<input type="text" name="health_status" value="{{ animal.health_status }}" required></label>
<label>Vaccination status<select name="vaccination_status" required>{% for v in vaccination %}<option value="{{ v }}" {% if animal.vaccination_status == v %}selected{% endif %}>{{ v | capitalize }}</option>{% endfor %}</select></label>
<label>Intake date<input type="date" name="intake_date" value="{{ animal.intake_date }}" required></label>
<label>Status<select name="status" required>{% for st in statuses %}<option value="{{ st }}" {% if animal.status == st %}selected{% endif %}>{{ st | capitalize }}</option>{% endfor %}</select></label>
<label>Kennel<select name="kennel_id"><option value="">— none —</option>{% for k in kennels %}<option value="{{ k.id }}" {% if animal.kennel_id == k.id %}selected{% endif %}>{{ k.name }} ({{ k.area }})</option>{% endfor %}</select></label>
<label>Description<textarea name="description" rows="4" required>{{ animal.description }}</textarea></label>
<button class="btn" type="submit">Save changes</button>
<a class="btn btn-outline" href="{{ url_for('animal_detail', animal_id=animal.id) }}">Cancel</a></form>{% endblock %}
""")

w("add_medical.html", """{% extends "base.html" %}{% block title %}Add Medical Record — {{ animal.name }}{% endblock %}
{% block content %}<h1>Add medical record for {{ animal.name }}</h1><p class="hint">{{ animal.breed }} · {{ animal.health_status }}</p>
<form class="form" method="post" action="{{ url_for('admin_add_medical', animal_id=animal.id) }}">
""" + CSRF + """
<label>Date<input type="date" name="record_date" required></label>
<label>Treatment<input type="text" name="treatment" placeholder="e.g. Rabies vaccination" required></label>
<label>Vet<input type="text" name="vet" placeholder="e.g. Dr. Sana Iqbal" required></label>
<label>Linked vet (optional)<select name="vet_id"><option value="">— none —</option>{% for v in vets %}<option value="{{ v.id }}">{{ v.name }} ({{ v.specialization or '' }})</option>{% endfor %}</select></label>
<label>Notes<textarea name="notes" rows="3"></textarea></label>
<button class="btn" type="submit">Add record</button>
<a class="btn btn-outline" href="{{ url_for('animal_detail', animal_id=animal.id) }}">Cancel</a></form>{% endblock %}
""")

w("edit_medical.html", """{% extends "base.html" %}{% block title %}Edit Medical Record — {{ record.animal_name }}{% endblock %}
{% block content %}<h1>Edit medical record for {{ record.animal_name }}</h1>
<form class="form" method="post" action="{{ url_for('admin_edit_medical', record_id=record.id) }}">
""" + CSRF + """
<label>Date<input type="date" name="record_date" value="{{ record.record_date }}" required></label>
<label>Treatment<input type="text" name="treatment" value="{{ record.treatment }}" required></label>
<label>Vet<input type="text" name="vet" value="{{ record.vet }}" required></label>
<label>Notes<textarea name="notes" rows="3">{{ record.notes or '' }}</textarea></label>
<button class="btn" type="submit">Save changes</button>
<a class="btn btn-outline" href="{{ url_for('animal_detail', animal_id=record.animal_id) }}">Cancel</a></form>{% endblock %}
""")

w("add_staff.html", """{% extends "base.html" %}{% block title %}Add Team Member{% endblock %}
{% block content %}<h1>Add a team member</h1>
<form class="form" method="post" action="{{ url_for('admin_add_staff') }}">
""" + CSRF + """
<label>Full name<input type="text" name="name" required></label>
<label>Role<input type="text" name="role" placeholder="e.g. Animal Caretaker" required></label>
<label>Phone<input type="text" name="phone" placeholder="03xx-xxxxxxx" required></label>
<label>Email<input type="email" name="email"></label>
<label>Shift<select name="shift" required><option value="Morning">Morning</option><option value="Evening">Evening</option><option value="Night">Night</option></select></label>
<label>Status<select name="status"><option value="active">Active</option><option value="on leave">On leave</option><option value="inactive">Inactive</option></select></label>
<label><input type="checkbox" name="is_volunteer"> Volunteer (not paid staff)</label>
<button class="btn" type="submit">Add member</button>
<a class="btn btn-outline" href="{{ url_for('admin') }}">Cancel</a></form>{% endblock %}
""")

w("edit_staff.html", """{% extends "base.html" %}{% block title %}Edit {{ member.name }}{% endblock %}
{% block content %}<h1>Edit {{ member.name }}</h1>
<form class="form" method="post" action="{{ url_for('admin_edit_staff', staff_id=member.id) }}">
""" + CSRF + """
<label>Full name<input type="text" name="name" value="{{ member.name }}" required></label>
<label>Role<input type="text" name="role" value="{{ member.role }}" required></label>
<label>Phone<input type="text" name="phone" value="{{ member.phone }}" required></label>
<label>Email<input type="email" name="email" value="{{ member.email or '' }}"></label>
<label>Shift<select name="shift" required>{% for s in ['Morning','Evening','Night'] %}<option value="{{ s }}" {% if member.shift == s %}selected{% endif %}>{{ s }}</option>{% endfor %}</select></label>
<label>Status<select name="status">{% for s in ['active','on leave','inactive'] %}<option value="{{ s }}" {% if (member.status or 'active') == s %}selected{% endif %}>{{ s | capitalize }}</option>{% endfor %}</select></label>
<label><input type="checkbox" name="is_volunteer" {% if member.is_volunteer %}checked{% endif %}> Volunteer (not paid staff)</label>
<button class="btn" type="submit">Save changes</button>
<a class="btn btn-outline" href="{{ url_for('admin') }}">Cancel</a></form>{% endblock %}
""")
print("part 3 done")
