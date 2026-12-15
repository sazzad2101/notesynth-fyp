"""16 Nov: the system administrator's Activity page - active users, guest activity, past activity - and the guest
visits behind it. The feature is modular (services/activity.py says how to remove it)."""
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from notesynth.api import main as API
from notesynth.db import Institution, LoginFailure, LoginSession, User, now
from notesynth.services import activity as ACT, sessions as SS
from signup_helper import post_signup, ui

PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1"
MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/141.0.0.0 Safari/537.36"


def dev(ua=MAC, ip="203.0.113.7", key="a" * 32, tz="Asia/Kuala_Lumpur"):
    return ui({"X-NS-Client-IP": ip, "X-NS-Client-UA": ua, "X-NS-Client-TZ": tz, "X-NS-Device": key})


@pytest.fixture
def w(db, monkeypatch):
    monkeypatch.setattr(SS, "PLACE", lambda ip: {"203.0.113.7": "Kuala Lumpur, Malaysia"}.get(ip, "Somewhere"))
    monkeypatch.setattr(SS, "NEW_DEVICE_MAIL", lambda *a: None)
    ACT._new_visits.clear()
    db.add(Institution(name="Asia Pacific University", email_domain="apu.edu.my")); db.commit()
    c = TestClient(API.app)
    r = post_signup(c, {"email": "admin@apu.edu.my", "name": "Admin", "password": "password123"})
    db.query(User).filter(User.email == "admin@apu.edu.my").update({"role": "admin"}); db.commit()
    admin = {"Authorization": f"Bearer {r.json()['token']}"}
    return {"c": c, "admin": admin}


def ping(c, page="Home page", **kw):
    return c.post("/activity/guest-ping", json={"page": page}, headers=dev(**kw)).json()


def test_a_guest_visit_follows_the_pages_and_shows_as_online(w, db):
    c = w["c"]
    assert ping(c, key="b" * 32, ua=PHONE)["ok"]
    ping(c, "Create account", key="b" * 32, ua=PHONE)
    ping(c, "Create account", key="b" * 32, ua=PHONE)                    # same page again: no repeat in the path
    ping(c, "Sign in", key="c" * 32)                                     # another visitor
    v = c.get("/admin/activity", headers=w["admin"]).json()
    assert v["counts"]["guests_online"] == 2
    g = next(x for x in v["guests"] if x["device_type"] == "Phone")
    assert g["page"] == "Create account" and g["path"] == "Home page → Create account"
    assert g["label"].startswith("Guest ") and g["ip"] == "203.0.113.7" and g["place"] == "Kuala Lumpur, Malaysia"
    assert "b" * 32 not in str(v)                                        # the raw device id is never shown
    assert ping(c, "Anything else", key="d" * 32)["ok"]                   # unknown page names are stored as Home page
    assert db.query(ACT.GuestVisit).filter_by(page="Anything else").count() == 0


def test_without_a_device_id_nothing_is_recorded(w, db):
    r = w["c"].post("/activity/guest-ping", json={"page": "Home page"}, headers=ui({"X-NS-Client-IP": "203.0.113.7"}))
    assert r.json() == {"ok": False}


def test_one_ip_cannot_fill_the_table(w, db, monkeypatch):
    monkeypatch.setattr(ACT, "NEW_VISITS_PER_IP_HOUR", 3)
    oks = [ping(w["c"], key=f"{n:032x}", ip="198.51.100.5")["ok"] for n in range(5)]
    assert oks == [True, True, True, False, False]


def test_only_the_admin_sees_activity(w):
    c = w["c"]
    r = post_signup(c, {"email": "s@mail.apu.edu.my", "name": "S", "password": "password123"})
    st = {"Authorization": f"Bearer {r.json()['token']}"}
    assert c.get("/admin/activity", headers=st).status_code == 403
    assert c.get("/admin/activity").status_code == 401


