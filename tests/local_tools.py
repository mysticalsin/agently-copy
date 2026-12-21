"""A disposable loopback MCP service with a synthetic directory. No external calls."""

import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def examples():
    return [
        {"name": "directory", "description": "Find matching topics in a local index.",
         "annotations": {"readOnlyHint": True, "openWorldHint": False},
         "inputSchema": {"type": "object", "properties": {
             "topic": {"type": "string", "minLength": 1, "description": "What to look for"},
             "count": {"type": "integer", "minimum": 1, "maximum": 5},
             "format": {"type": "string", "enum": ["Short", "Full"]},
             "archived": {"type": "boolean"}}, "required": ["topic"]}},
        {"name": "change", "description": "Update an index entry.", "inputSchema": {"type": "object"}},
        {"name": "online", "annotations": {"readOnlyHint": True}, "inputSchema": {"type": "object"}},
    ]


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        service = self.server
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        service.envelopes.append(body)
        method = body["method"]
        if service.failure:
            self.send_response(service.failure)
            self.end_headers()
            return
        if method == "initialize":
            result = {"capabilities": {"tools": {}}, "protocolVersion": "2025-06-18"}
        elif method == "notifications/initialized":
            self.send_response(202)
            self.end_headers()
            return
        elif method == "tools/list":
            result = {"tools": service.tools}
        elif method == "tools/call":
            service.calls.append(body["params"])
            topic = body["params"]["arguments"]["topic"]
            result = {"content": [{"type": "text", "text": "Directory result for " + topic}],
                      "isError": service.tool_error}
        else:
            self.send_response(400)
            self.end_headers()
            return
        if method == service.hold:
            service.working.set()
            service.release.wait(timeout=7)
        encoded = json.dumps({"jsonrpc": "2.0", "id": body["id"], "result": result}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


@contextmanager
def service():
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        server.url = f"http://127.0.0.1:{server.server_port}/mcp"
        server.calls = []
        server.envelopes = []
        server.failure = 0
        server.tool_error = False
        server.hold = ""
        server.working = threading.Event()
        server.release = threading.Event()
        server.tools = examples()
        loop = threading.Thread(target=server.serve_forever, args=(.03,), daemon=True)
        loop.start()
        try:
            yield server
        finally:
            server.release.set()
            server.shutdown()
            loop.join(timeout=5)
