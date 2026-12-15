"""
The administrator account must be protected by more than a password (18 Nov 2026, security fix).

The administrator approves lecturers, sees every user's devices and IP addresses, and can sign people out - so a
guessed or reused password alone must not be enough. Until the administrator turns on two-step verification
(authenticator app) or adds a passkey, the account can only use its own Profile & security (to set one up) and
sign out; every administrator page is refused.

On by default wherever REQUIRE_EMAIL_VERIFICATION is on (the real server); off on the Mac for demos. Force it either
way with NOTESYNTH_ADMIN_NEEDS_2FA=1 / 0 in .env.
"""
import os

from sqlalchemy import func, select

from .. import config
from ..db import Passkey, User


def required() -> bool:
    v = os.getenv("NOTESYNTH_ADMIN_NEEDS_2FA", "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return bool(config.REQUIRE_EMAIL_VERIFICATION)


def needs_protection(db, u: User) -> bool:
    """True for an administrator with neither two-step verification nor a passkey (when this rule is on)."""
    if u.role != "admin" or not required():
        return False
    from . import security as SEC
    if SEC.is_enabled(db, u):
        return False
    return not db.scalar(select(func.count()).select_from(Passkey).where(Passkey.user_id == u.id))


ALLOWED = ("/me", "/auth/")          # their own account and sign-out; nothing an administrator can do to others
MESSAGE = ("Protect the administrator account first: turn on two-step verification or add a passkey in Profile & "
           "security.")


def check(db, u: User, path: str) -> None:
    if needs_protection(db, u) and not (path == "/me" or path.startswith("/me/") or path.startswith(ALLOWED[1])):
        from . import NotAllowed
        raise NotAllowed(MESSAGE)
