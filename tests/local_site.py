"""A synthetic, loopback-only changing document. Contains no login or external resources."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Document(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.requests.append((self.path, dict(self.headers.items())))
        if self.path == "/slow":
            self.server.entered.set()
            self.server.release.wait(timeout=5)
        if self.path in self.server.routes:
            code, mime, body = self.server.routes[self.path]
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))
            return
        self.send_response(503 if self.path == "/down" else 302 if self.path == "/redirect"
                           else self.server.status)
        self.send_header("Content-Type", "text/html; charset=UTF-8")
        if self.path == "/redirect":
            self.send_header("Location", "/not-followed")
        self.end_headers()
        text = self.server.note if self.path != "/second" else "A second page about ferns."
        markup = (
            '<html lang="en"><head><title>Trail guide</title><meta name="description" content="Day trips">'
            '<meta name="viewport" content="width=device-width"></head>'
            '<body><h1>Local bulletin</h1><p>' + text + '</p><img alt="Map">'
            '<a href="/second">More</a><a href="/other#heading">Another</a>'
            '<a href="/private?x=1">Query</a><a href="https://example.invalid/">Elsewhere</a>'
            '<script>ignoredPrint()</script><style>body{background:red}</style></body></html>'
        )
        self.wfile.write(markup.encode("utf-8"))

    def log_message(self, *args):
        pass


def site(test):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Document)
    server.origin = f"http://127.0.0.1:{server.server_port}"
    server.requests = []
    server.routes = {"/robots.txt": (404, "text/plain", "")}
    server.note = "Ridge opens on Thursday."
    server.status = 200
    server.entered = threading.Event()
    server.release = threading.Event()
    cleanup = test.addCleanup if hasattr(test, 'addCleanup') else test.callback
    cleanup(server.server_close)
    cleanup(server.shutdown)
    cleanup(server.release.set)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
    return server


def html(text):
    return 200, "text/html", text


def links(*addresses):
    return "".join(f'<a href="{url}">Read</a>' for url in addresses)


def guide(server):
    server.routes.update({
        "/robots.txt": (200, "text/plain", "User-agent: *\nDisallow: /hidden\nCrawl-delay: 1"),
        "/": html("<title>Field guide</title><h1>Day trips</h1><p>Visit the west trail.</p>" +
                  links("/fern", "/fern#prices", "/hidden", "/down", "/locked", "/redirect", "/account", "/search?q=a",
                        "https://other.invalid/") + '<a rel="nofollow" href="/no">No</a>'),
        "/fern": html("<title>Fern path</title><p>The grove is green.</p>" + links("/", "/lake")),
        "/hidden": html("This is excluded."),
        "/locked": html('<meta name="robots" content="noindex"><p>Excluded.</p>' + links("/hidden-child")),
        "/lake": html('<meta name="robots" content="nofollow"><title>Lake</title><p>Open daily.</p>'
                      + links("/wildlife")),
    })
