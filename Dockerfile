# Paws & Care — Animal Shelter ERP (Fiza Naeem, SAP 70187394)
# Port 5003. See README.md ("Run with Docker").
#
# DATABASE — READ THIS BEFORE CHANGING THE STARTUP COMMAND:
# app.py only calls init_db() under `if __name__ == "__main__"`, so under
# gunicorn the tables are NEVER auto-created: a fresh container with no
# shelter.db would serve 500s ("no such table: animals") on every route,
# because sqlite3.connect() just creates an empty file. The container
# therefore runs the app's own idempotent migrate.py first — exactly the
# pre-start step in the README's EC2 deploy section. migrate.py applies
# schema.sql (CREATE TABLE IF NOT EXISTS) and adds the demo accounts and
# module seed rows, and NEVER wipes shelter.db, so re-running it on every
# container start is safe. seed.py is deliberately NOT run here: it
# deletes shelter.db and recreates it from scratch.
#
# SECRET — no secret is baked into this image. Set SHELTER_SECRET_KEY at
# run time (see README). If it is unset, the app generates a random key
# and persists it to .secret_key inside the container (ephemeral: sessions
# reset when the container is replaced).
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt ./
# Dependencies install OFFLINE from a vendored wheelhouse (vendor/*.whl),
# built on the host with `python3 -m pip wheel -w vendor -r requirements.txt`.
# Why offline: this VM cannot give build containers a network — dockerd
# runs --bridge=none (the VM has no NET_ADMIN, so no bridge and no
# --network host), so pip inside a build cannot reach PyPI. The wheelhouse
# is built by the Jenkins Test stage (and by hand before `docker build`);
# it is git-ignored and never committed. Same packages, same versions —
# only the download step moves out of the image build.
COPY vendor/ /tmp/vendor/
RUN pip install --no-cache-dir --no-index --find-links=/tmp/vendor -r requirements.txt
COPY app.py schema.sql seed.py migrate.py README.md ./
COPY templates/ ./templates/
COPY static/ ./static/
EXPOSE 5003
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "python3 migrate.py && exec gunicorn --bind 0.0.0.0:5003 --workers 1 app:app"]
