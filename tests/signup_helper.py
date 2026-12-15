"""Sign up through the API in tests.

Lecturers (16 Nov): Create account -> Lecturer access sends a request with a backup email (confirmed with a code)
and a staff ID photo, and no password. Tests that just need a lecturer who can sign in pass a "password": the
helper sends the request, then gives the account that password directly (as if the activation link had been used,
without approving it) and signs in, so the result looks like the sign-up reply tests have always used."""
import io

CODE = "123456"


def ui(headers: dict | None = None, **more) -> dict:
    """Headers as the NoteSynth interface sends them (18 Nov): visitor details are believed only with its key."""
    from notesynth.services.clientip import internal_key
    return {**(headers or {}), **more, "X-NS-Internal": internal_key()}


def staff_id_png() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), (40, 90, 160)).save(buf, "PNG")
    return buf.getvalue()


def lecturer_form(email: str, name: str = "Dr Test", department: str = "School of Computing", teaches: str = "",
                  backup: str = "", **extra) -> dict:
    """The fields of a valid request, with a backup-email ticket for CODE (the code isn't emailed in tests)."""
    from notesynth.services import lecturersignup as LS
    backup = backup or ("backup." + email.split("@")[0] + "@gmail.com")
    return {"email": email, "name": name, "department": department, "teaches": teaches, "backup_email": backup,
            "backup_ticket": LS.make_ticket(backup, CODE), "backup_code": CODE, **extra}


def post_lecturer_request(c, form: dict, photo: bool = True):
    files = {"staff_id": ("id.png", staff_id_png(), "image/png")} if photo else None
    return c.post("/auth/signup/lecturer", data=form, files=files)


def post_signup(c, payload: dict):
    if payload.get("role") == "lecturer":
        extra = {k: v for k, v in payload.items() if k in ("captcha",)}
        r = post_lecturer_request(c, lecturer_form(payload["email"], payload.get("name") or "Dr Test",
                                                   payload.get("department") or "School of Computing",
                                                   payload.get("teaches") or "", **extra))
        if r.status_code != 200 or not payload.get("password"):
            return r
        from notesynth.db import SessionLocal, User
        from notesynth.services.auth import hash_password
        with SessionLocal() as s:
            s.query(User).filter(User.email == payload["email"].strip().lower()).update(
                {"password_hash": hash_password(payload["password"]), "email_verified": True})
            s.commit()
        return c.post("/auth/login", json={"email": payload["email"], "password": payload["password"]})
    return c.post("/auth/signup", json=payload)
