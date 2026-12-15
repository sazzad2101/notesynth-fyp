"""
Lecturer sign-up (16 Nov 2026): Create account -> Lecturer access.

  1. The form: university email, a backup email (Gmail, Outlook ...) confirmed with a 6-digit code, full name,
     school or department, classes taught (optional) and a photo of the staff ID card. No password yet, and the
     robot check comes before "Send request". The account is created as a waiting request that can't sign in.
  2. The administrator, or a verified lecturer at the same university, approves or declines it (as before).
  3. Approved: an activation link is emailed to BOTH addresses. It works once, for 7 days. It opens "Choose your
     password"; saving it activates the account and signs the lecturer in. "Your account is active" then goes to
     both addresses. Declined: both addresses are told (with the reason, if one was given).
  4. Link lost or expired: "Forgot password?" with the university email sends a new activation link (approved
     requests only), and the person who approved it can resend it from Lecturer requests.

The old route (a student account page "Request lecturer access", with a password) is closed. Accounts made that
way before 16 Nov keep working: they already have a password, so they never need activating.

The backup-email code is not stored: the browser keeps a signed ticket (15 minutes) holding a keyed hash of the code.
"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select

from .. import config
from ..db import EmailToken, Institution, User, now
from . import Invalid, NotAllowed

NO_PASSWORD = "!activate"           # password_hash of a request that hasn't been activated (bcrypt never matches it)
CODE_MINUTES = 15
LINK_DAYS = 7


def needs_activation(u: User | None) -> bool:
    return bool(u and u.role == "lecturer" and (u.password_hash or "").startswith("!"))


def _clean(e: str) -> str:
    return (e or "").strip().lower()


def _looks_like_email(e: str) -> bool:
    return "@" in e and "." in e.rsplit("@", 1)[-1] and " " not in e


# ---------------------------------------------------------------- the backup email's code
def _code_hash(code: str, backup: str) -> str:
    return hashlib.sha256(f"backup:{code}:{backup}:{config.JWT_SECRET}".encode()).hexdigest()


def make_ticket(backup: str, code: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=CODE_MINUTES)
    return jwt.encode({"typ": "backup", "be": _clean(backup), "h": _code_hash(code, _clean(backup)), "exp": exp},
                      config.JWT_SECRET, algorithm="HS256")


def check_form_email(db, email: str, backup: str) -> None:
    """Checked before a code is sent, so nobody gets a code for a request that can't go through."""
    from .auth import _note_unknown_domain, institution_for_signup
    email, backup = _clean(email), _clean(backup)
    if not _looks_like_email(email):
        raise Invalid("That university email doesn't look like an email address.")
    if not _looks_like_email(backup):
        raise Invalid("That backup email doesn't look like an email address.")
    if backup == email:
        raise Invalid("Use a different address for the backup email - a personal one such as Gmail or Outlook.")
    if institution_for_signup(db, email) is None:
        _note_unknown_domain(db, email)
        raise NotAllowed("Use your university email. This university isn't on NoteSynth yet - "
                         "we've noted the request, and the administrator will review it.")
    _existing_check(db, email)


def _existing_check(db, email):
    u = db.scalar(select(User).where(User.email == email))
    if u is None or (needs_activation(u) and u.lecturer_status == "declined"):
        return u                                   # free, or a declined request that may be sent again
    if needs_activation(u) and u.lecturer_status == "pending":
        raise Invalid("A lecturer request for this email is already waiting for approval.")
    if needs_activation(u):
        raise Invalid("This request was already approved. Open the activation link we emailed you, or use "
                      "\"Forgot password?\" on the sign-in page to get a new one.")
    raise Invalid("An account with this email already exists - sign in instead.")


