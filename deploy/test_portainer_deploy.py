"""portainer-deploy.sh against a fake Portainer that behaves like the real one.

The fake copies what matters from Portainer 2.45 (api/http/handler/stacks/stack_update.go): an update
validates the stack file's required variables before touching containers, and an update of a stack in
the error state runs `compose down` first, even if the deploy then fails.

Run: python3 deploy/test_portainer_deploy.py
"""

import json
import os
import re
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "portainer-deploy.sh")
OLD = "old-sha"
NEW = "new-sha"
OLD_FILE = "services:\n  api:\n    image: api:${IMAGE_TAG:?tag}\n    password: ${SECRET:?set it}\n"
NEW_FILE = OLD_FILE + "    google: ${GOOGLE_ID:?set it}\n"
STARTING_ENV = {"IMAGE_TAG": OLD, "SECRET": "s3cret"}
ACTIVE, FAILED = 1, 4


class FakePortainer:
    """The stack's state, and which image tags fail or never get healthy."""

    def __init__(self, env=None):
        self.env = dict(STARTING_ENV if env is None else env)
        self.file = OLD_FILE
        self.status = ACTIVE
        self.message = ""
        self.containers_tag = OLD  # None once the containers are gone
        self.pull_fail_tags = set()  # fails before any container is replaced
        self.up_fail_tags = set()  # fails after replacing them
        self.unhealthy_tags = set()
        self.updates = []

    def update(self, payload):
        self.updates.append(payload)
        if self.status == FAILED:
            self.containers_tag = None  # Portainer's undeploy before redeploying
        self.env = {item["name"]: item["value"] for item in payload["env"]}
        self.file = payload["stackFileContent"]
        missing = [
            name
            for name in re.findall(r"\$\{(\w+):\?", self.file)
            if not self.env.get(name)
        ]
        tag = self.env["IMAGE_TAG"]
        if missing or tag in self.pull_fail_tags:
            self.status, self.message = FAILED, f"stack config file is invalid: {missing}"
            return
        self.containers_tag = tag
        if tag in self.up_fail_tags:
            self.unhealthy_tags.add(tag)
            self.status, self.message = FAILED, "compose up operation failed"
            return
        self.status, self.message = ACTIVE, ""

    def containers(self):
        if self.containers_tag is None:
            return []
        status = "Up (unhealthy)" if self.containers_tag in self.unhealthy_tags else "Up (healthy)"
        return [
            {
                "Labels": {
                    "com.docker.compose.project": "expenses",
                    "com.docker.compose.service": service,
                },
                "Status": status,
                "Image": image,
            }
            for service, image in (
                ("postgres", "postgres:18"),
                ("api", f"api:{self.containers_tag}"),
                ("web", f"web:{self.containers_tag}"),
            )
        ]

    def healthy(self):
        return self.containers_tag is not None and self.containers_tag not in self.unhealthy_tags


def _handler(portainer):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def _reply(self, code, body):
            data = json.dumps(body, separators=(",", ":")).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):  # pylint: disable=invalid-name
            path = self.path.split("?")[0]
            if path == "/api/stacks/1":
                env = [{"name": k, "value": v} for k, v in portainer.env.items()]
                status = [{"Status": portainer.status, "Message": portainer.message}]
                self._reply(200, {"Env": env, "DeploymentStatus": status})
            elif path == "/api/stacks/1/file":
                self._reply(200, {"StackFileContent": portainer.file})
            elif path == "/api/endpoints/1/docker/containers/json":
                self._reply(200, portainer.containers())
            elif path == "/health" and portainer.healthy():
                self._reply(200, {"status": "running", "database": "up"})
            else:
                self._reply(503, {})

        def do_PUT(self):  # pylint: disable=invalid-name
            length = int(self.headers["Content-Length"])
            portainer.update(json.loads(self.rfile.read(length)))
            self._reply(200, {})

    return Handler


