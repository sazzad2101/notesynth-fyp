"""16 Nov: Create account -> Lecturer access. A request with a backup email (confirmed by a code) and no password;
the administrator or a verified lecturer at the same university approves it; the activation link goes to both
addresses, works once for 7 days, and choosing a password activates the account and signs in."""
import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from notesynth import config
from notesynth.api import main as API
from notesynth.db import EmailToken, Institution, User, now
from notesynth.services import lecturersignup as LS, mailer
from signup_helper import lecturer_form, post_lecturer_request, post_signup

PW = "password123"


@pytest.fixture
def w(db, monkeypatch):
    monkeypatch.setattr(config, "DEV_SHOW_EMAIL_LINKS", True)          # the replies carry the code / link
    mailer.SENT.clear()
    db.add_all([Institution(name="Asia Pacific University", email_domain="apu.edu.my"),
                Institution(name="Universiti Malaya", email_domain="um.edu.my")]); db.commit()
    c = TestClient(API.app)
    h = lambda r: {"Authorization": f"Bearer {r.json()['token']}"}
    admin = h(post_signup(c, {"email": "admin@apu.edu.my", "name": "Admin", "password": PW}))
    db.query(User).filter(User.email == "admin@apu.edu.my").update({"role": "admin"})
    vet = h(post_signup(c, {"email": "vet@apu.edu.my", "name": "Vet", "password": PW, "role": "lecturer"}))
    um = h(post_signup(c, {"email": "um@um.edu.my", "name": "UM", "password": PW, "role": "lecturer"}))
    db.query(User).filter(User.email.in_(["vet@apu.edu.my", "um@um.edu.my"])).update({"lecturer_status": "approved"})
    db.commit()
    mailer.SENT.clear()
    return {"c": c, "admin": admin, "vet": vet, "um": um}


def _request(c, email="new@apu.edu.my", backup="dr.new@gmail.com"):
    r = c.post("/auth/signup/lecturer/backup-code", json={"email": email, "backup_email": backup})
    assert r.status_code == 200, r.text
    form = {**lecturer_form(email, "Dr New", backup=backup), "backup_ticket": r.json()["ticket"],
            "backup_code": r.json()["dev_code"]}
    return post_lecturer_request(c, form)


def _link_token(to):
    text = next(t for a, s, t in reversed(mailer.SENT) if a == to and "is approved" in s)
    return re.search(r"activate=([\w-]+)", text).group(1)