def send_backup_code(db, email: str, backup: str, ctx: dict | None = None) -> dict:
    from .accountmail import _deliver
    check_form_email(db, email, backup)
    code = f"{secrets.randbelow(10 ** 6):06d}"
    _deliver(_clean(backup), f"{code} is your NoteSynth code",
             f"Hi,\n\nSomeone (hopefully you) is asking for lecturer access on NoteSynth with the university email "
             f"{_clean(email)}, and gave this address as the backup email. Your code is {code}.\n\nType it on the "
             f"request form. It works for {CODE_MINUTES} minutes. If this wasn't you, you can ignore this email.",
             code=code, ctx=ctx)
    out = {"sent": True, "ticket": make_ticket(backup, code)}
    if config.DEV_SHOW_EMAIL_LINKS:               # testing on this computer without an email server
        out["dev_code"] = code
    return out


def check_backup_code(backup: str, ticket: str, code: str) -> None:
    from . import limits as LIM
    backup = _clean(backup)
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    who = "backup:" + backup
    LIM.check("code-email", who, "Too many wrong codes.")
    try:
        d = jwt.decode(ticket or "", config.JWT_SECRET, algorithms=["HS256"])
        if d.get("typ") != "backup" or d.get("be") != backup:
            raise ValueError
    except jwt.ExpiredSignatureError:
        raise Invalid("The backup email code has expired. Press \"Send code\" again.")
    except (jwt.PyJWTError, ValueError):
        raise Invalid("Confirm the backup email first: press \"Send code\" and type the code we email you.")
    if len(code) != 6 or not secrets.compare_digest(d["h"], _code_hash(code, backup)):
        LIM.note("code-email", who)
        raise Invalid("That backup email code isn't right. Check the newest email from NoteSynth.")
    LIM.forget("code-email", who)


# ---------------------------------------------------------------- the request
def create_request(db, email: str, name: str, department: str, teaches: str, backup: str) -> User:
    """A waiting lecturer request: no password, can't sign in. A declined, never-activated request for the same
    email is replaced (the person may ask again)."""
    from .auth import institution_for_signup
    email, backup = _clean(email), _clean(backup)
    if not (name or "").strip():
        raise Invalid("Please give your name.")
    if not (department or "").strip():
        raise Invalid("Please give your school or department.")
    check_form_email(db, email, backup)
    inst = institution_for_signup(db, email)
    u = _existing_check(db, email)
    if u is None:
        u = User(email=email, institution_id=inst.id, role="lecturer")
        db.add(u)
    u.display_name, u.password_hash = name.strip()[:200], NO_PASSWORD
    u.lecturer_status, u.decided_by, u.decided_at, u.decline_reason = "pending", None, None, ""
    u.department, u.teaches = department.strip()[:200], (teaches or "").strip()[:300]
    u.profile_url, u.backup_email, u.email_verified = "", backup, False
    db.commit()
    return u


# ---------------------------------------------------------------- emails to both addresses
def _both(u: User) -> list[str]:
    return [a for a in dict.fromkeys([u.email, _clean(u.backup_email)]) if a]


def _uni(db, u):
    i = db.get(Institution, u.institution_id)
    return i.name if i else "your university"


def _mail_both(u, subject, body, button="", link="", ctx=None):
    from .accountmail import _deliver
    for to in _both(u):
        _deliver(to, subject, body, button, link, ctx=ctx)


def send_activation(db, u: User) -> dict:
    """Approved: a new single-use link (7 days) to both addresses. Older unused links stop working."""
    if not needs_activation(u) or u.lecturer_status != "approved":
        raise Invalid("This account doesn't need activating.")
    _retire_links(db, u)
    tok = secrets.token_urlsafe(32)
    from .accountmail import _hash
    db.add(EmailToken(user_id=u.id, purpose="activate", token_hash=_hash(tok),
                      expires_at=now() + timedelta(days=LINK_DAYS)))
    db.commit()
    link = f"{config.UI_URL.rstrip('/')}/?activate={tok}"
    _mail_both(u, "Your NoteSynth lecturer access is approved - activate your account",
               f"Hello {u.display_name},\n\nYour request for lecturer access at {_uni(db, u)} has been approved. "
               f"Choose your password to activate your account.\n\nThe link works once and expires in {LINK_DAYS} "
               f"days. It was sent to your university email and your backup email ({' and '.join(_both(u))}); use "
               "either one.\n\nIf you didn't ask for lecturer access, ignore this email and nothing happens.",
               "Activate my account", link)
    out = {"sent": True, "to": _both(u)}
    if config.DEV_SHOW_EMAIL_LINKS:
        out["dev_link"] = link
    return out


