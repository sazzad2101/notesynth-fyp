"""6 Dec: the administrator's To do, university pages, usage with storage, and the email log (codes and links are
never stored)."""
import pytest
from fastapi.testclient import TestClient

from notesynth import config
from notesynth.api import main as API
from notesynth.db import EmailLog, Institution, User
from notesynth.services import adminviews as AV, mailer, maillog as ML
from signup_helper import lecturer_form, post_lecturer_request, post_signup

PW = "password123"


@pytest.fixture
def w(db, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    AV._cache.update(at=0.0, data=None)
    db.add_all([Institution(name="Asia Pacific University", email_domain="apu.edu.my"),
                Institution(name="University of Dhaka", email_domain="du.ac.bd")]); db.commit()
    c = TestClient(API.app)
    h = lambda r: {"Authorization": f"Bearer {r.json()['token']}"}
    admin = h(post_signup(c, {"email": "admin@apu.edu.my", "name": "Admin", "password": PW}))
    db.query(User).filter(User.email == "admin@apu.edu.my").update({"role": "admin"}); db.commit()
    stu = h(post_signup(c, {"email": "s@mail.apu.edu.my", "name": "Siti", "password": PW}))
    post_signup(c, {"email": "r@du.ac.bd", "name": "Rahim", "password": PW})
    return {"c": c, "admin": admin, "stu": stu}


def test_emails_are_logged_without_codes_or_links(w, db):
    mailer.send("s@mail.apu.edu.my", "482913 is your NoteSynth code", "Your NoteSynth confirmation code is 482913.",
                code="482913")
    mailer.send("s@mail.apu.edu.my", "Reset your NoteSynth password", "Someone asked to reset it.",
                "Choose a new password", "https://notesynth.xyz/?reset=SECRET-TOKEN-123")
    rows = db.query(EmailLog).order_by(EmailLog.id).all()
    assert [r.kind for r in rows] == ["code", "reset"]
    everything = " ".join(r.subject + r.body for r in rows)
    assert "482913" not in everything and "SECRET-TOKEN" not in everything and "?reset=" not in everything
    assert "[code hidden]" in rows[0].body and "[link hidden]" in rows[1].body
    apu = db.query(Institution).filter_by(name="Asia Pacific University").one()
    assert rows[0].institution_id == apu.id
    s = w["c"].get("/admin/emails", headers=w["admin"]).json()
    assert s["universities"][0]["university"] == "Asia Pacific University" and s["universities"][0]["emails"] == 2
    lst = w["c"].get(f"/admin/emails/list?institution_id={apu.id}&kind=reset", headers=w["admin"]).json()
    assert [e["kind_label"] for e in lst] == ["Password reset"]
    one = w["c"].get(f"/admin/emails/{lst[0]['id']}", headers=w["admin"]).json()
    assert "SECRET" not in one["body"]


def test_a_failed_email_is_logged_and_shows_in_to_do(w, db, monkeypatch):
    def boom(msg, to, subject):
        raise OSError("SMTP 421: try again later")
    monkeypatch.setattr(mailer, "_transport", boom)
    with pytest.raises(OSError):
        mailer.send("r@du.ac.bd", "Reset your NoteSynth password", "Someone asked.", "Choose", "https://x/?reset=abc")
    t = w["c"].get("/admin/todo", headers=w["admin"]).json()
    f = t["failed_emails"]
    assert len(f) == 1 and "421" in f[0]["error"] and f[0]["university"] == "University of Dhaka" and f[0]["can_resend"]
    monkeypatch.undo()
    monkeypatch.setattr(config, "MAIL_MODE", "off")
    assert w["c"].post(f"/admin/emails/{f[0]['id']}/resend", headers=w["admin"]).json() == {"sent": True}
    assert w["c"].get("/admin/todo", headers=w["admin"]).json()["failed_emails"] == []


def test_to_do_groups_lecturer_requests_by_university(w, db):
    for e in ("a1@apu.edu.my", "a2@apu.edu.my", "d1@du.ac.bd"):
        assert post_lecturer_request(w["c"], lecturer_form(e)).status_code == 200
    t = w["c"].get("/admin/todo", headers=w["admin"]).json()
    assert [(g["university"], g["waiting"]) for g in t["approvals"]] == [("Asia Pacific University", 2),
                                                                        ("University of Dhaka", 1)]
    assert t["count"] >= 3


def test_storage_and_usage_by_university(w, db):
    uid = db.query(User).filter_by(email="s@mail.apu.edu.my").one().id
    folder = config.UPLOAD_DIR / str(uid)
    folder.mkdir(parents=True)
    (folder / "photo.jpg").write_bytes(b"x" * 5000)
    (config.UPLOAD_DIR / "exports").mkdir()
    (config.UPLOAD_DIR / "exports" / "z.zip").write_bytes(b"y" * 3000)
    v = w["c"].get("/admin/usage/overview", headers=w["admin"]).json()
    parts = {p["name"]: p["bytes"] for p in v["storage"]["parts"]}
    assert parts["Notebook photos & files"] == 5000 and parts["Data exports"] == 3000
    assert v["storage"]["disk"]["total"] > 0 and len(v["history"]) == 1
    apu = next(u for u in v["by_university"] if u["name"] == "Asia Pacific University")
    assert apu["storage"] == 5000 and apu["students"] == 1 and v["universities"] == 2


def test_a_university_page_lists_people_and_classes(w, db):
    iid = db.query(Institution).filter_by(name="Asia Pacific University").one().id
    post_signup(w["c"], {"email": "lec@apu.edu.my", "name": "Dr L", "password": PW, "role": "lecturer"})
    db.query(User).filter_by(email="lec@apu.edu.my").update({"lecturer_status": "approved"}); db.commit()
    v = w["c"].get(f"/admin/universities/{iid}/detail", headers=w["admin"]).json()
    assert [s["email"] for s in v["students"]] == ["s@mail.apu.edu.my"]
    assert [x["name"] for x in v["lecturers"]] == ["Dr L"] and v["lecturers"][0]["status"] == "Verified"
    assert "SECRET" not in str(v)


def test_only_the_admin_sees_these_pages(w):
    for path in ("/admin/todo", "/admin/usage/overview", "/admin/universities/1/detail", "/admin/emails",
                 "/admin/emails/list"):
        assert w["c"].get(path, headers=w["stu"]).status_code == 403, path
        assert w["c"].get(path).status_code == 401, path


def test_kinds_are_recognised():
    assert ML.kind_of("Your NoteSynth lecturer access is approved - activate your account", "") == "activate"
    assert ML.kind_of("123456 is your NoteSynth code", "gave this address as the backup email") == "backup"
    assert ML.kind_of("Your NoteSynth data is ready to download", "") == "export"
    assert ML.kind_of("123456 is your code to delete your NoteSynth account", "") == "deletion"
