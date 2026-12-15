"""
The administrator's pages, rebuilt minimal (6 Dec 2026; approved sample: Claude outputs/admin-portal-sample-v2.html).

  To do        - only what needs the administrator: lecturer requests (one row per university with its count ->
                 Check and approve), manual email verifications, unknown email domains, emails that failed, new bug
                 reports, and a warning once storage passes 80%.
  Universities - one page per university: Overview (storage, people, active, spend), People (lecturers with earlier
                 decisions, students), Classes, Emails, Settings.
  System       - Usage (storage first, then a few numbers and a table by university), Emails, Activity, Bug reports.

Storage: the files NoteSynth keeps (data/uploads: notebook photos and files, profile pictures, staff and student IDs,
data exports, bug screenshots) plus the database, measured on disk, and the disk's own size and free space. Measured
at most every 10 minutes; one snapshot a day is kept for the chart.

Privacy: names, emails, classes and counts only - never anyone's notes, questions or chats.
"""
import os
import shutil
import time
from datetime import timedelta

from sqlalchemy import func, select, text

from .. import config
from ..db import (AskLog, Class, Institution, LoginSession, Membership, StorageSnapshot, Synthesis, Upload, User, Week,
                  now)
from . import NotFound
from .admin import require_admin

ALERT_AT = 0.80                      # storage warning in To do
CACHE_SECONDS = 600
_cache = {"at": 0.0, "data": None}


# ------------------------------------------------------------------ storage
def _size(path) -> int:
    """Bytes in a file or a whole folder (0 if missing)."""
    try:
        if os.path.isfile(path):
            return os.path.getsize(path)
        total = 0
        for root, _dirs, files in os.walk(path):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        return total
    except OSError:
        return 0


def _db_size(db) -> int:
    url = str(db.get_bind().url)
    try:
        if url.startswith("postgresql"):
            return int(db.execute(text("SELECT pg_database_size(current_database())")).scalar() or 0)
        if url.startswith("sqlite") and "///" in url:
            p = url.split("///", 1)[1]
            return sum(_size(p + x) for x in ("", "-wal", "-shm")) if p else 0
    except Exception:
        pass
    return 0