def send_declined(db, u: User) -> None:
    why = f"\n\nThe reason given: {u.decline_reason}" if u.decline_reason else ""
    _mail_both(u, "Your NoteSynth lecturer request wasn't approved",
               f"Hi {u.display_name},\n\nYour request for lecturer access at {_uni(db, u)} wasn't approved.{why}"
               "\n\nIf you think this is a mistake, you can send a new request from Create account -> Lecturer "
               "access, or contact the NoteSynth administrator.")


def _retire_links(db, u):
    for r in db.scalars(select(EmailToken).where(EmailToken.user_id == u.id, EmailToken.purpose == "activate",
                                                 EmailToken.used_at.is_(None))):
        r.used_at = now()


def after_decision(db, u: User) -> dict:
    """Called once an approval or decline is saved. Only for requests made the new way (no password yet)."""
    if not needs_activation(u):
        return {}
    if u.lecturer_status == "approved":
        try:
            return {"activation": send_activation(db, u)}
        except Exception as e:                    # the decision stands; "Resend activation link" can retry
            return {"activation": {"sent": False, "error": f"The activation email couldn't be sent ({e})."}}
    _retire_links(db, u)
    db.commit()
    try:
        send_declined(db, u)
    except Exception:
        pass
    return {}


# ---------------------------------------------------------------- the link
def _row(db, tok: str) -> EmailToken:
    from .accountmail import _hash, _naive
    row = db.scalar(select(EmailToken).where(EmailToken.token_hash == _hash(tok or ""), EmailToken.purpose == "activate"))
    if not row or row.used_at is not None or _naive(row.expires_at) < _naive(now()):
        raise Invalid("This activation link has expired or was already used. On the sign-in page, press "
                      "\"Forgot password?\" and type your university email - we'll send a new link to both addresses.")
    u = db.get(User, row.user_id)
    if not needs_activation(u) or u.lecturer_status != "approved":
        raise Invalid("This activation link no longer works.")
    return row


def check_activation(db, tok: str) -> dict:
    u = db.get(User, _row(db, tok).user_id)
    return {"email": u.email, "name": u.display_name, "university": _uni(db, u)}


def activate(db, tok: str, password: str, ctx: dict | None = None) -> User:
    from .auth import hash_password
    if len(password or "") < 8:
        raise Invalid("Use a password of at least 8 characters.")
    row = _row(db, tok)
    u = db.get(User, row.user_id)
    u.password_hash, u.password_changed_at, u.email_verified = hash_password(password), now(), True
    row.used_at = now()
    _retire_links(db, u)
    db.commit()
    try:
        _mail_both(u, "Your NoteSynth account is active",
                   f"Hi {u.display_name},\n\nYour lecturer account ({u.email}) is now active, and you can sign in "
                   "with your university email and the password you chose.\n\nIf this wasn't you, press \"Forgot "
                   "password?\" on the sign-in page straight away and tell the NoteSynth administrator.", ctx=ctx)
    except Exception:
        pass
    return u


def login_message(u: User) -> str:
    """Why a request that isn't activated yet can't sign in."""
    if u.lecturer_status == "pending":
        return ("Your lecturer request is waiting for approval. Once it's approved, we'll email an activation link to "
                "your university and backup email addresses.")
    if u.lecturer_status == "approved":
        return ("Your lecturer request was approved - open the activation link we emailed you to choose your password. "
                "Lost it? Press \"Forgot password?\" for a new one.")
    return "Your lecturer request wasn't approved. You can send a new request from Create account -> Lecturer access."
