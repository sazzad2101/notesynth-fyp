"""
Activity (16 Nov 2026) - the system administrator's view of who is using NoteSynth, for security and support.

  Active users    registered users with a device active in the last ACTIVE_MINUTES (one row per device)
  Guest activity  visitors who aren't signed in - on the home page, creating an account, signing in - each with an
                  anonymous label ("Guest 4F2A") made from their browser's device id; if they then sign up or sign
                  in, the visit shows who they became
  Past activity   earlier sign-ins and devices (90 days), failed sign-ins (30 days) and guest visits (30 days)
  Alerts          one IP address with many wrong passwords on several accounts in the last hour

Only sign-in and visit details are used (device, browser, IP, approximate place, time zone, times) - never anyone's
notes, questions or chats. Registered users' details come from Profile & security -> Devices (services/sessions.py,
already recorded). Guest visits are new: the interface reports the page a signed-out visitor is on about once a
minute (ui/activity.py). Guest visits are deleted after GUEST_KEEP_DAYS.

MODULAR - to switch it off, set NOTESYNTH_ACTIVITY=off (no page, no guest recording). To remove it completely:
  1. delete notesynth/services/activity.py, notesynth/api/activity_routes.py, notesynth/ui/activity.py and
     tests/test_activity.py;
  2. delete the lines marked "Activity (16 Nov)" in notesynth/api/main.py, notesynth/ui/app.py,
     notesynth/ui/admin.py, notesynth/ui/common.py (PAGE_NAMES) and notesynth/ui/pagehelp.py;
  3. optionally drop the table guest_visits. Nothing else depends on it.
"""
import hashlib
import os
import threading
import time
from datetime import datetime, timedelta

from sqlalchemy import DateTime, Integer, String, func, select
from sqlalchemy.orm import Mapped, mapped_column

from ..db import Base, LoginFailure, LoginSession, User, now
from . import NotAllowed, NotFound
from . import sessions as SS

ENABLED = os.getenv("NOTESYNTH_ACTIVITY", "on").lower() not in ("0", "off", "false", "no")
ACTIVE_MINUTES = 15            # a signed-in device counts as online if active this recently
GUEST_ONLINE_MINUTES = 5       # a guest counts as online if their page reported in this recently (every ~60 s)
VISIT_GAP = timedelta(minutes=30)   # a guest back after this long is a new visit
GUEST_KEEP_DAYS = 30
PAST_SIGNIN_DAYS = 90
ALERT_WINDOW = timedelta(hours=1)
ALERT_TRIES, ALERT_ACCOUNTS = 10, 3
NEW_VISITS_PER_IP_HOUR = 30    # a script opening the home page over and over can't fill the table
PAGES = ("Home page", "Sign in", "Create account", "Check your email", "Forgot password", "Choose a new password",
         "Two-step verification", "Join link", "Lecturer access request", "Activate account")


class GuestVisit(Base):
    """One visit by someone who isn't signed in (16 Nov). Kept GUEST_KEEP_DAYS."""
    __tablename__ = "guest_visits"
    id: Mapped[int] = mapped_column(primary_key=True)
    visitor_key: Mapped[str] = mapped_column(String(64), index=True)   # hash of the browser's device id
    page: Mapped[str] = mapped_column(String(60), default="")         # the page they're on now
    path: Mapped[str] = mapped_column(String(400), default="")        # pages seen in this visit, "Home page → Sign in"
    ip: Mapped[str] = mapped_column(String(64), default="")
    user_agent: Mapped[str] = mapped_column(String(500), default="")
    device: Mapped[str] = mapped_column(String(120), default="")
    device_type: Mapped[str] = mapped_column(String(20), default="")
    time_zone: Mapped[str] = mapped_column(String(64), default="")
    place: Mapped[str] = mapped_column(String(200), default="")
    pings: Mapped[int] = mapped_column(Integer, default=1)
    first_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)


_new_visits: dict[str, list[float]] = {}
_lock = threading.Lock()


def _ensure_table(db):
    """The table is made the first time it's needed, so nothing outside this file has to know about it."""
    GuestVisit.__table__.create(db.get_bind(), checkfirst=True)


def _naive(dt):
    return dt.replace(tzinfo=None) if dt is not None and dt.tzinfo else dt


def _iso(dt):
    return SS._iso(dt)


def _label(key: str) -> str:
    return "Guest " + (key[:4].upper() if key else "????")


def _need_admin(user: User):
    if not ENABLED:
        raise NotFound("Activity is switched off.")
    if user.role != "admin":
        raise NotAllowed("Only the system administrator can see activity.")


