"""
Email log (6 Dec 2026): a copy of every email NoteSynth sends, so the administrator can check them in System ->
Emails (and a university's Emails tab) instead of the Brevo website.

  - Recorded by mailer.send() itself, for every email, whether it was sent or failed (with the error).
  - Codes and links are NEVER stored: the 6-digit code, the button's link and any address carrying a token are
    replaced by "[code hidden]" / "[link hidden]" first. Otherwise anyone who could read the log (or a copy of the
    database) could use a password-reset or activation link to take over an account.
  - The "where this request came from" part (IP, place, map) is not kept either.
  - Kept for 90 days, then deleted. A person's entries go when their account is deleted.
  - "Sent" means the email server (Brevo) accepted it. Whether it reached the inbox is known only to Brevo.
"""
import re
import sys
from datetime import timedelta

from sqlalchemy import func, select

KEEP_DAYS = 90

KINDS = {"code": "Sign-up code", "backup": "Backup email code", "verify": "Email confirmation link",
         "reset": "Password reset", "activate": "Lecturer activation", "activated": "Account activated",
         "lecturer": "Lecturer decision", "device": "New sign-in", "export": "Data download link",
         "deletion": "Account deletion", "manual": "Manual verification", "other": "Other"}

_TOKEN_URL = re.compile(r"https?://\S+?(?:[?&](?:reset|verify|activate|login|code|token|join)=|/export/|/passkey/)\S*")


def kind_of(subject: str, body: str) -> str:
    s, b = (subject or "").lower(), (body or "").lower()
    if "delete" in s:
        return "deletion"
    if "is your notesynth code" in s:
        return "backup" if "backup email" in b else "code"
    if "confirm your email" in s:
        return "verify"
    if "reset your" in s:
        return "reset"
    if "activate your account" in s or "lecturer access is approved" in s:
        return "activate"
    if "account is active" in s:
        return "activated"
    if "lecturer request" in s:
        return "lecturer"
    if "new sign-in" in s:
        return "device"
    if "data is ready" in s:
        return "export"
    if "account is confirmed" in s or "verification request" in s:
        return "manual"
    return "other"


def redact(subject: str, body: str, button: str = "", link: str = "", code: str = "") -> tuple[str, str]:
    """The subject and text as kept: no code, no link."""
    if code:
        subject = subject.replace(code, "••••••")
        body = body.replace(code, "[code hidden]")
    if link:
        body = body.replace(link, "[link hidden]")
    body = _TOKEN_URL.sub("[link hidden]", body)
    subject = re.sub(r"\b\d{6}\b", "••••••", subject)
    body = re.sub(r"\b\d{6}\b", "[code hidden]", body)
    if button:
        body += f"\n\n[{button}] [link hidden]" if link else f"\n\n[{button}]"
    return subject[:300], body[:8000]


def record(to: str, subject: str, body: str, button: str = "", link: str = "", code: str = "",
           status: str = "sent", error: str = "") -> None:
    """Called by mailer.send(). Never stops an email from being sent: any problem here is only printed."""
    try:
        from ..db import EmailLog, SessionLocal, User
        subj, text = redact(subject, body, button, link, code)
        to_l = (to or "").strip().lower()
        with SessionLocal() as db:
            u = db.scalar(select(User).where((User.email == to_l) | (User.backup_email == to_l)).limit(1))
            inst = u.institution_id if u else None
            if inst is None:
                from .auth import institution_for_email
                i = institution_for_email(db, to_l)
                inst = i.id if i else None
            db.add(EmailLog(to_addr=to_l[:320], subject=subj, kind=kind_of(subject, body), status=status,
                            error=(error or "")[:300], body=text, user_id=u.id if u else None, institution_id=inst))
            db.commit()
    except Exception as e:                                    # the log must never break sending
        print(f"NoteSynth: email log not written: {type(e).__name__}: {e}", file=sys.stderr)


# ------------------------------------------------------------------ reading it (administrator only)
def _admin(actor):
    from .admin import require_admin
    require_admin(actor)


def _prune(db):
    from ..db import EmailLog, now
    db.query(EmailLog).filter(EmailLog.at < now() - timedelta(days=KEEP_DAYS)).delete()
    db.commit()


def _row(r, names=None):
    return {"id": r.id, "at": r.at.isoformat(), "to": r.to_addr, "subject": r.subject, "kind": r.kind,
            "kind_label": KINDS.get(r.kind, "Other"), "status": r.status, "error": r.error,
            "institution_id": r.institution_id, "university": (names or {}).get(r.institution_id, "No university"),
            "handled": r.handled, "can_resend": r.status == "failed" and not r.handled and r.kind in RESENDABLE}


