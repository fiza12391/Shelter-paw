// NOTE — container engine is Podman on this VM, not Docker.
// Docker cannot execute containers here (runc setns + libnetwork are
// blocked: nested VM, no NET_ADMIN, no cgroup delegation). Podman +
// crun + --network host works. The Dockerfiles are unchanged and the
// images are Docker-format; on a normal machine `docker build` /
// `docker run` work as the README documents. `podman exec` does NOT
// work here (setns blocked), so seeding is done in the start command
// where needed, and the smoke test curls localhost from the agent.
// Paws & Care — Animal Shelter ERP (Fiza Naeem, SAP 70187394), port 5003.
// Declarative pipeline: checkout -> test (qa_test.py) -> Docker build ->
// smoke test (container on port 5003, curl / expecting 200) -> archive logs.
// The test container is always stopped/removed in post/always, even on failure.
//
// NOTE on the Test stage: a fresh checkout has no shelter.db (it is
// git-ignored by design — seed.py recreates it), and qa_test.py logs in
// with the demo accounts that only migrate.py creates. So the stage runs
// the documented fresh-install sequence first (seed.py && migrate.py),
// exactly as the README's "Run locally" section does. seed.py deletes any
// existing shelter.db, which is safe in a throwaway Jenkins workspace but
// must NEVER be run against the live server DB.
//
// NOTE on the Checkout URL: file:///home/hatch/workspace/projects/animal-shelter
// only resolves when Jenkins runs on this same VM/host. If Jenkins moves
// to another host, point this at the real GitHub remote instead.
pipeline {
    agent any

    environment {
        // Proxy for pip/curl on this VM (local forwarding proxy).
        HTTP_PROXY = 'http://127.0.0.1:8888'
        HTTPS_PROXY = 'http://127.0.0.1:8888'
        NO_PROXY = 'localhost,127.0.0.1'
    }

    stages {
        stage('Checkout') {
            steps {
                git url: 'file:///home/hatch/workspace/projects/animal-shelter', branch: 'main'
            }
        }
        stage('Test') {
            steps {
                sh 'python3 -m pip wheel --no-cache-dir -w vendor -r requirements.txt'
                sh '''
                    python3 -m venv .ci-venv
                    .ci-venv/bin/pip install -q -r requirements.txt
                    .ci-venv/bin/python seed.py
                    .ci-venv/bin/python migrate.py
                    .ci-venv/bin/python qa_test.py > qa-test.log 2>&1
                    status=$?
                    cat qa-test.log
                    exit $status
                '''
            }
        }
        stage('Image Build') {
            steps {
                sh 'podman build --network host -t animal-shelter:latest .'
            }
        }
        stage('Smoke Test') {
            steps {
                // Podman + --network host: the app answers on
                // http://localhost:5003/ and the smoke test is a plain
                // curl from the agent. No exec into the container.
                sh '''
                    podman rm -f animal-shelter-smoke || true
                    podman run -d --network host --name animal-shelter-smoke animal-shelter:latest
                    for i in $(seq 1 30); do
                        if curl -fs http://localhost:5003/ > /dev/null 2>&1; then
                            echo "UP after ${i}s"
                            break
                        fi
                        sleep 1
                    done
                    curl -f http://localhost:5003/ -o smoke.html || { echo "smoke test FAILED"; podman logs animal-shelter-smoke || true; exit 1; }
                    echo "Smoke test passed: HTTP 200 on /"
                '''
            }
        }
        stage('Archive') {
            steps {
                archiveArtifacts artifacts: 'qa-test.log', fingerprint: true
            }
        }
    }
    post {
        always {
            sh 'podman stop animal-shelter-smoke || true; podman rm animal-shelter-smoke || true'
        }
    }
}
