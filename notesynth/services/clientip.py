"""
Who is calling (18 Nov 2026, security fix) - the visitor's IP address, browser, time zone and device id.

Before: the API believed X-NS-Client-IP / CF-Connecting-IP / X-Real-IP whenever a request reached it from this
machine. On the server every request reaches it from this machine (Caddy sits in front), so anyone could claim any
IP: the per-IP limits (wrong passwords, sign-ups, emails) and the robot check could be dodged by changing the claimed
IP on every try, and the Activity page / account emails could show a made-up place.

Now:
  - The NoteSynth interface (Streamlit, same machine) proves itself with X-NS-Internal: a key both processes derive
    from JWT_SECRET (they already share it). Only then are its X-NS-Client-* / X-NS-Device headers believed - it has
    worked out the visitor's address itself, with the rules below.
  - Anyone else: the address the web server in front saw. Caddy writes X-Forwarded-For itself (an address a visitor
    typed in is not kept), so the LAST entry is the one the web server saw. X-Real-IP is never believed (Caddy passes
    a visitor's own copy straight through).
  - CF-Connecting-IP only when NOTESYNTH_BEHIND_CLOUDFLARE=1 (the share link on the Mac, where Cloudflare sets it and a
    visitor can't). On the server it's ignored.
"""
import hashlib
import hmac
import os
import secrets

from .. import config

LOCAL = ("127.0.0.1", "::1", "localhost", "testclient")


def behind_cloudflare() -> bool:
    return os.getenv("NOTESYNTH_BEHIND_CLOUDFLARE", "").lower() in ("1", "true", "yes")


def internal_key() -> str:
    return hmac.new(config.JWT_SECRET.encode(), b"notesynth-interface-v1", hashlib.sha256).hexdigest()


def _get(headers, name):
    v = headers.get(name)
    if v is None:                                    # Streamlit's headers are case-sensitive in places
        v = headers.get(name.title())
    return (v or "").strip()


def visitor_ip(headers, peer: str) -> str:
    """The visitor's address from the request as it arrived (no interface in between)."""
    if behind_cloudflare():
        cf = _get(headers, "cf-connecting-ip")
        if cf:
            return cf[:64]
    if peer in LOCAL or not peer:
        xff = _get(headers, "x-forwarded-for")
        if xff:
            return xff.split(",")[-1].strip()[:64]
    return peer or ""                                # unknown: the caller falls back to the connection's address


_warned = []


def from_interface(headers, peer: str) -> bool:
    """True only for the NoteSynth interface on this machine."""
    if peer not in LOCAL:
        return False
    got = _get(headers, "x-ns-internal")
    if not got:
        return False
    ok = secrets.compare_digest(got, internal_key())
    if not ok and not _warned:
        _warned.append(1)
        import sys
        print("NoteSynth: a request carried the wrong interface key. If this is the interface, the API and the "
              "interface must read the same JWT_SECRET (see notesynth/services/clientip.py).", file=sys.stderr)
    return ok
