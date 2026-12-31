"""The only way this project reads web pages: fetch(url) -> (content type, text), or (None, "") when it can't or may not.

A link can come from a form, a Wikipedia page or a redirect, so every address is treated as hostile:
- only http and https on their normal ports, no user:password@, no control characters
- the name is looked up once, EVERY address it gives must be on the public internet, and the connection goes to that checked address (so a second, different DNS answer is never used)
- redirects are followed by hand, at most 5, each one checked the same way; never from https down to http
- a page has 45 seconds and 3 MB in all, and must be text

Behind a proxy (HTTPS_PROXY) the proxy does its own DNS lookup, so there the lookup check is a first filter and the proxy's own rules are the second.
"""
import http.client, ipaddress, re, socket, ssl, sys, threading, time, urllib.parse, urllib.request

MAX_BYTES, SECONDS, STEP, REDIRECTS = 3_000_000, 45, 15, 5
TEXT = {"text/html", "application/xhtml+xml", "text/plain", "application/json"}
AGENT = "documentary-research/1.0"
OFF = False   # ready-made mode turns this on: then nothing is looked up at all


class Refused(Exception):
    """The address or the answer breaks a rule above. The message is safe to print."""


def public(ip):
    """True only for an address on the public internet, also when it is wrapped in an IPv6 form."""
    a = ipaddress.ip_address(ip.split("%")[0])
    if a.version == 6:
        inside = [a.ipv4_mapped, a.sixtofour, *(a.teredo or ())]
        if a in ipaddress.ip_network("64:ff9b::/96") or a in ipaddress.ip_network("::/96"): inside.append(ipaddress.ip_address(int(a) & 0xFFFFFFFF))
        if a in ipaddress.ip_network("64:ff9b:1::/48"): return False
        if any(b is not None and not public(str(b)) for b in inside): return False
        if a.ipv4_mapped: return True
    return a.is_global and not (a.is_multicast or a.is_reserved or a.is_unspecified or a.is_loopback or a.is_link_local or a.is_private)


def parse(url):
    """(scheme, host, port, path) of an allowed address."""
    if not isinstance(url, str) or len(url) > 2000 or re.search(r"[\x00-\x20\x7f\\]", url): raise Refused("not a clean web address")
    try: u = urllib.parse.urlsplit(url); host, port = u.hostname, u.port
    except ValueError: raise Refused("not a web address") from None
    if u.scheme not in ("http", "https"): raise Refused("only http and https are allowed")
    if u.username is not None or u.password is not None: raise Refused("no user name or password in an address")
    if not host: raise Refused("no host in the address")
    try:
        host = host if ":" in host else host.rstrip(".").encode("idna").decode()
    except UnicodeError: raise Refused("not a valid host name") from None
    host = host.rstrip(".")
    if not host or "%" in host: raise Refused("no host in the address")
    usual = 443 if u.scheme == "https" else 80
    if port not in (None, usual): raise Refused("only the normal web ports are allowed")
    path = urllib.parse.quote(u.path or "/", safe="/%:=&~+!$,;'@()*") + ("?" + urllib.parse.quote(u.query, safe="/%:=&~+!$,;'@()*?[]|") if u.query else "")
    return u.scheme, host, usual, path


def checked(host, port):
    """The addresses of a host, all of them public."""
    try: found = [a[4][0] for a in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError): raise Refused("the host can't be found") from None
    if not found or not all(public(ip) for ip in found): raise Refused("the address is not on the public internet")
    return list(dict.fromkeys(found))


def proxy(scheme, host):
    p = urllib.request.getproxies().get(scheme)
    if not p or urllib.request.proxy_bypass(host): return None
    u = urllib.parse.urlsplit(p if "://" in p else "http://" + p)
    return (u.hostname, u.port or 80)


def connect(scheme, host, port, ips, timeout=STEP):
    """A connection to one of the checked addresses. The certificate must still belong to the host name."""
    via, error = proxy(scheme, host), None
    if via and scheme == "https":
        c = http.client.HTTPSConnection(*via, timeout=timeout, context=ssl.create_default_context()); c.set_tunnel(host, port); c.connect(); return c, ""
    if via: c = http.client.HTTPConnection(*via, timeout=timeout); c.connect(); return c, f"http://{host}"
    for ip in ips[:4]:
        s = None
        try:
            s = socket.create_connection((ip, port), timeout=timeout)
            if scheme == "https": s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
            c = http.client.HTTPConnection(host, port, timeout=timeout); c.sock = s; return c, ""
        except OSError as e:
            if s is not None: s.close()
            error = e
    raise error or OSError("no address answers")


def once(url, until):
    """One request without following anything: (status, headers, body)."""
    scheme, host, port, path = parse(url); ips = checked(host, port); left = until - time.monotonic()
    if left <= 0: raise Refused("it took too long")
    c, prefix = connect(scheme, host, port, ips, timeout=min(STEP, max(0.5, left))); sock = c.sock
    def cut():   # a server that drips one byte at a time never trips a socket timeout; this does
        try: sock.shutdown(socket.SHUT_RDWR)
        except OSError: pass
    clock = threading.Timer(max(.1, until - time.monotonic()), cut); clock.daemon = True; clock.start()
    try:
        c.request("GET", prefix + path, headers={"Host": f"[{host}]" if ":" in host else host, "User-Agent": AGENT, "Accept": "text/html,text/plain,application/json", "Accept-Encoding": "identity", "Connection": "close"})
        r = c.getresponse()
        if r.status != 200: return r.status, r.headers, b""
        if r.headers.get("Content-Encoding", "identity").lower() != "identity": raise Refused("packed answer")
        if r.headers.get_content_type() not in TEXT: raise Refused("not a text page")
        body = r.read(MAX_BYTES)   # a longer page is cut off here
        if time.monotonic() >= until: raise Refused("it took too long")
        return 200, r.headers, body
    finally: clock.cancel(); c.close()


def fetch(url, tries=3):
    if OFF: raise RuntimeError("research is off in ready-made mode")
    for n in range(tries):
        until, here, wait = time.monotonic() + SECONDS, url, None
        try:
            for _ in range(REDIRECTS + 1):
                status, head, body = once(here, until)
                if status in (301, 302, 303, 307, 308) and head.get("Location"):
                    there = urllib.parse.urljoin(here, head["Location"].strip())
                    if urllib.parse.urlsplit(here).scheme.lower() == "https" and urllib.parse.urlsplit(there).scheme.lower() != "https": raise Refused("a redirect to a less safe address")
                    here = there; continue
                break
            else: raise Refused("too many redirects")
            if status == 200:
                charset = head.get_content_charset("utf-8")
                try: text = body.decode(charset, "replace")
                except LookupError: text = body.decode("utf-8", "replace")
                return head.get_content_type().replace("application/xhtml+xml", "text/html"), text
            if status == 429 or status >= 500: after = head.get("Retry-After", ""); wait = min(60, int(after)) if after.isdigit() else 15 * (n + 1)
        except Refused as e:
            print(f"  not read ({e}): {shown(url)}", file=sys.stderr)
            return None, ""
        except (OSError, http.client.HTTPException, ValueError): wait = 2
        if wait is None or n == tries - 1: return None, ""
        time.sleep(wait)
    return None, ""


def shown(url):
    """An address for a log: without a password, query or anything unprintable."""
    return re.sub(r"[^\x21-\x7e]", "?", re.sub(r"//[^/@]*@", "//", str(url)).split("?")[0])[:120]
