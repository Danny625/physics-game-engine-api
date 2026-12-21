import json
import os
from http.client import HTTPException
from dataclasses import dataclass, field
from threading import Thread
from queue import SimpleQueue
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlparse


@dataclass(frozen=True)
class Run:
    mode: str
    key: str
    token: str = field(default="", repr=False)


def request(path, body=None):
    base = os.getenv("GAME_API_URL", "").rstrip("/")
    url = urlparse(base)
    if url.scheme != "https" and not (
        url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise ValueError("Set GAME_API_URL to an HTTPS service or local server")
    data = None if body is None else json.dumps(body).encode()
    with urlopen(
        Request(base + path, data, {"Content-Type": "application/json"}), timeout=90
    ) as response:
        return json.loads(response.read(131072))


class Worker:
    def __init__(self):
        self.results = SimpleQueue()
        self.cancel()

    def cancel(self):
        self.pending = None
        self.failed = None
        self.message = ""

    def send(self, path, body, callback):
        job = (path, body, callback)
        self.pending = job
        self.failed = None
        self.message = "Connecting... Esc to leave"

        def work():
            try:
                result = request(path, body)
                error = ""
            except HTTPError as exc:
                result = None
                error = f"Request refused ({exc.code})"
            except (OSError, ValueError, HTTPException):
                result = None
                error = "Check GAME_API_URL and connection"
            self.results.put((job, result, error))

        Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.results.empty():
            job, result, error = self.results.get()
            if self.pending is not job:
                continue
            self.pending = None
            self.message = ""
            if error:
                self.failed = job
                self.message = error + " | T retry | Esc back"
            else:
                job[2](result)