class DeployTest(unittest.TestCase):
    def _deploy(self, portainer, stack_file=NEW_FILE):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(portainer))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_address[1]}"
        with tempfile.NamedTemporaryFile("w", suffix=".yaml") as compose:
            compose.write(stack_file)
            compose.flush()
            env = {
                **os.environ,
                "PORTAINER_URL": url,
                "PORTAINER_API_KEY": "key",
                "PORTAINER_STACK_ID": "1",
                "PORTAINER_ENDPOINT_ID": "1",
                "APP_HEALTH_URL": f"{url}/health",
                "COMPOSE_FILE": compose.name,
                "POLL_SECONDS": "0",
            }
            return subprocess.run(
                [SCRIPT, NEW], env=env, capture_output=True, text=True, timeout=60, check=False
            )

    def test_a_new_merge_cancels_the_pipeline_but_never_a_deploy_under_way(self):
        """Only GitHub can run this for real, so this guards the settings it relies on."""
        workflows = os.path.join(os.path.dirname(SCRIPT), "..", ".github", "workflows")
        with open(os.path.join(workflows, "deploy.yml"), encoding="utf-8") as file:
            deploy = file.read()
        with open(os.path.join(workflows, "redeploy.yml"), encoding="utf-8") as file:
            redeploy = file.read()
        pipeline, job = deploy.split("\n  deploy:\n")
        self.assertIn("cancel-in-progress: true", pipeline)
        self.assertNotIn("cancel-in-progress: false", pipeline)
        # Without always() on the job, GitHub cancels it, whatever its steps say.
        self.assertIn("if: >-\n      ${{ always() && needs.test.result == 'success'", job)
        self.assertIn("needs.images.result == 'success'", job)
        self.assertIn("needs.smoke.result == 'success'", job)
        self.assertIn("if: ${{ always() && steps.checkout.outcome == 'success' }}", job)
        for text in (job, redeploy):
            self.assertIn("group: prod-deploy\n      cancel-in-progress: false", text)
        self.assertNotIn("cancel-in-progress: true", job + redeploy)

    def test_the_deploy_scripts_are_executable(self):
        """CI runs them directly. On a checkout this reads the mode stored in git."""
        for name in ("portainer-deploy.sh", "smoke-test.sh"):
            path = os.path.join(os.path.dirname(SCRIPT), name)
            self.assertTrue(os.access(path, os.X_OK), f"{name} isn't executable")

    def test_a_healthy_deploy_goes_live(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(portainer.containers_tag, NEW)
        self.assertEqual(portainer.file, NEW_FILE)
        self.assertEqual(portainer.env["SECRET"], "s3cret")

    def test_a_missing_variable_changes_nothing(self):
        """The 2026-11-01 outage: GOOGLE_CLIENT_ID wasn't set in Portainer."""
        portainer = FakePortainer()
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertIn("GOOGLE_ID", result.stdout)
        self.assertEqual(portainer.updates, [])
        self.assertEqual(portainer.containers_tag, OLD)
        self.assertEqual(portainer.status, ACTIVE)

    def test_an_empty_variable_counts_as_missing(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": ""})
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(portainer.updates, [])

    def test_a_failure_before_replacing_leaves_the_running_version_alone(self):
        """The image can't be pulled: a restore would only make Portainer run compose down."""
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        portainer.pull_fail_tags = {NEW}
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(portainer.containers_tag, OLD)
        self.assertEqual(len(portainer.updates), 1)
        self.assertIn("still running and healthy", result.stdout)

    def test_the_next_deploy_after_a_failed_pull_goes_live(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        portainer.pull_fail_tags = {NEW}
        self._deploy(portainer)
        portainer.pull_fail_tags = set()
        portainer.env["IMAGE_TAG"] = OLD
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(portainer.containers_tag, NEW)
        self.assertIn("stop the containers before deploying", result.stdout)

    def test_a_failure_after_replacing_restores_the_previous_tag_and_file(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        portainer.up_fail_tags = {NEW}
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(portainer.containers_tag, OLD)
        self.assertEqual(portainer.env["IMAGE_TAG"], OLD)
        self.assertEqual(portainer.file, OLD_FILE)
        self.assertEqual(portainer.status, ACTIVE)
        self.assertIn("is live and healthy", result.stdout)

    def test_unhealthy_containers_restore_the_previous_version(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        portainer.unhealthy_tags = {NEW}
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(portainer.containers_tag, OLD)
        self.assertIn("restored", result.stdout)

    def test_a_failed_restore_is_reported_as_a_possible_outage(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        portainer.up_fail_tags = {NEW, OLD}
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertIn("the site may be down", result.stdout)
        self.assertNotIn("is live and healthy", result.stdout)

    def test_a_restore_that_never_gets_healthy_is_not_called_restored(self):
        portainer = FakePortainer({**STARTING_ENV, "GOOGLE_ID": "id"})
        portainer.unhealthy_tags = {NEW, OLD}
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertIn("the site may be down", result.stdout)
        self.assertNotIn("is live and healthy", result.stdout)

    def test_a_first_deploy_has_nothing_to_restore(self):
        portainer = FakePortainer({"SECRET": "s3cret", "GOOGLE_ID": "id"})
        portainer.up_fail_tags = {NEW}
        result = self._deploy(portainer)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Nothing older to restore", result.stdout)
        self.assertEqual(len(portainer.updates), 1)


if __name__ == "__main__":
    unittest.main()
