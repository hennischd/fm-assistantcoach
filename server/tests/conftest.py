"""A stand-in for the bridge that answers in the plugin's JSON format."""

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from cotrainer.bridge import Bridge


@pytest.fixture
def fake():
    """answers: path -> function(query) -> (status, body)."""
    answers, requests = {}, []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(url.query)
            if query.get("props") == ["Club.Name,Team.Name"]:
                status, body = 200, row(answers.get("own", {}))
            else:
                requests.append((url.path, query))
                status, body = answers[url.path](query)
            data = (body if isinstance(body, str) else json.dumps(body)).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            url = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(url.query)
            requests.append((url.path, query))
            assert self.headers["X-CoTrainer"] == "true"
            status, body = answers[url.path](query)
            data = (body if isinstance(body, str) else json.dumps(body)).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("localhost", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield Bridge(f"http://localhost:{server.server_port}", timeout=5), answers, requests
    server.shutdown()
    server.server_close()


def row(values, **extra):
    return {"source": {"$ref": "Person", "index": 1}, "values": values, **extra}