def test_the_whole_way_from_request_to_signed_in(w, db):
    c = w["c"]
    r = _request(c)
    assert r.status_code == 200 and r.json() == {"request_sent": True, "email": "new@apu.edu.my",
                                                 "backup_email": "dr.new@gmail.com"}
    assert mailer.SENT[0][0] == "dr.new@gmail.com" and "is your NoteSynth code" in mailer.SENT[0][1]
    u = db.query(User).filter_by(email="new@apu.edu.my").one()
    assert u.lecturer_status == "pending" and u.password_hash == LS.NO_PASSWORD and u.staff_id_image
    # waiting: can't sign in, with a clear reason
    r = c.post("/auth/login", json={"email": "new@apu.edu.my", "password": "anything123"})
    assert r.status_code == 403 and "waiting for approval" in r.text
    # the reviewer sees the backup email and that it isn't activated
    req = next(x for x in c.get("/lecturer-requests", headers=w["vet"]).json()["pending"] if x["id"] == u.id)
    assert req["backup_email"] == "dr.new@gmail.com" and req["not_activated"] is True
    # a verified colleague approves -> the link goes to both addresses
    mailer.SENT.clear()
    r = c.post(f"/lecturer-requests/{u.id}", json={"approve": True}, headers=w["vet"])
    assert r.status_code == 200 and r.json()["activation"]["to"] == ["new@apu.edu.my", "dr.new@gmail.com"]
    assert sorted(a for a, s, t in mailer.SENT) == ["dr.new@gmail.com", "new@apu.edu.my"]
    tok = _link_token("new@apu.edu.my")
    assert tok == _link_token("dr.new@gmail.com")                     # one link, sent twice
    r = c.post("/auth/login", json={"email": "new@apu.edu.my", "password": "anything123"})
    assert r.status_code == 403 and "activation link" in r.text
    # the link: who it's for, then choose a password -> signed in
    assert c.get(f"/auth/activate/{tok}").json()["email"] == "new@apu.edu.my"
    assert c.post("/auth/activate", json={"token": tok, "password": "short"}).status_code == 400
    mailer.SENT.clear()
    r = c.post("/auth/activate", json={"token": tok, "password": "my-new-pass"})
    assert r.status_code == 200 and r.json()["user"]["lecturer_status"] == "approved"
    assert c.get("/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).status_code == 200
    assert sorted(a for a, s, t in mailer.SENT if "is active" in s) == ["dr.new@gmail.com", "new@apu.edu.my"]
    # the link works once; signing in with the new password works
    assert c.post("/auth/activate", json={"token": tok, "password": "another-pass"}).status_code == 400
    assert c.get(f"/auth/activate/{tok}").status_code == 400
    assert "token" in c.post("/auth/login", json={"email": "new@apu.edu.my", "password": "my-new-pass"}).json()
    db.expire_all()
    assert db.get(User, u.id).email_verified and db.get(User, u.id).staff_id_image == ""


def test_the_backup_email_code_is_checked(w, db):
    c = w["c"]
    r = c.post("/auth/signup/lecturer/backup-code", json={"email": "new@apu.edu.my", "backup_email": "dr.new@gmail.com"})
    good = {**lecturer_form("new@apu.edu.my", backup="dr.new@gmail.com"), "backup_ticket": r.json()["ticket"]}
    wrong = "000000" if r.json()["dev_code"] != "000000" else "111111"
    assert "isn't right" in post_lecturer_request(c, {**good, "backup_code": wrong}).text
    other = lecturer_form("new@apu.edu.my", backup="someone.else@gmail.com")      # ticket for another address
    assert "Confirm the backup email" in post_lecturer_request(c, {**other, "backup_ticket": good["backup_ticket"]}).text
    assert "Confirm the backup email" in post_lecturer_request(c, {**good, "backup_ticket": ""}).text
    assert db.query(User).filter_by(email="new@apu.edu.my").count() == 0
    assert post_lecturer_request(c, {**good, "backup_code": r.json()["dev_code"]}).status_code == 200


def test_form_rules_are_checked_before_a_code_is_sent(w, db):
    c = w["c"]
    send = lambda e, b: c.post("/auth/signup/lecturer/backup-code", json={"email": e, "backup_email": b})
    assert "different address" in send("new@apu.edu.my", "new@apu.edu.my").text
    assert "isn't on NoteSynth" in send("x@nowhere-uni.edu", "x@gmail.com").text
    assert "already exists" in send("vet@apu.edu.my", "v@gmail.com").text
    assert "doesn't look like" in send("new@apu.edu.my", "not-an-email").text
    assert mailer.SENT == []
    _request(c)
    assert "already waiting" in send("new@apu.edu.my", "x@gmail.com").text
    # no password field any more, and no staff profile link
    assert "password" not in lecturer_form("a@apu.edu.my") and "profile_url" not in lecturer_form("a@apu.edu.my")


def test_who_can_approve_is_unchanged(w, db):
    c = w["c"]
    _request(c)
    nid = db.query(User).filter_by(email="new@apu.edu.my").one().id
    assert c.post(f"/lecturer-requests/{nid}", json={"approve": True}, headers=w["um"]).status_code == 403
    assert c.post(f"/lecturer-requests/{nid}", json={"approve": True}, headers=w["admin"]).status_code == 200


def test_declined_requests_are_told_and_may_ask_again(w, db):
    c = w["c"]
    _request(c)
    nid = db.query(User).filter_by(email="new@apu.edu.my").one().id
    mailer.SENT.clear()
    c.post(f"/lecturer-requests/{nid}", json={"approve": False, "reason": "Not on the staff list"}, headers=w["admin"])
    told = [(a, t) for a, s, t in mailer.SENT if "wasn't approved" in s]
    assert sorted(a for a, t in told) == ["dr.new@gmail.com", "new@apu.edu.my"] and "Not on the staff list" in told[0][1]
    r = c.post("/auth/login", json={"email": "new@apu.edu.my", "password": "anything123"})
    assert r.status_code == 403 and "wasn't approved" in r.text
    assert _request(c, backup="second@outlook.com").status_code == 200           # a new request replaces it
    db.expire_all()
    u = db.get(User, nid)
    assert u.lecturer_status == "pending" and u.backup_email == "second@outlook.com" and u.decline_reason == ""


def test_lost_or_expired_links(w, db):
    c = w["c"]
    _request(c)
    u = db.query(User).filter_by(email="new@apu.edu.my").one()
    c.post(f"/lecturer-requests/{u.id}", json={"approve": True}, headers=w["admin"])
    first = _link_token("dr.new@gmail.com")
    # "Forgot password?" sends a new activation link to both; the older one stops working
    mailer.SENT.clear()
    assert c.post("/auth/forgot", json={"email": "new@apu.edu.my"}).status_code == 200
    assert sorted(a for a, s, t in mailer.SENT) == ["dr.new@gmail.com", "new@apu.edu.my"]
    second = _link_token("new@apu.edu.my")
    assert second != first and c.get(f"/auth/activate/{first}").status_code == 400
    # the reviewer can resend it too (not someone at another university)
    assert c.post(f"/lecturer-requests/{u.id}/resend-activation", headers=w["um"]).status_code == 403
    assert c.post(f"/lecturer-requests/{u.id}/resend-activation", headers=w["vet"]).json()["sent"]
    third = _link_token("new@apu.edu.my")
    # 7 days, then it expires
    db.query(EmailToken).filter(EmailToken.purpose == "activate").update({"expires_at": now() - timedelta(minutes=1)})
    db.commit()
    r = c.get(f"/auth/activate/{third}")
    assert r.status_code == 400 and "Forgot password" in r.text
    # a waiting request gets nothing from "Forgot password?"
    mailer.SENT.clear()
    _request(c, "other@apu.edu.my", "other@gmail.com")
    mailer.SENT.clear()
    c.post("/auth/forgot", json={"email": "other@apu.edu.my"})
    assert mailer.SENT == []


def test_an_approval_taken_back_stops_the_link(w, db):
    c = w["c"]
    _request(c)
    nid = db.query(User).filter_by(email="new@apu.edu.my").one().id
    c.post(f"/lecturer-requests/{nid}", json={"approve": True}, headers=w["admin"])
    tok = _link_token("new@apu.edu.my")
    c.post(f"/lecturer-requests/{nid}", json={"approve": False}, headers=w["admin"])
    assert c.post("/auth/activate", json={"token": tok, "password": "my-new-pass"}).status_code == 400


def test_lecturers_from_before_keep_working(w, db):
    """Requests made the old way already have a password: approving them sends no activation email."""
    from notesynth.services import auth
    old = auth.signup(db, "old@apu.edu.my", "Dr Old", PW, "lecturer")
    mailer.SENT.clear()
    r = w["c"].post(f"/lecturer-requests/{old.id}", json={"approve": True}, headers=w["admin"])
    assert r.status_code == 200 and "activation" not in r.json() and mailer.SENT == []
    assert "token" in w["c"].post("/auth/login", json={"email": "old@apu.edu.my", "password": PW}).json()
