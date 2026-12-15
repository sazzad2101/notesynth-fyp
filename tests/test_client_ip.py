"""18 Nov security fix: a visitor can't choose their own IP address. On the server every request reaches the API from
the same machine (Caddy in front), so made-up X-NS-Client-IP / CF-Connecting-IP / X-Real-IP headers used to be
believed - per-IP limits and the robot check could be dodged by claiming a new IP on every try."""
import pytest
from fastapi.testclient import TestClient

from notesynth.api import main as API
from notesynth.db import Institution
from notesynth.services import activity as ACT, clientip as CIP, limits as LIM, sessions as SS
from signup_helper import post_signup, ui

CADDY = {"X-Forwarded-For": "203.0.113.200"}          # what Caddy adds: the address it saw


@pytest.fixture
def c(db, monkeypatch):
    monkeypatch.delenv("NOTESYNTH_BEHIND_CLOUDFLARE", raising=False)
    monkeypatch.setattr(SS, "PLACE", lambda ip: "")
    db.add(Institution(name="Asia Pacific University", email_domain="apu.edu.my")); db.commit()
    return TestClient(API.app)


def test_password_spraying_with_made_up_ips_is_still_counted_from_one_place(c, monkeypatch):
    monkeypatch.setitem(LIM.RULES, "login-from", (10, 900))
    codes = []
    for i in range(12):
        fake = {"X-NS-Client-IP": f"10.0.{i}.1", "CF-Connecting-IP": f"192.0.2.{i}", "X-Real-IP": f"198.51.100.{i}"}
        codes.append(c.post("/auth/login", json={"email": f"victim{i}@mail.apu.edu.my", "password": "Password1"},
                            headers={**CADDY, **fake}).status_code)
    assert codes[-1] == 429                                       # all twelve tries counted against 203.0.113.200


def test_the_last_forwarded_address_is_the_one_caddy_saw():
    assert CIP.visitor_ip({"x-forwarded-for": "1.2.3.4, 203.0.113.200"}, "127.0.0.1") == "203.0.113.200"
    assert CIP.visitor_ip({"x-forwarded-for": "1.2.3.4"}, "198.51.100.9") == "198.51.100.9"   # not from this machine
    assert CIP.visitor_ip({"x-real-ip": "1.2.3.4"}, "127.0.0.1") == "127.0.0.1"               # never believed


def test_cloudflare_only_when_the_share_link_runs(monkeypatch):
    h = {"cf-connecting-ip": "192.0.2.7", "x-forwarded-for": "203.0.113.200"}
    assert CIP.visitor_ip(h, "127.0.0.1") == "203.0.113.200"
    monkeypatch.setenv("NOTESYNTH_BEHIND_CLOUDFLARE", "1")
    assert CIP.visitor_ip(h, "127.0.0.1") == "192.0.2.7"


def test_the_interface_key_must_be_right(c, db):
    r = post_signup(c, {"email": "a@mail.apu.edu.my", "name": "A", "password": "password123"})
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    fake = {"X-NS-Client-IP": "10.9.9.9", "X-NS-Client-UA": "Fake/1.0", "X-NS-Device": "f" * 32}
    c.post("/auth/login", json={"email": "a@mail.apu.edu.my", "password": "password123"},
           headers={**CADDY, **fake, "X-NS-Internal": "guess"})
    c.post("/auth/login", json={"email": "a@mail.apu.edu.my", "password": "password123"},
           headers=ui({"X-NS-Client-IP": "198.51.100.44", "X-NS-Client-UA": "Mozilla/5.0 (Macintosh)"}))
    ips = {s["ip"] for s in c.get("/me/sessions", headers=h).json()["active"]}
    assert "10.9.9.9" not in ips and "203.0.113.200" in ips and "198.51.100.44" in ips
    assert len(CIP.internal_key()) == 64


def test_a_visitor_cannot_plant_a_guest_visit_with_a_fake_ip(c, db):
    ACT._new_visits.clear()
    r = c.post("/activity/guest-ping", json={"page": "Home page"},
               headers={**CADDY, "X-NS-Client-IP": "10.1.1.1", "X-NS-Device": "e" * 32})
    assert r.json() == {"ok": False}                              # no device id from the interface: nothing recorded
    assert db.query(ACT.GuestVisit).count() == 0