def summary(db, actor) -> dict:
    """System -> Emails, first view: one row per university with its counts (busiest first)."""
    from ..db import EmailLog, Institution
    _admin(actor)
    _prune(db)
    names = {i.id: i.name for i in db.scalars(select(Institution))}
    from sqlalchemy import case
    rows = db.execute(select(EmailLog.institution_id, func.count(), func.max(EmailLog.at),
                             func.sum(case((EmailLog.status == "failed", 1), else_=0)))
                      .group_by(EmailLog.institution_id)).all()
    out = [{"institution_id": i, "university": names.get(i, "No university"), "emails": n,
            "last": last.isoformat() if last else None, "failed": int(f or 0)} for i, n, last, f in rows]
    out.sort(key=lambda r: -r["emails"])
    total = sum(r["emails"] for r in out)
    return {"universities": out, "total": total, "failed": sum(r["failed"] for r in out), "keep_days": KEEP_DAYS}


def listing(db, actor, institution_id=None, kind="", status="", q="", limit=300) -> list[dict]:
    """The emails of one university (institution_id 0 = no university), newest first."""
    from ..db import EmailLog, Institution
    _admin(actor)
    _prune(db)
    names = {i.id: i.name for i in db.scalars(select(Institution))}
    stmt = select(EmailLog).order_by(EmailLog.at.desc()).limit(limit)
    if institution_id is not None:
        stmt = stmt.where(EmailLog.institution_id.is_(None) if institution_id == 0
                          else EmailLog.institution_id == institution_id)
    if kind:
        stmt = stmt.where(EmailLog.kind == kind)
    if status:
        stmt = stmt.where(EmailLog.status == status)
    if q:
        stmt = stmt.where(EmailLog.to_addr.contains(q.strip().lower()))
    return [_row(r, names) for r in db.scalars(stmt)]


def failed_waiting(db, actor) -> list[dict]:
    """To do: failed emails not yet sent again or dismissed (last 7 days)."""
    from ..db import EmailLog, Institution, now
    _admin(actor)
    names = {i.id: i.name for i in db.scalars(select(Institution))}
    return [_row(r, names) for r in db.scalars(
        select(EmailLog).where(EmailLog.status == "failed", EmailLog.handled.is_(False),
                               EmailLog.at >= now() - timedelta(days=7)).order_by(EmailLog.at.desc()))]


def one(db, actor, log_id: int) -> dict:
    from ..db import EmailLog, Institution
    from . import NotFound
    _admin(actor)
    r = db.get(EmailLog, log_id)
    if not r:
        raise NotFound("No such email.")
    names = {i.id: i.name for i in db.scalars(select(Institution))}
    return {**_row(r, names), "body": r.body}


RESENDABLE = ("code", "reset", "activate")


def resend(db, actor, log_id: int) -> dict:
    """Send again: a fresh email of the same kind (codes and links were never stored, so a new one is made)."""
    from ..db import EmailLog, User
    from . import Invalid, NotFound
    _admin(actor)
    r = db.get(EmailLog, log_id)
    if not r:
        raise NotFound("No such email.")
    if r.kind not in RESENDABLE:
        raise Invalid("This kind of email can't be sent again from here - ask the person to try again.")
    u = db.get(User, r.user_id) if r.user_id else None
    if r.kind == "code":
        if not u or u.email_verified:
            raise Invalid("That account is already confirmed (or no longer exists).")
        from . import accountmail as AM
        AM.send_code(db, u)
    elif r.kind == "reset":
        from . import accountmail as AM
        AM.request_reset(db, r.to_addr)
    else:
        from . import lecturersignup as LS
        if not u:
            raise Invalid("That account no longer exists.")
        LS.send_activation(db, u)
    r.handled = True
    db.commit()
    return {"sent": True}


def dismiss(db, actor, log_id: int) -> dict:
    from ..db import EmailLog
    _admin(actor)
    r = db.get(EmailLog, log_id)
    if r:
        r.handled = True
        db.commit()
    return {"dismissed": True}


def forget_person(db, user) -> None:
    """Account deletion: their emails leave the log too."""
    from ..db import EmailLog
    db.query(EmailLog).filter((EmailLog.user_id == user.id) | (EmailLog.to_addr == (user.email or "").lower())
                              | (EmailLog.to_addr == (getattr(user, "backup_email", "") or "").lower())).delete(
        synchronize_session=False)
