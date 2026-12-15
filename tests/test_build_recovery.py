"""14 Nov: a server restart used to leave class-notes builds "queued" / "running" for ever (their thread was gone), so the
week showed "Combining..." and could never be rebuilt. Now they are started again at start-up, and a build that is
still open after STUCK_AFTER is closed as interrupted so a new one can start."""
from datetime import timedelta

from sqlalchemy import select

from notesynth.db import Synthesis, now
from notesynth.services import synthesis as S
from test_screens import w  # noqa: F401  (the shared class: a lecturer, three students, week 1 built)


def _dead_build(db, week_id, status="running", minutes_ago=60):
    v = max(s.version for s in db.scalars(select(Synthesis).where(Synthesis.week_id == week_id))) + 1
    s = Synthesis(week_id=week_id, version=v, status=status, reason="requested",
                  created_at=now() - timedelta(minutes=minutes_ago))
    db.add(s); db.commit()
    return s


def test_a_stuck_build_no_longer_blocks_the_week(w, db):
    c, wid, s0 = w["c"], w["w1"], w["st"][0]
    dead = _dead_build(db, wid, "running", minutes_ago=60)
    v = c.get(f"/weeks/{wid}/synthesis", headers=s0).json()
    assert v["building"] is False                                   # not "Combining..." for ever
    db.refresh(dead)
    assert dead.status == "failed" and dead.error.startswith(S.INTERRUPTED)
    c.put(f"/weeks/{wid}/note", json={"text": "TCP uses a three-way handshake to open a connection.\nPorts identify "
                                              "processes on a host."}, headers=s0)
    r = c.post(f"/weeks/{wid}/synthesis", headers=s0).json()
    assert r["version"] > dead.version                              # a new build was made and ran
    assert db.scalar(select(Synthesis).where(Synthesis.week_id == wid).order_by(Synthesis.version.desc())).status == "done"


def test_a_recent_build_is_left_alone(w, db):
    wid = w["w1"]
    fresh = _dead_build(db, wid, "running", minutes_ago=2)          # may really be running: don't touch it
    assert S.queue(db, wid).id == fresh.id
    db.refresh(fresh)
    assert fresh.status == "running"


def test_builds_cut_off_by_a_restart_start_again(w, db):
    wid = w["w1"]
    a = _dead_build(db, wid, "running", minutes_ago=5)
    started = []
    assert S.recover_interrupted(started.append) == 1
    db.refresh(a)
    assert a.status == "queued" and started == [a.id]
    S.build(a.id)                                                    # the real start-up runs it in the background
    db.refresh(a)
    assert a.status == "done"


def test_an_interrupted_build_is_retried_automatically(w, db):
    wid = w["w1"]
    c, s0 = w["c"], w["st"][0]
    c.put(f"/weeks/{wid}/note", json={"text": "UDP sends without a handshake and does not resend lost data."},
          headers=s0)
    dead = _dead_build(db, wid, "queued", minutes_ago=90)
    assert S.is_stale(db, wid) is True                               # the dead one is closed and doesn't count
    db.refresh(dead)
    assert dead.status == "failed"


def test_a_build_restarted_after_a_long_outage_is_not_closed_straight_away(w, db):
    """15 Nov: a recovered build keeps waiting its turn - its waiting time starts at the restart, not when it was
    first queued (otherwise the next page view closed it as stuck at once)."""
    wid = w["w1"]
    old = _dead_build(db, wid, "running", minutes_ago=18 * 60)
    S.recover_interrupted(lambda i: None)                            # started, but still waiting for its turn
    w["c"].get(f"/weeks/{wid}/synthesis", headers=w["st"][0])
    db.refresh(old)
    assert old.status == "queued"