def measure(db, fresh=False) -> dict:
    """What NoteSynth stores, by part, per person, and the disk around it. Cached 10 minutes."""
    if not fresh and _cache["data"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["data"]
    up = config.UPLOAD_DIR
    per_user, people_files = {}, 0
    try:
        entries = list(os.scandir(up))
    except OSError:
        entries = []
    for e in entries:
        if e.is_dir() and e.name.isdigit():
            n = _size(e.path)
            per_user[int(e.name)] = per_user.get(int(e.name), 0) + n
            people_files += n
    for folder in ("avatars", "staff_ids", "student_ids"):
        try:
            for e in os.scandir(up / folder):
                uid = e.name.split(".")[0].split("-")[0]
                if uid.isdigit() and e.is_file():
                    per_user[int(uid)] = per_user.get(int(uid), 0) + e.stat().st_size
        except OSError:
            pass
    parts = [("Notebook photos & files", people_files), ("Database", _db_size(db)),
             ("Profile pictures", _size(up / "avatars")),
             ("Staff & student IDs", _size(up / "staff_ids") + _size(up / "student_ids")),
             ("Data exports", _size(up / "exports")), ("Bug screenshots", _size(up / "bugs"))]
    try:
        du = shutil.disk_usage(up if up.exists() else config.ROOT)
        # "used" = everything NoteSynth can't write to any more: files plus the blocks the system keeps back for itself
        # (ext4 keeps 5%). So used + free = total, and the 80% warning comes early rather than late.
        disk = {"total": du.total, "used": du.total - du.free, "free": du.free}
    except OSError:
        disk = {"total": 0, "used": 0, "free": 0}
    used = sum(b for _, b in parts)
    data = {"parts": [{"name": n, "bytes": b} for n, b in parts], "used": used, "disk": disk, "per_user": per_user}
    _snapshot(db, used)
    _cache.update(at=time.time(), data=data)
    return data


def _snapshot(db, used):
    day = now().date().isoformat()
    try:
        row = db.get(StorageSnapshot, day)
        if row:
            row.bytes_used = used
        else:
            db.add(StorageSnapshot(day=day, bytes_used=used))
        db.commit()
    except Exception:
        db.rollback()


def history(db, weeks=8) -> list[dict]:
    """The last snapshot of each of the last 8 weeks (weeks before the first snapshot are left out)."""
    start = (now() - timedelta(weeks=weeks)).date().isoformat()
    snaps = list(db.scalars(select(StorageSnapshot).where(StorageSnapshot.day > start).order_by(StorageSnapshot.day)))
    out, today = {}, now().date()
    for s in snaps:
        from datetime import date
        d = date.fromisoformat(s.day)
        wk = weeks - 1 - (today - d).days // 7
        if wk >= 0:
            out[wk] = {"week": wk, "day": s.day, "bytes": s.bytes_used}
    return [out[k] for k in sorted(out)]


def storage_alert(db) -> dict | None:
    d = measure(db)["disk"]
    if d["total"] and d["used"] / d["total"] >= ALERT_AT:
        return {"used": d["used"], "total": d["total"], "share": round(d["used"] / d["total"], 3)}
    return None


# ------------------------------------------------------------------ numbers per university
def _since(days):
    return now() - timedelta(days=days)


def _by_inst(db, stmt):
    return {k: v for k, v in db.execute(stmt).all()}


def per_university(db) -> list[dict]:
    m = measure(db)["per_user"]
    users = db.execute(select(User.id, User.institution_id, User.role, User.lecturer_status)).all()
    store, students, lecturers = {}, {}, {}
    for uid, iid, role, ls in users:
        store[iid] = store.get(iid, 0) + m.get(uid, 0)
        if role == "student":
            students[iid] = students.get(iid, 0) + 1
        elif role == "lecturer" and ls == "approved":
            lecturers[iid] = lecturers.get(iid, 0) + 1
    classes = _by_inst(db, select(Class.institution_id, func.count()).group_by(Class.institution_id))
    built = select(Class.institution_id, func.count()).join(Week, Week.class_id == Class.id).join(
        Synthesis, Synthesis.week_id == Week.id)
    builds = _by_inst(db, built.where(Synthesis.status == "done").group_by(Class.institution_id))
    failed = _by_inst(db, built.where(Synthesis.status == "failed").group_by(Class.institution_id))
    spend = _by_inst(db, select(Class.institution_id, func.coalesce(func.sum(Synthesis.cost_usd), 0.0))
                     .join(Week, Week.class_id == Class.id).join(Synthesis, Synthesis.week_id == Week.id)
                     .group_by(Class.institution_id))
    ask = _by_inst(db, select(Class.institution_id, func.count()).join(AskLog, AskLog.class_id == Class.id)
                   .group_by(Class.institution_id))
    active = _by_inst(db, select(User.institution_id, func.count(func.distinct(LoginSession.user_id)))
                      .join(User, User.id == LoginSession.user_id).where(LoginSession.last_seen_at >= _since(7))
                      .group_by(User.institution_id))
    out = []
    for i in db.scalars(select(Institution).order_by(Institution.name)):
        out.append({"id": i.id, "name": i.name, "domains": i.domains(), "country": i.country or "",
                    "source": i.source or "admin", "students": students.get(i.id, 0), "lecturers": lecturers.get(i.id, 0),
                    "classes": classes.get(i.id, 0), "storage": store.get(i.id, 0), "builds": builds.get(i.id, 0),
                    "failed_builds": failed.get(i.id, 0), "ask": ask.get(i.id, 0), "active7": active.get(i.id, 0),
                    "spend": round(float(spend.get(i.id, 0.0) or 0.0), 4)})
    return out


def usage(db, actor) -> dict:
    """System -> Usage: storage first, then four numbers, the storage chart and the table by university."""
    require_admin(actor)
    m = measure(db)
    unis = per_university(db)
    return {"storage": {k: m[k] for k in ("parts", "used", "disk")}, "history": history(db),
            "active7": db.scalar(select(func.count(func.distinct(LoginSession.user_id)))
                                 .where(LoginSession.last_seen_at >= _since(7))) or 0,
            "universities": len(unis), "with_students": sum(1 for u in unis if u["students"]),
            "classes": sum(u["classes"] for u in unis), "spend": round(sum(u["spend"] for u in unis), 4),
            "by_university": unis}


# ------------------------------------------------------------------ one university
def _last_seen(db, ids):
    if not ids:
        return {}
    return {k: v.isoformat() if v else None for k, v in db.execute(
        select(LoginSession.user_id, func.max(LoginSession.last_seen_at)).where(LoginSession.user_id.in_(ids))
        .group_by(LoginSession.user_id)).all()}


def university(db, actor, inst_id: int) -> dict:
    require_admin(actor)
    i = db.get(Institution, inst_id)
    if not i:
        raise NotFound("No such university.")
    numbers = next((u for u in per_university(db) if u["id"] == inst_id), {})
    m = measure(db)["per_user"]
    from .lecturersignup import needs_activation
    people = list(db.scalars(select(User).where(User.institution_id == inst_id).order_by(User.display_name)))
    seen = _last_seen(db, [u.id for u in people])
    owned = {}
    for c in db.scalars(select(Class).where(Class.institution_id == inst_id)):
        owned.setdefault(c.owner_id, []).append(f"{c.code}" + (" (ended)" if c.status == "ended" else ""))
    staff = {u.id: u for u in db.scalars(select(User).where(User.role.in_(("admin", "lecturer"))))}
    names = {k: u.display_name for k, u in staff.items()}
    lecturers, decisions, waiting = [], [], 0
    for u in people:
        if u.role != "lecturer":
            continue
        by = staff.get(u.decided_by)
        decided = {"decided_by": "" if not by else "Administrator" if by.role == "admin" else by.display_name,
                   "decided_at": u.decided_at.isoformat() if u.decided_at else None}
        row = {"id": u.id, "name": u.display_name, "email": u.email, "department": u.department or "",
               "classes": owned.get(u.id, []), "last_active": seen.get(u.id), **decided}
        if u.lecturer_status == "approved":
            lecturers.append({**row, "status": "Not activated yet" if needs_activation(u) else "Verified",
                              "not_activated": needs_activation(u)})
        elif u.lecturer_status == "declined":
            decisions.append({**row, "reason": u.decline_reason or ""})
        else:
            waiting += 1
    members = _by_inst(db, select(Membership.user_id, func.count()).where(Membership.status == "active")
                       .group_by(Membership.user_id))
    students = [{"id": u.id, "name": u.display_name, "email": u.email, "classes": members.get(u.id, 0),
                 "last_active": seen.get(u.id), "email_verified": bool(u.email_verified), "storage": m.get(u.id, 0)}
                for u in people if u.role == "student"][:2000]
    sizes = _by_inst(db, select(Week.class_id, func.coalesce(func.sum(Upload.size), 0))
                     .join(Upload, Upload.week_id == Week.id).group_by(Week.class_id))
    counts = _by_inst(db, select(Membership.class_id, func.count()).where(Membership.status == "active")
                      .group_by(Membership.class_id))
    classes = [{"id": c.id, "code": c.code, "name": c.name, "lecturer": names.get(c.owner_id, ""),
                "students": counts.get(c.id, 0), "storage": int(sizes.get(c.id, 0) or 0),
                "status": "Ended" if c.status == "ended" else "Active"}
               for c in db.scalars(select(Class).where(Class.institution_id == inst_id).order_by(Class.code))]
    return {"id": i.id, "name": i.name, "email_domain": i.email_domain, "domains": i.domains(),
            "extra_domains": i.domains()[1:], "country": i.country or "", "source": i.source or "admin",
            "numbers": numbers, "waiting": waiting, "lecturers": lecturers, "decisions": decisions,
            "students": students, "classes": classes}


# ------------------------------------------------------------------ To do
def todo(db, actor) -> dict:
    require_admin(actor)
    from . import admin as ADM, bugs as BUG, maillog as ML, manualverify as MV
    reqs = ADM.lecturer_requests(db, actor)["pending"]
    insts = {i.name: i.id for i in db.scalars(select(Institution))}
    groups = {}
    for r in reqs:
        g = groups.setdefault(r["university"], {"institution_id": insts.get(r["university"]), "university": r["university"],
                                                "waiting": 0, "colleagues_can_approve": r["colleagues_can_approve"]})
        g["waiting"] += 1
    approvals = sorted(groups.values(), key=lambda g: (-g["waiting"], g["university"]))
    failed = ML.failed_waiting(db, actor)
    out = {"approvals": approvals, "manual": MV.pending_count(db, actor), "domains": ADM.domain_requests(db, actor),
           "failed_emails": failed, "new_bugs": BUG.new_count(db, actor), "storage_alert": storage_alert(db)}
    out["count"] = (sum(g["waiting"] for g in approvals) + out["manual"] + len(out["domains"]) + len(failed)
                    + out["new_bugs"] + (1 if out["storage_alert"] else 0))
    return out