def test_active_users_past_activity_and_who_a_guest_became(w, db):
    c = w["c"]
    ping(c, "Create account", key="e" * 32, ua=PHONE, ip="198.51.100.9")
    r = post_signup(c, {"email": "new@mail.apu.edu.my", "name": "New Student", "password": "password123"})
    # sign-up through the API in tests has no device header; record a sign-in from the guest's browser
    c.post("/auth/login", json={"email": "new@mail.apu.edu.my", "password": "password123"},
           headers=dev(ua=PHONE, ip="198.51.100.9", key="e" * 32))
    c.post("/auth/login", json={"email": "new@mail.apu.edu.my", "password": "wrong-one"}, headers=dev())
    v = c.get("/admin/activity", headers=w["admin"]).json()
    assert v["counts"]["users_online"] >= 2
    names = {a["name"] for a in v["active"]}
    assert {"Admin", "New Student"} <= names
    a = next(a for a in v["active"] if a["name"] == "New Student" and a["device_type"] == "Phone")
    assert a["ip"] == "198.51.100.9" and a["role"] == "student" and a["email"] == "new@mail.apu.edu.my"
    assert any(f["name"] == "New Student" and f["what"] == "Wrong password" for f in v["past"]["failed"])
    visit = db.query(ACT.GuestVisit).one()                                  # the guest's visit is now "past" ...
    visit.last_at = now() - timedelta(minutes=10); db.commit()
    v = c.get("/admin/activity", headers=w["admin"]).json()
    g = v["past"]["guests"][0]
    assert g["became"]["name"] == "New Student"                              # ... and says who they became
    assert r.status_code == 200


def test_admin_opens_a_person_and_signs_a_device_out(w, db):
    c = w["c"]
    post_signup(c, {"email": "p@mail.apu.edu.my", "name": "P", "password": "password123"})
    tok = c.post("/auth/login", json={"email": "p@mail.apu.edu.my", "password": "password123"},
                 headers=dev(ua=PHONE, key="f" * 32)).json()["token"]
    uid = db.query(User).filter_by(email="p@mail.apu.edu.my").one().id
    p = c.get(f"/admin/activity/users/{uid}", headers=w["admin"]).json()
    phone = next(s for s in p["signed_in"] if s["device_type"] == "Phone")
    assert c.post(f"/admin/activity/sessions/{phone['id']}/sign-out", headers=w["admin"]).json() == {"ended": True}
    r = c.get("/me", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403 and "sign in again" in r.text.lower()                  # signed out on that phone
    p = c.get(f"/admin/activity/users/{uid}", headers=w["admin"]).json()
    assert any(e["how"] == "Signed out by the administrator" for e in p["earlier"])
    assert c.post(f"/admin/activity/sessions/{phone['id']}/sign-out", headers=w["admin"]).status_code == 404


def test_password_guessing_alert(w, db):
    for n in range(3):
        u = User(institution_id=1, email=f"x{n}@mail.apu.edu.my", display_name=f"X{n}", password_hash="-")
        db.add(u); db.flush()
        db.add(LoginFailure(user_id=u.id, stage="password", count=4, ip="198.51.100.23", place="Frankfurt, Germany"))
    db.commit()
    v = w["c"].get("/admin/activity", headers=w["admin"]).json()
    assert v["alerts"] == [{"ip": "198.51.100.23", "place": "Frankfurt, Germany", "tries": 12, "accounts": 3}]
    assert v["counts"]["failed_24h"] == 12


def test_old_guest_visits_are_deleted(w, db):
    ping(w["c"], key="9" * 32)
    db.query(ACT.GuestVisit).update({"last_at": now() - timedelta(days=ACT.GUEST_KEEP_DAYS + 1)}); db.commit()
    w["c"].get("/admin/activity", headers=w["admin"])
    assert db.query(ACT.GuestVisit).count() == 0


def test_switched_off_means_no_recording(w, db, monkeypatch):
    monkeypatch.setattr(ACT, "ENABLED", False)
    assert ping(w["c"], key="8" * 32) == {"ok": False}
    assert w["c"].get("/admin/activity", headers=w["admin"]).status_code == 404
    assert LoginSession is not None