# ------------------------------------------------------------------ guests (called by the interface)
def guest_ping(db, ctx: dict, page: str) -> dict:
    """A signed-out visitor's page reporting in. ctx: sessions.context(...) of the request (key = hashed device id).
    Same visitor within VISIT_GAP: the same visit, with the page added to its path."""
    if not ENABLED or not ctx.get("key"):
        return {"ok": False}
    _ensure_table(db)
    page = page if page in PAGES else "Home page"
    t = now()
    v = db.scalar(select(GuestVisit).where(GuestVisit.visitor_key == ctx["key"])
                  .order_by(GuestVisit.last_at.desc()).limit(1))
    if v is not None and _naive(t) - _naive(v.last_at) <= VISIT_GAP:
        if page != v.page:
            v.path = (f"{v.path} → {page}" if v.path else page)[-400:]
            v.page = page
        v.last_at, v.pings = t, (v.pings or 0) + 1
        if ctx.get("ip") and ctx["ip"] != v.ip and not ctx["ip"].startswith("127."):
            v.ip = ctx["ip"][:64]
        db.commit()
        return {"ok": True, "visit": v.id}
    ip = ctx.get("ip", "")
    with _lock:                                     # how many new visits this IP started in the last hour
        recent = [x for x in _new_visits.get(ip, []) if time.time() - x < 3600]
        if len(recent) >= NEW_VISITS_PER_IP_HOUR:
            _new_visits[ip] = recent
            return {"ok": False}
        _new_visits[ip] = recent + [time.time()]
    d = SS._describe(ctx)
    v = GuestVisit(visitor_key=ctx["key"], page=page, path=page, first_at=t, last_at=t, **d)
    db.add(v)
    db.commit()
    SS._fill_place(GuestVisit, v.id, v.ip)
    _cleanup(db)
    return {"ok": True, "visit": v.id}


def _cleanup(db):
    db.query(GuestVisit).filter(GuestVisit.last_at < now() - timedelta(days=GUEST_KEEP_DAYS)) \
        .delete(synchronize_session=False)
    db.commit()


# ------------------------------------------------------------------ the administrator's page
def _session_row(s: LoginSession, u: User, t) -> dict:
    expired = _naive(s.expires_at) < t
    return {"id": s.id, "user_id": u.id, "name": u.display_name, "email": u.email, "role": u.role,
            "device": s.device or "Unknown device", "device_type": s.device_type or "Unknown",
            "method": SS.METHODS.get(s.method, s.method), "ip": s.ip_last or s.ip, "first_ip": s.ip,
            "place": s.place, "time_zone": s.time_zone, "signed_in": _iso(s.created_at),
            "last_active": _iso(s.last_seen_at),
            "ended": _iso(s.ended_at or (s.expires_at if expired else None)),
            "how": (s.end_reason or ("Expired" if expired else "")) if (s.ended_at or expired) else ""}


def _became(db, v: GuestVisit) -> dict | None:
    """Who a guest became: the first account that signed in from the same browser during or just after the visit."""
    s = db.scalar(select(LoginSession).where(
        LoginSession.device_key == v.visitor_key,
        LoginSession.created_at >= _naive(v.first_at) - timedelta(minutes=1),
        LoginSession.created_at <= _naive(v.last_at) + VISIT_GAP).order_by(LoginSession.created_at).limit(1))
    if s is None:
        return None
    u = db.get(User, s.user_id)
    return {"user_id": u.id, "name": u.display_name, "new_account": s.method == "signup"} if u else None


def _guest_row(db, v: GuestVisit) -> dict:
    return {"id": v.id, "label": _label(v.visitor_key), "page": v.page, "path": v.path, "device": v.device or "Unknown device",
            "device_type": v.device_type or "Unknown", "ip": v.ip, "place": v.place, "time_zone": v.time_zone,
            "arrived": _iso(v.first_at), "last_active": _iso(v.last_at), "became": _became(db, v)}


