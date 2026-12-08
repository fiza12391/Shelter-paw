"""Part 2 of template generation for MY app.py."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(BASE, "templates")
def w(name, content):
    with open(os.path.join(T, name), "w") as f:
        f.write(content)
    print("wrote", name)
CSRF = '<input type="hidden" name="csrf_token" value="{{ csrf_token }}">'

w("dashboard.html", """{% extends "base.html" %}{% block title %}Dashboard — {{ shelter_name }}{% endblock %}
{% block content %}<h1>Dashboard <span class="hint">· {{ role_label }}</span></h1>
<div class="stats">
<div class="stat"><strong>{{ counts.total or 0 }}</strong><span>animals in care</span></div>
<div class="stat"><strong>{{ counts.available or 0 }}</strong><span>available</span></div>
<div class="stat"><strong>{{ counts.adopted or 0 }}</strong><span>adopted</span></div>
<div class="stat"><strong>{{ counts.foster or 0 }}</strong><span>in foster care</span></div>
<div class="stat"><strong>{{ counts.medical_hold or 0 }}</strong><span>on medical hold</span></div>
<div class="stat"><strong>{{ counts.pending_apps or 0 }}</strong><span>pending applications</span></div>
</div>
<div class="two-col">
<div class="panel"><h2>Animals by status</h2>{{ donut_svg | safe }}</div>
<div class="panel"><h2>Medical treatments over time</h2>{{ bar_svg | safe }}
<p class="hint">Treatments per month, from live medical records.</p></div></div>
<div class="two-col">
<div class="panel"><h2>⚠ Vaccinations overdue ({{ vacc_overdue|length }})</h2>
{% if vacc_overdue %}{% for v in vacc_overdue %}<p><a href="{{ url_for('animal_detail', animal_id=v.animal_id) }}">{{ v.animal_name }}</a> — {{ v.vaccine_name }}, due {{ v.due_date }}</p>{% endfor %}
{% else %}<p class="hint">Nothing overdue. Good work.</p>{% endif %}
<h3>Due in the next 14 days ({{ vacc_due|length }})</h3>
{% for v in vacc_due %}<p><a href="{{ url_for('animal_detail', animal_id=v.animal_id) }}">{{ v.animal_name }}</a> — {{ v.vaccine_name }}, due {{ v.due_date }}</p>{% endfor %}
<p><a class="btn btn-small" href="{{ url_for('module_list', slug='vaccinations') }}">All vaccinations</a></p></div>
<div class="panel"><h2>🚨 Critical care ({{ critical|length }})</h2>
{% if critical %}{% for c in critical %}<p><a href="{{ url_for('animal_detail', animal_id=c.animal_id) }}">{{ c.animal_name }}</a> — <strong>{{ c.severity }}</strong>: {{ c.description }} ({{ c.status }})</p>{% endfor %}
{% else %}<p class="hint">No open critical cases.</p>{% endif %}
<p><a class="btn btn-small" href="{{ url_for('module_list', slug='critical') }}">Critical care board</a></p>
<h3>Low stock ({{ low_stock|length }})</h3>
{% for i in low_stock %}<p>{{ i.name }} — {{ i.quantity }} {{ i.unit }} left (threshold {{ i.low_threshold }})</p>{% endfor %}
{% if not low_stock %}<p class="hint">No low-stock items.</p>{% endif %}</div></div>
<div class="two-col">
<div class="panel"><h2>Upcoming vet appointments</h2>
{% if appts %}{% for a in appts %}<p>{{ a.appt_date }} {{ a.appt_time }} — <a href="{{ url_for('animal_detail', animal_id=a.animal_id) }}">{{ a.animal_name }}</a> with {{ a.vet_name or '—' }}: {{ a.reason }}</p>{% endfor %}
{% else %}<p class="hint">No upcoming appointments.</p>{% endif %}</div>
<div class="panel"><h2>Finances</h2>
<p>Donations received: <strong>PKR {{ totals.donations | int }}</strong></p>
<p>Ledger income: <strong>PKR {{ totals.income | int }}</strong> · Ledger expenses: <strong>PKR {{ totals.expense | int }}</strong></p>
<p>Net: <strong>PKR {{ (totals.income - totals.expense) | int }}</strong></p>
<p><a class="btn btn-small" href="{{ url_for('module_list', slug='donations') }}">Donations</a>
<a class="btn btn-small" href="{{ url_for('module_list', slug='finances') }}">Ledger</a></p></div></div>
<div class="panel"><h2>Shelter capacity</h2>
{% for k in kennels %}<p>{{ k.name }} ({{ k.area }}) — {{ k.occupied }}/{{ k.capacity }} occupied</p>
<div class="cap-bar"><i class="{{ 'full' if k.capacity and k.occupied >= k.capacity else '' }}" style="width:{{ (100*k.occupied/k.capacity)|int if k.capacity else 0 }}%"></i></div>{% endfor %}</div>
{% if my_apps %}<div class="panel"><h2>My applications</h2>
{% for a in my_apps %}<p>{{ a.animal_name }} — <span class="badge app-{{ a.status }}">{{ a.status }}</span> ({{ a.created_at[:10] }})</p>{% endfor %}</div>{% endif %}
<div class="panel"><h2>Recent activity</h2>
{% if feed %}{% for f in feed %}<p class="hint">{{ f.created_at }} — <strong>{{ f.user_name or 'System' }}</strong>: {{ f.action }} {{ f.details or '' }}</p>{% endfor %}
{% else %}<p class="hint">No activity yet.</p>{% endif %}</div>
{% endblock %}
""")

w("search.html", """{% extends "base.html" %}{% block title %}Search{% endblock %}
{% block content %}<h1>Search results{% if q %} for “{{ q }}”{% endif %}</h1>
{% if not q %}<p class="hint">Type a name, breed, person or donor above to search animals, people and donations.</p>{% endif %}
<h2>Animals ({{ animals|length }})</h2>
{% if animals %}<div class="grid">{% for animal in animals %}{% include "animal_card.html" %}{% endfor %}</div>{% else %}<p class="hint">No animals matched.</p>{% endif %}
<h2>People ({{ users|length }})</h2>
{% if users %}<div class="table-wrap"><table><tr><th>Name</th><th>Email</th><th>Role</th></tr>
{% for u in users %}<tr><td>{{ u.name }}</td><td>{{ u.email }}</td><td>{{ u.role }}</td></tr>{% endfor %}</table></div>{% endif %}
<h2>Donations ({{ donations|length }})</h2>
{% if donations %}<div class="table-wrap"><table><tr><th>Donor</th><th>Amount</th><th>Date</th><th>Notes</th></tr>
{% for d in donations %}<tr><td>{{ d.donor_name }}</td><td>PKR {{ d.amount }}</td><td>{{ d.donation_date }}</td><td>{{ d.notes or '—' }}</td></tr>{% endfor %}</table></div>{% endif %}
{% endblock %}
""")

w("notifications.html", """{% extends "base.html" %}{% block title %}Notifications{% endblock %}
{% block content %}<h1>Notifications</h1>
<form class="inline-form" method="post" action="{{ url_for('notif_read_all') }}">
""" + CSRF + """<button class="btn btn-small" type="submit">Mark all as read</button></form>
{% if rows %}<div class="table-wrap"><table><tr><th>Title</th><th>Message</th><th>When</th><th>Status</th><th></th></tr>
{% for n in rows %}<tr><td><strong>{{ n.title }}</strong></td><td>{{ n.message }}</td><td>{{ n.created_at }}</td>
<td>{{ 'Read' if n.is_read else 'Unread' }}</td>
<td>{% if n.link %}<a class="btn-small" href="{{ n.link }}">Open</a>{% endif %}
{% if not n.is_read %}<form class="inline-form" method="post" action="{{ url_for('notif_read', nid=n.id) }}">
""" + CSRF + """<button class="btn btn-small" type="submit">Mark read</button></form>{% endif %}</td></tr>{% endfor %}</table></div>
{% else %}<div class="empty">No notifications yet.</div>{% endif %}{% endblock %}
""")

w("profile.html", """{% extends "base.html" %}{% block title %}My Profile{% endblock %}
{% block content %}<h1>My profile</h1>
<div class="panel"><p><strong>Name:</strong> {{ user.name }}</p><p><strong>Email:</strong> {{ user.email }}</p>
<p><strong>Role:</strong> {{ role_label }}</p><p><strong>Member since:</strong> {{ user.created_at or '—' }}</p></div>
<form class="form" method="post" action="{{ url_for('profile') }}">
""" + CSRF + """
<label>Full name<input type="text" name="name" value="{{ user.name }}" required></label>
<label>Phone<input type="text" name="phone" value="{{ user.phone or '' }}"></label>
<label>New password (leave blank to keep current)<input type="password" name="new_password" minlength="6"></label>
<button class="btn" type="submit">Save changes</button></form>{% endblock %}
""")

w("activity.html", """{% extends "base.html" %}{% block title %}Activity Feed{% endblock %}
{% block content %}<h1>Activity feed</h1>
{% if rows %}<div class="table-wrap"><table><tr><th>When</th><th>Who</th><th>Action</th><th>Details</th></tr>
{% for r in rows %}<tr><td>{{ r.created_at }}</td><td>{{ r.user_name or 'System' }}</td><td>{{ r.action }}</td><td>{{ r.details or '—' }}</td></tr>{% endfor %}</table></div>
<div class="pagination">{% if page > 1 %}<a href="{{ url_for('activity_feed', page=page-1) }}">← Previous</a>{% endif %}
<span class="current">Page {{ page }} of {{ pages }}</span>
{% if page < pages %}<a href="{{ url_for('activity_feed', page=page+1) }}">Next →</a>{% endif %}</div>
{% else %}<div class="empty">No activity recorded yet.</div>{% endif %}{% endblock %}
""")

w("module_list.html", """{% extends "base.html" %}{% block title %}{{ mod.title }}{% endblock %}
{% block content %}<h1>{{ mod.title }}</h1>
{% if slug == 'donations' %}<div class="stats"><div class="stat"><strong>PKR {{ donation_total | int }}</strong><span>total donations</span></div></div>
<div class="panel"><h2>Donor history</h2>{% for d in donor_totals %}<p>{{ d.name }} — PKR {{ d.total | int }} across {{ d.n }} donation{{ 's' if d.n != 1 }}</p>{% endfor %}</div>{% endif %}
{% if slug == 'finances' %}<div class="stats">
<div class="stat"><strong>PKR {{ fin_total.income | int }}</strong><span>total income</span></div>
<div class="stat"><strong>PKR {{ fin_total.expense | int }}</strong><span>total expenses</span></div>
<div class="stat"><strong>PKR {{ (fin_total.income - fin_total.expense) | int }}</strong><span>net</span></div></div>{% endif %}
<form class="filters" method="get" action="{{ url_for('module_list', slug=slug) }}">
<label>Search<input type="text" name="q" value="{{ q }}" placeholder="Search…"></label>
<label>Sort by<select name="sort">{% for c in mod.list %}<option value="{{ c }}" {% if sort==c %}selected{% endif %}>{{ c.replace('_',' ') | capitalize }}</option>{% endfor %}
<option value="id" {% if sort=='id' %}selected{% endif %}>Newest first</option></select></label>
<label>Direction<select name="dir"><option value="asc" {% if direction=='asc' %}selected{% endif %}>Ascending</option>
<option value="desc" {% if direction=='desc' %}selected{% endif %}>Descending</option></select></label>
<button class="btn" type="submit">Apply</button>
{% if slug == 'vaccinations' %}<a class="btn btn-outline" href="{{ url_for('module_list', slug=slug, filter='due') }}">Due soon</a>
<a class="btn btn-outline" href="{{ url_for('module_list', slug=slug, filter='overdue') }}">Overdue</a>{% endif %}
{% if slug == 'inventory' %}<a class="btn btn-outline" href="{{ url_for('module_list', slug=slug, filter='low') }}">Low stock only</a>{% endif %}
{% if slug == 'critical' %}<a class="btn btn-outline" href="{{ url_for('module_list', slug=slug, filter='open') }}">Open cases</a>{% endif %}
</form>
{% if can_edit %}<p><a class="btn" href="{{ url_for('module_add', slug=slug) }}">+ Add record</a></p>{% endif %}
{% if rows %}<p class="hint">{{ total }} record{{ 's' if total != 1 }}.</p>
<div class="table-wrap"><table><tr>{% for c in mod.list %}<th>{{ c.replace('_',' ') | capitalize }}</th>{% endfor %}{% if can_edit %}<th>Actions</th>{% endif %}</tr>
{% for r in rows %}<tr>
{% for c in mod.list %}<td>
{% if c == 'animal_name' and r['animal_id'] is defined %}<a href="{{ url_for('animal_detail', animal_id=r['animal_id']) }}">{{ r[c] }}</a>
{% elif c == 'quantity' and slug == 'inventory' %}{{ r[c] }} {% if r[c] <= r['low_threshold'] %}<span class="badge low">LOW</span>{% endif %}
{% elif c == 'status' %}<span class="badge {{ r[c] }}">{{ r[c] }}</span>
{% elif c == 'severity' %}<span class="badge {{ r[c] }}">{{ r[c] }}</span>
{% elif c == 'amount' %}PKR {{ r[c] | int }}
{% elif c == 'active' %}{{ 'Yes' if r[c] else 'No' }}
{% else %}{{ r[c] if r[c] is not none else '—' }}{% endif %}</td>{% endfor %}
{% if can_edit %}<td>
<a class="btn-small" href="{{ url_for('module_edit', slug=slug, rid=r.id) }}">Edit</a>
{% if slug == 'vaccinations' and r.status == 'scheduled' %}
<form class="inline-form" method="post" action="{{ url_for('vacc_mark', slug=slug, rid=r.id) }}">
""" + CSRF + """<button class="btn btn-small btn-secondary" type="submit">Mark given</button></form>{% endif %}
<form class="inline-form" method="post" action="{{ url_for('module_delete', slug=slug, rid=r.id) }}" onsubmit="return confirm('Delete this record?');">
""" + CSRF + """<button class="btn btn-small btn-danger" type="submit">Delete</button></form></td>{% endif %}</tr>
{% if slug == 'lost-found' and hints %}{% set h = hints[loop.index0] %}{% if h %}<tr><td colspan="{{ mod.list|length + 1 }}">
<strong>Matching hints:</strong> {% for m in h %}#{{ m.id }} {{ m.report_type }} {{ m.species }} ({{ m.breed or '?' }}) at {{ m.location }} — {{ m.reporter_name }} {{ m.reporter_phone or '' }}. {% endfor %}
</td></tr>{% endif %}{% endif %}
{% endfor %}</table></div>
<div class="pagination">{% if page > 1 %}<a href="{{ url_for('module_list', slug=slug, q=q, sort=sort, dir=direction, page=page-1) }}">← Previous</a>{% endif %}
<span class="current">Page {{ page }} of {{ pages }}</span>
{% if page < pages %}<a href="{{ url_for('module_list', slug=slug, q=q, sort=sort, dir=direction, page=page+1) }}">Next →</a>{% endif %}</div>
{% else %}<div class="empty">No records yet. {% if can_edit %}<a href="{{ url_for('module_add', slug=slug) }}">Add the first one</a>.{% endif %}</div>{% endif %}
{% endblock %}
""")

w("module_form.html", """{% extends "base.html" %}{% block title %}{{ 'Edit' if row else 'Add' }} — {{ mod.title }}{% endblock %}
{% block content %}<h1>{{ 'Edit' if row else 'Add' }} — {{ mod.title }}</h1>
<form class="form" method="post" action="{{ url_for('module_edit', slug=slug, rid=row.id) if row else url_for('module_add', slug=slug) }}">
""" + CSRF + """
{% for name, label, ftype, req, opts in mod.fields %}
<label>{{ label }}{% if req %} *{% endif %}
{% if ftype == 'textarea' %}<textarea name="{{ name }}" rows="3" {% if req %}required{% endif %}>{{ row[name] if row else '' }}</textarea>
{% elif ftype == 'select' %}<select name="{{ name }}" {% if req %}required{% endif %}>
{% for val, lab in opts %}<option value="{{ val }}" {% if row and (row[name]|string) == (val|string) %}selected{% endif %}>{{ lab }}</option>{% endfor %}</select>
{% elif ftype in ['animal','vet','donor','family'] %}<select name="{{ name }}" {% if req %}required{% endif %}>
<option value="">— choose —</option>
{% for oid, oname in options[ftype] %}<option value="{{ oid }}" {% if row and row[name] == oid %}selected{% endif %}>{{ oname }}</option>{% endfor %}</select>
{% elif ftype == 'number' %}<input type="number" step="any" min="0" name="{{ name }}" value="{{ row[name] if row is not none and row[name] is not none else '' }}" {% if req %}required{% endif %}>
{% elif ftype == 'date' %}<input type="date" name="{{ name }}" value="{{ row[name] if row else '' }}" {% if req %}required{% endif %}>
{% elif ftype == 'time' %}<input type="time" name="{{ name }}" value="{{ row[name] if row else '' }}" {% if req %}required{% endif %}>
{% else %}<input type="text" name="{{ name }}" value="{{ row[name] if row else '' }}" {% if req %}required{% endif %}>{% endif %}
</label>{% endfor %}
<button class="btn" type="submit">{{ 'Save changes' if row else 'Add record' }}</button>
<a class="btn btn-outline" href="{{ url_for('module_list', slug=slug) }}">Cancel</a></form>{% endblock %}
""")

w("contracts.html", """{% extends "base.html" %}{% block title %}Adoption Contracts{% endblock %}
{% block content %}<h1>Adoption contracts</h1>
<p class="hint">Contracts are created from approved applications (Admin Panel → application → approve, then create the contract).</p>
{% if rows %}<div class="table-wrap"><table><tr><th>Contract</th><th>Animal</th><th>Adopter</th><th>Status</th><th>Signed</th><th></th></tr>
{% for c in rows %}<tr><td>#{{ c.id }}</td><td>{{ c.animal_name }}</td><td>{{ c.adopter_name }}</td><td><span class="badge {{ c.status }}">{{ c.status }}</span></td><td>{{ c.signed_date or '—' }}</td>
<td><a class="btn-small" href="{{ url_for('contract_view', cid=c.id) }}">View</a>
<a class="btn-small" href="{{ url_for('contract_pdf', cid=c.id) }}">PDF</a></td></tr>{% endfor %}</table></div>
{% else %}<div class="empty">No contracts yet.</div>{% endif %}{% endblock %}
""")

w("contract_form.html", """{% extends "base.html" %}{% block title %}Create Adoption Contract{% endblock %}
{% block content %}<h1>Create adoption contract</h1>
<p><strong>Animal:</strong> {{ app_row.animal_name }} ({{ app_row.species }}, {{ app_row.breed }})</p>
<p><strong>Adopter:</strong> {{ app_row.adopter_name }} — {{ app_row.adopter_email }} · {{ app_row.phone }}</p>
<p><strong>Adoption fee:</strong> PKR {{ fee }}</p>
<form class="form" method="post" action="{{ url_for('contract_create', app_id=app_row.id) }}">
""" + CSRF + """
<label>Contract terms<textarea name="terms" rows="8" required>{{ terms }}</textarea></label>
<label>Signed date<input type="date" name="signed_date"></label>
<button class="btn" type="submit">Create &amp; sign contract</button>
<a class="btn btn-outline" href="{{ url_for('admin') }}">Cancel</a></form>{% endblock %}
""")

w("contract.html", """{% extends "base.html" %}{% block title %}Adoption Contract #{{ c.id }}{% endblock %}
{% block content %}<div class="panel"><h1>Adoption Contract #{{ c.id }}</h1>
<p><strong>Status:</strong> <span class="badge {{ c.status }}">{{ c.status }}</span> · <strong>Signed:</strong> {{ c.signed_date or '—' }}</p>
<p><strong>Animal:</strong> {{ c.animal_name }} ({{ c.animal_code or '' }}) — {{ c.species }}, {{ c.breed }}</p>
<p><strong>Adopter:</strong> {{ c.adopter_name }} ({{ c.adopter_email }})</p>
<p><strong>Address:</strong> {{ c.address }}</p><p><strong>Phone:</strong> {{ c.phone }}</p>
<h2>Terms</h2><p>{{ c.terms }}</p>
<p class="hint">Adopter signature: ______________________ &nbsp;&nbsp; Shelter representative: ______________________</p>
<p><a class="btn" href="{{ url_for('contract_pdf', cid=c.id) }}">Download PDF</a>
<button class="btn btn-outline" onclick="window.print()">Print</button></p></div>{% endblock %}
""")

w("analytics.html", """{% extends "base.html" %}{% block title %}Health Analytics{% endblock %}
{% block content %}<h1>Health analytics</h1><p class="hint">All charts are rendered on the server from live database data — no external chart service.</p>
<div class="panel"><h2>Animals by health status</h2>{{ health_svg | safe }}
{% for h in health %}<p>{{ h.health_status }}: <strong>{{ h.c }}</strong></p>{% endfor %}</div>
<div class="panel"><h2>Animals by species</h2>{{ species_svg | safe }}</div>
<div class="panel"><h2>Treatments over time</h2>{{ monthly_svg | safe }}
{% for m in monthly %}<p>{{ m.m }}: <strong>{{ m.c }}</strong> treatments</p>{% endfor %}</div>
<div class="two-col">
<div class="panel"><h2>Vaccinations due soon</h2>{% for v in due %}<p>{{ v.animal_name }} — {{ v.vaccine_name }}, due {{ v.due_date }}</p>{% else %}<p class="hint">None due in the next 14 days.</p>{% endfor %}</div>
<div class="panel"><h2>Vaccinations overdue</h2>{% for v in over %}<p>{{ v.animal_name }} — {{ v.vaccine_name }}, due {{ v.due_date }}</p>{% else %}<p class="hint">Nothing overdue.</p>{% endfor %}</div></div>
{% endblock %}
""")

w("capacity.html", """{% extends "base.html" %}{% block title %}Shelter Capacity{% endblock %}
{% block content %}<h1>Shelter capacity</h1>
<div class="stats"><div class="stat"><strong>{{ total_occ }}/{{ total_cap }}</strong><span>animals housed / total capacity</span></div>
<div class="stat"><strong>{{ total_cap - total_occ }}</strong><span>free places</span></div></div>
{% for k in rows %}<div class="panel"><h2>{{ k.name }}</h2><p>{{ k.area }} — {{ k.occupied }} of {{ k.capacity }} occupied ({{ (100*k.occupied/k.capacity)|int if k.capacity else 0 }}%)</p>
<div class="cap-bar"><i class="{{ 'full' if k.capacity and k.occupied >= k.capacity else '' }}" style="width:{{ (100*k.occupied/k.capacity)|int if k.capacity else 0 }}%"></i></div>
{% if k.capacity and k.occupied >= k.capacity %}<p class="flash error">This area is full.</p>{% endif %}</div>{% endfor %}
<p><a class="btn" href="{{ url_for('module_list', slug='kennels') }}">Manage kennels</a></p>{% endblock %}
""")

w("settings.html", """{% extends "base.html" %}{% block title %}System Settings{% endblock %}
{% block content %}<h1>System configuration</h1>
<form class="form" method="post" action="{{ url_for('settings_page') }}">
""" + CSRF + """
<label>Shelter name<input type="text" name="shelter_name" value="{{ settings.shelter_name or '' }}"></label>
<label>Phone<input type="text" name="shelter_phone" value="{{ settings.shelter_phone or '' }}"></label>
<label>Email<input type="email" name="shelter_email" value="{{ settings.shelter_email or '' }}"></label>
<label>Address<input type="text" name="shelter_address" value="{{ settings.shelter_address or '' }}"></label>
<label>Adoption fee (PKR)<input type="number" step="any" min="0" name="adoption_fee" value="{{ settings.adoption_fee or '' }}"></label>
<label>Currency<input type="text" name="currency" value="{{ settings.currency or 'PKR' }}"></label>
<button class="btn" type="submit">Save settings</button></form>{% endblock %}
""")

w("audit.html", """{% extends "base.html" %}{% block title %}Audit Log{% endblock %}
{% block content %}<h1>Audit log</h1><p class="hint">Every important change, with who did it and when. {{ total }} entries.</p>
{% if rows %}<div class="table-wrap"><table><tr><th>When</th><th>Who</th><th>Action</th><th>Entity</th><th>Details</th></tr>
{% for r in rows %}<tr><td>{{ r.created_at }}</td><td>{{ r.user_name or '—' }}</td><td>{{ r.action }}</td><td>{{ r.entity or '—' }} #{{ r.entity_id or '' }}</td><td>{{ r.details or '—' }}</td></tr>{% endfor %}</table></div>
<div class="pagination">{% if page > 1 %}<a href="{{ url_for('audit_log', page=page-1) }}">← Previous</a>{% endif %}
<span class="current">Page {{ page }} of {{ pages }}</span>
{% if page < pages %}<a href="{{ url_for('audit_log', page=page+1) }}">Next →</a>{% endif %}</div>
{% else %}<div class="empty">No audit entries yet.</div>{% endif %}{% endblock %}
""")

w("users.html", """{% extends "base.html" %}{% block title %}Users &amp; Roles{% endblock %}
{% block content %}<h1>Users &amp; roles</h1>
<form class="filters" method="get" action="{{ url_for('users_list') }}">
<label>Search<input type="text" name="q" value="{{ q }}" placeholder="Name or email…"></label>
<button class="btn" type="submit">Search</button></form>
{% if rows %}<div class="table-wrap"><table><tr><th>Name</th><th>Email</th><th>Role</th><th>Change role</th></tr>
{% for u in rows %}<tr><td>{{ u.name }}</td><td>{{ u.email }}</td><td>{{ labels[u.role] if u.role in labels else u.role }}</td>
<td><form class="inline-form" method="post" action="{{ url_for('user_set_role', uid=u.id) }}">
""" + CSRF + """<select name="role">{% for r in roles %}<option value="{{ r }}" {% if u.role == r %}selected{% endif %}>{{ labels[r] }}</option>{% endfor %}</select>
<button class="btn btn-small" type="submit">Set role</button></form></td></tr>{% endfor %}</table></div>
<div class="pagination">{% if page > 1 %}<a href="{{ url_for('users_list', q=q, page=page-1) }}">← Previous</a>{% endif %}
<span class="current">Page {{ page }} of {{ pages }}</span>
{% if page < pages %}<a href="{{ url_for('users_list', q=q, page=page+1) }}">Next →</a>{% endif %}</div>
{% else %}<div class="empty">No users found.</div>{% endif %}{% endblock %}
""")
print("part 2 done")
