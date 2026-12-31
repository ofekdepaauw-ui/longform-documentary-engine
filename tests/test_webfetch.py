"""Hostile and normal addresses against tools/webfetch.py. Everything runs on this computer; nothing outside is contacted."""
import contextlib, http.client, http.server, io, os, socket, sys, threading, time, unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import webfetch as w

NO_PROXY = {k: "" for k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY")}
info = lambda *ips: [(socket.AF_INET6 if ":" in i else socket.AF_INET, socket.SOCK_STREAM, 6, "", (i, 80)) for i in ips]


class Site(http.server.BaseHTTPRequestHandler):
    seen = []
    def log_message(self, *a): pass
    def do_GET(self):
        Site.seen.append((self.headers["Host"], self.path)); go = self.path.split("?")[0]
        moves = {"/to-local": "http://127.0.0.1/secret", "/to-meta": "http://169.254.169.254/latest/meta-data/", "/to-file": "file:///etc/passwd", "/to-page": "/page", "/loop": "/loop", "/to-name": "http://inside.example/secret"}
        if go in moves: self.send_response(302); self.send_header("Location", moves[go]); self.end_headers(); return
        if go == "/drip":
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
            with contextlib.suppress(OSError):
                for _ in range(100): self.wfile.write(b"x"); self.wfile.flush(); threading.Event().wait(.1)
            return
        if go == "/busy": self.send_response(503); self.end_headers(); return
        if go == "/latin1":
            self.send_response(200); self.send_header("Content-Type", "text/plain; charset=iso-8859-1"); self.end_headers()
            self.wfile.write("café".encode("iso-8859-1")); return
        self.send_response(200); self.send_header("Content-Type", {"/film": "video/mp4", "/plain": "text/plain; charset=utf-8"}.get(go, "text/html"))
        if go == "/zip": self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        with contextlib.suppress(OSError): self.wfile.write(b"y" * (w.MAX_BYTES + 500_000) if go == "/big" else b"<p>hello</p>")


class Fetch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close()

    def setUp(self):
        """good.example is a public address by name; the connection to it is led to the test server."""
        Site.seen.clear(); self.asked = []
        names = {"good.example": ["93.184.215.14"], "inside.example": ["10.0.0.5"], "mixed.example": ["93.184.215.14", "192.168.1.1"]}
        def look(host, port, *a, **k):
            self.asked.append(host)
            if host in names: return info(*names[host])
            return self.look(host, port, *a, **k)
        self.look, self.met = socket.getaddrinfo, []
        def link(to, timeout=None): self.met.append(to[0]); s = socket.socket(); s.settimeout(timeout); s.connect(("127.0.0.1", self.srv.server_port)); return s
        for p in (mock.patch.dict(os.environ, NO_PROXY), mock.patch.object(w.socket, "getaddrinfo", look), mock.patch.object(w.socket, "create_connection", link), mock.patch.object(w.time, "sleep", lambda s: None)):
            p.start(); self.addCleanup(p.stop)

    def refused(self, url):
        with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(w.fetch(url), (None, ""), url)
        self.assertEqual(self.met, [], f"{url} was contacted")

    def test_normal_page(self):
        self.assertEqual(w.fetch("http://good.example/page"), ("text/html", "<p>hello</p>")); self.assertEqual(self.met, ["93.184.215.14"]); self.assertEqual(Site.seen, [("good.example", "/page")])
        self.assertEqual(w.fetch("http://good.example/plain")[0], "text/plain")

    def test_other_schemes(self):
        for u in ("file:///etc/passwd", "ftp://good.example/a", "gopher://good.example/", "data:text/html,hi", "javascript:alert(1)", "//good.example/", "good.example", "", None, 7, "http://"): self.refused(u)

    def test_private_and_odd_addresses(self):
        for h in ("127.0.0.1", "localhost", "0.0.0.0", "10.1.2.3", "172.16.0.1", "192.168.0.1", "169.254.169.254", "100.64.0.1", "224.0.0.1", "255.255.255.255", "2130706433", "0x7f000001", "0x7f.1", "127.1", "0177.0.0.1", "[::1]", "[::]", "[fe80::1]", "[fc00::1]", "[ff02::1]",
                  "[::ffff:127.0.0.1]", "[::ffff:a9fe:a9fe]", "[::127.0.0.1]", "[64:ff9b::7f00:1]", "[64:ff9b:1::1]", "[2002:7f00:1::]", "inside.example", "mixed.example", "127.0.0.1.", "１２７.0.0.1", ".", "..", "[2001:4860:4860::8888%25eth0]"): self.refused(f"http://{h}/")

    def test_tricks_in_the_address(self):
        for u in ("http://good.example@127.0.0.1/", "http://user:pass@good.example/", "http://good.example:22/", "http://good.example:99999/", "http://good.example\\@127.0.0.1/", "http://good.example/\r\nHost: x", "http://good.example/a b", "http://[::1", "http://" + "a" * 3000): self.refused(u)

    def test_redirects_are_checked(self):
        self.assertEqual(w.fetch("http://good.example/to-page")[1], "<p>hello</p>")
        for p in ("to-local", "to-meta", "to-file", "to-name", "loop"):
            with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(w.fetch(f"http://good.example/{p}"), (None, ""), p)
        self.assertEqual(set(self.met), {"93.184.215.14"}); self.assertFalse([p for _, p in Site.seen if "secret" in p or "latest" in p])

    def test_https_never_goes_down(self):
        head = http.client.HTTPMessage(); head["Location"] = "http://good.example/page"
        with mock.patch.object(w, "once", return_value=(302, head, b"")) as one, contextlib.redirect_stderr(io.StringIO()): self.assertEqual(w.fetch("HTTPS://good.example/"), (None, "")); self.assertEqual(one.call_count, 1)

    def test_charset_decoding(self):
        self.assertEqual(w.fetch("http://good.example/latin1"), ("text/plain", "café"))

    def test_changing_dns_answer(self):
        """The second lookup says 127.0.0.1: it must never be asked for, or used."""
        answers = iter([info("93.184.215.14"), info("127.0.0.1")])
        with mock.patch.object(w.socket, "getaddrinfo", lambda *a, **k: next(answers)): self.assertEqual(w.fetch("http://rebind.example/page")[0], "text/html")
        self.assertEqual(self.met, ["93.184.215.14"])

    def test_limits(self):
        self.assertEqual(len(w.fetch("http://good.example/big")[1]), w.MAX_BYTES)
        for p in ("film", "zip"):
            with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(w.fetch(f"http://good.example/{p}"), (None, ""))
        t = time.monotonic()
        with mock.patch.object(w, "SECONDS", 1), contextlib.redirect_stderr(io.StringIO()): self.assertEqual(w.fetch("http://good.example/drip", 1), (None, ""))
        self.assertLess(time.monotonic() - t, 5)

    def test_busy_server(self):
        self.assertEqual(w.fetch("http://good.example/busy", 3), (None, "")); self.assertEqual(len(Site.seen), 3)

    def test_nothing_private_in_the_log(self):
        out = io.StringIO()
        with contextlib.redirect_stderr(out): w.fetch("http://me:" + "hunter2" + "@good.example/?key=topsecret"); w.fetch("ftp://good.example/?key=topsecret")
        self.assertNotIn("hunter2", out.getvalue()); self.assertNotIn("topsecret", out.getvalue())

if __name__ == "__main__": unittest.main()
