"""Shared HTTP helper. Standard library only, TLS verification always on."""
import datetime
import json
import os
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "the-firm-science/1.0"
CA_FILES = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")
KEYCHAIN = "/System/Library/Keychains/SystemRootCertificates.keychain"


class NotFound(Exception):
    """The service answered, and it has no such record."""


class FetchError(Exception):
    """The service could not be asked. This says nothing about the record."""


def _context():
    ctx = ssl.create_default_context()
    # python.org builds on macOS ship without CA certificates. Load the system's.
    if not ctx.get_ca_certs():
        for path in CA_FILES:
            if os.path.exists(path):
                ctx.load_verify_locations(path)
                break
    # /etc/ssl/cert.pem on macOS lacks some current roots, so add Apple's own root store.
    if sys.platform == "darwin":
        try:
            pem = subprocess.run(["/usr/bin/security", "find-certificate", "-a", "-p", KEYCHAIN], capture_output=True, text=True, timeout=10).stdout
            if pem:
                ctx.load_verify_locations(cadata=pem)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
    return ctx


_CTX = _context()


def fetch(url, params=None, body=None, timeout=25, tries=3):
    """Return the response text. POSTs JSON when body is given."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, */*;q=0.5"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    problem = "no attempt made"
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                raise NotFound(url)
            problem = "HTTP %s" % e.code
            if e.code != 429 and e.code < 500:
                break
        except (urllib.error.URLError, OSError) as e:
            problem = str(getattr(e, "reason", e))
        if attempt < tries - 1:
            time.sleep(1.5 * (attempt + 1))
    raise FetchError("%s (%s)" % (problem, url))


def fetch_json(url, params=None, body=None, **kw):
    text = fetch(url, params, body, **kw)
    if not text.strip():
        return None
    try:
        return json.loads(text)
    except ValueError:
        raise FetchError("response was not JSON (%s)" % url)


def quote(s):
    return urllib.parse.quote(s, safe="")


def emit(source, results, **extra):
    """Print results with where and when they came from."""
    out = {"source": source, "retrieved": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    out.update(extra)
    out["results"] = results
    print(json.dumps(out, indent=2, ensure_ascii=False))


def run(fn, args):
    """Exit 0 on success, 3 when nothing matches, 4 when the service failed."""
    try:
        fn(args)
    except NotFound as e:
        print("NOT FOUND: the service has no match (%s)" % e, file=sys.stderr)
        sys.exit(3)
    except FetchError as e:
        print("COULD NOT CHECK: %s" % e, file=sys.stderr)
        sys.exit(4)
