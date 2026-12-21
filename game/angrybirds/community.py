import json
import os
import ssl
from http.client import HTTPException
from dataclasses import dataclass, field
from threading import Thread
from queue import SimpleQueue
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlparse

import certifi

DEFAULT_API_URL = "https://physics-game-danny625.onrender.com"


@dataclass(frozen=True)
class Run:
    mode: str
    key: str
    token: str = field(default="", repr=False)


def request(path, body=None):
    base = os.getenv("GAME_API_URL", DEFAULT_API_URL).rstrip("/")
    url = urlparse(base)
    if url.scheme != "https" and not (
        url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
    ):
        raise ValueError("Set GAME_API_URL to an HTTPS service or local server")
    data = None if body is None else json.dumps(body).encode()
    # Some macOS Python installs ship without a default CA bundle.
    context = (
        ssl.create_default_context(cafile=certifi.where())
        if url.scheme == "https"
        else None
    )
    with urlopen(
        Request(base + path, data, {"Content-Type": "application/json"}),
        timeout=90,
        context=context,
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
                exc.close()
                result = None
                publishing = path == "/levels" and body is not None
                error = {
                    404: "This level or run is no longer available.",
                    409: (
                        "This layout is already in Community."
                        if publishing
                        else "Score already submitted."
                    ),
                    507: "Community is full. Your draft is safe. Try again later.",
                    410: "Your run expired. Replay to start a new one.",
                    422: "Check your display name, level title and layout.",
                    429: (
                        "3 levels per network per day. Try after midnight UTC."
                        if publishing and exc.headers and exc.headers.get("Retry-After")
                        else "Too many requests. Wait a minute and retry."
                    ),
                }.get(exc.code, "The server could not complete your request.")
            except (OSError, ValueError, HTTPException):
                result = None
                error = (
                    "Community is offline. Check your connection or try again later."
                )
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
                self.message = error
            else:
                job[2](result)
