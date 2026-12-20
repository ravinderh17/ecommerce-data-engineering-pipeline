"""Local, deterministic REST fixture for a strictly ordered change feed."""

import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit


@contextmanager
def sales_api(events):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != "/sales":
                return self.send_error(404)
            try:
                after = int(parse_qs(url.query)["after"][0])
            except (ValueError, KeyError):
                return self.send_error(400)
            body = json.dumps([e for e in events if e["seq"] > after]).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/sales"
        finally:
            server.shutdown()
            thread.join()
