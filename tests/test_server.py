"""Acceptance test against the shipped WSGI server, with no access to the user's database."""

import json
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.cookiejar import CookieJar
from pathlib import Path
from threading import Barrier
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

from run import existing_desk

ROOT = Path(__file__).resolve().parents[1]
HOST = "127.0.0.1"


@contextmanager
def local_server(data_dir, port):
    env = dict(os.environ, LICENSEDESK_DATA=str(data_dir), LICENSEDESK_HTTPS="0")
    env.pop("LICENSEDESK_SECRET", None)
    env.pop("DJANGO_SETTINGS_MODULE", None)
    with subprocess.Popen(
        [sys.executable, "run.py", "--port", str(port)],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
    ) as process:
        try:
            end = time.monotonic() + 25
            while not existing_desk(HOST, port):
                if process.poll() is not None or time.monotonic() >= end:
                    raise AssertionError("LicenseDesk did not start")
                time.sleep(0.05)
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()


class Browser:
    def __init__(self, port, name):
        self.base = f"http://{HOST}:{port}"
        self.cookies = CookieJar()
        self.http = build_opener(ProxyHandler({}), HTTPCookieProcessor(self.cookies))
        self.get("/login/")
        self.post(f"/login/demo/{name}/")

    def get(self, path):
        with self.http.open(self.base + path, timeout=10) as response:
            return response.read().decode()

    def post(self, path):
        csrf = next(c.value for c in self.cookies if c.name == "ld_csrf")
        req = Request(self.base + path, data=b"", headers={"X-CSRFToken": csrf})
        with self.http.open(req, timeout=10) as response:
            return urlsplit(response.url).path


def test_last_seat_race_and_queue_survive_server_restart(tmp_path):
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        port = sock.getsockname()[1]
    with local_server(tmp_path, port):
        clients = [Browser(port, code) for code in ("lin", "chen", "zhou")]
        barrier = Barrier(len(clients))

        def acquire(client):
            barrier.wait(timeout=5)
            return client.post("/resources/5/acquire/")

        with ThreadPoolExecutor(max_workers=len(clients)) as pool:
            results = list(pool.map(acquire, clients))
        assert results.count("/") == 2
        winner = next(i for i, url in enumerate(results) if url.startswith("/read/"))
        seat_pk = int(results[winner].split("/")[2])
        holder = clients[winner]
        queue, other = [c for c in clients if c is not holder]
        queue.post("/resources/5/wait/")
        assert "第 1 位" in queue.get("/seats/?tab=waiting")

    # The second process reuses the database and signing key, retaining all three sessions.
    with local_server(tmp_path, port):
        api = "/api/resources/5/availability/"
        stats = json.loads(holder.get(api))
        assert (stats["active"], stats["remaining"], stats["waiting"]) == (1, 0, 1)
        assert holder.post(f"/seats/{seat_pk}/release/") == "/seats/"
        stats = json.loads(other.get(api))
        assert (stats["active"], stats["remaining"], stats["reserved"]) == (0, 0, 1)
        assert other.post("/resources/5/acquire/") == "/"
        assert "为你保留" in queue.get("/notifications/")
        assert queue.post("/resources/5/acquire/").startswith("/read/")
        assert json.loads(other.get(api))["active"] == 1