def overview(db, admin: User) -> dict:
    """Everything the Activity page shows. Lists are capped so the page stays quick."""
    _need_admin(admin)
    _ensure_table(db)
    _cleanup(db)
    t = _naive(now())
    online_since = t - timedelta(minutes=ACTIVE_MINUTES)
    users = {u.id: u for u in db.scalars(select(User))}

    active, past = [], []
    for s in db.scalars(select(LoginSession).where(
            LoginSession.last_seen_at >= t - timedelta(days=PAST_SIGNIN_DAYS)).order_by(LoginSession.last_seen_at.desc())
            .limit(1000)):
        u = users.get(s.user_id)
        if not u:
            continue
        row = _session_row(s, u, t)
        live = s.ended_at is None and _naive(s.expires_at) >= t and _naive(s.last_seen_at) >= online_since
        (active if live else past).append(row)

    fails = []
    for f in db.scalars(select(LoginFailure).where(LoginFailure.last_at >= t - timedelta(days=SS.SHOW_DAYS))
                        .order_by(LoginFailure.last_at.desc()).limit(500)):
        if f.pending and t - _naive(f.created_at) < SS.PENDING_FOR.get(f.stage, timedelta(0)):
            continue
        u = users.get(f.user_id)
        fails.append({"id": f.id, "user_id": f.user_id, "name": u.display_name if u else "?",
                      "email": u.email if u else "", "role": u.role if u else "", "what": SS.STAGES.get(f.stage, f.stage),
                      "count": f.count, "ip": f.ip, "place": f.place, "device": f.device or "Unknown device",
                      "device_type": f.device_type or "Unknown", "first": _iso(f.created_at), "last": _iso(f.last_at)})

    guests_now, guests_past = [], []
    g_since = t - timedelta(minutes=GUEST_ONLINE_MINUTES)
    for v in db.scalars(select(GuestVisit).order_by(GuestVisit.last_at.desc()).limit(500)):
        row = _guest_row(db, v)
        (guests_now if _naive(v.last_at) >= g_since and not row["became"] else guests_past).append(row)

    # alerts: one IP, many wrong passwords on several accounts, in the last hour
    by_ip = {}
    for f in db.scalars(select(LoginFailure).where(LoginFailure.last_at >= t - ALERT_WINDOW)):
        if not f.ip:
            continue
        a = by_ip.setdefault(f.ip, {"ip": f.ip, "place": f.place, "tries": 0, "accounts": set()})
        a["tries"] += f.count
        a["accounts"].add(f.user_id)
        a["place"] = a["place"] or f.place
    alerts = [{"ip": a["ip"], "place": a["place"], "tries": a["tries"], "accounts": len(a["accounts"])}
              for a in by_ip.values() if a["tries"] >= ALERT_TRIES and len(a["accounts"]) >= ALERT_ACCOUNTS]

    return {
        "counts": {"users_online": len({r["user_id"] for r in active}), "guests_online": len(guests_now),
                   "signins_7d": db.scalar(select(func.count()).select_from(LoginSession).where(
                       LoginSession.created_at >= t - timedelta(days=7))) or 0,
                   "failed_24h": sum(f["count"] for f in fails if _naive_iso(f["last"]) >= t - timedelta(days=1))},
        "alerts": sorted(alerts, key=lambda a: -a["tries"]),
        "active": active, "guests": guests_now,
        "past": {"signins": past[:300], "failed": fails[:300], "guests": guests_past[:300]},
    }


def _naive_iso(iso):
    return _naive(datetime.fromisoformat(iso)) if iso else _naive(now())


def person(db, admin: User, user_id: int) -> dict:
    """One registered user's devices (signed in now, and earlier) and failed sign-ins."""
    _need_admin(admin)
    u = db.get(User, user_id)
    if not u:
        raise NotFound("No such user.")
    t = _naive(now())
    rows = [_session_row(s, u, t) for s in db.scalars(select(LoginSession).where(
        LoginSession.user_id == u.id, LoginSession.last_seen_at >= t - timedelta(days=PAST_SIGNIN_DAYS))
        .order_by(LoginSession.last_seen_at.desc()))]
    return {"user": {"id": u.id, "name": u.display_name, "email": u.email, "role": u.role},
            "signed_in": [r for r in rows if not r["ended"]], "earlier": [r for r in rows if r["ended"]],
            "failed": SS.failures(db, u)}


def sign_out(db, admin: User, session_id: int) -> dict:
    """The administrator ends one device's sign-in (it has to sign in again on its next request)."""
    _need_admin(admin)
    s = db.get(LoginSession, session_id)
    if not s or s.ended_at is not None:
        raise NotFound("That device isn't signed in any more.")
    SS._end(s, "Signed out by the administrator")
    db.commit()
    return {"ended": True}


def visitor_key(device_id: str) -> str:
    """The same hash Devices uses, so a guest visit can be matched to the account it became."""
    return hashlib.sha256(device_id.encode()).hexdigest()[:40] if device_id else ""
