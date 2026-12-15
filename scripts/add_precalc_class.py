"""
Adds the demo class "Pre-Calculus" (PRECALC-DEMO, 4 weeks) with content: week titles, a short "this week" note per
week, tasks, QoL sub-topics, and notes from four simulated classmates (scripts/precalc_classmates.py) with one
planted wrong fact per week and, in week 1, one classmate's photo of handwritten notes.

Made for the LIVE SERVER as well as the Mac:
  - the classmates use a reserved demo domain (demo.notesynth.test, which can never receive email); the script adds
    that demo university if it's missing, and the class allows students from other universities;
  - the classmates get a random password nobody knows (they never sign in);
  - nothing is emailed; the photo is read by the normal photo reader (needs DEEPSEEK_API_KEY in the environment -
    if it's missing the photo is still added and shows as "couldn't read").
Safe to run again: it then only prints the join code (renewed if expired) and adds anything missing.

    .venv/bin/python scripts/add_precalc_class.py [--lecturer EMAIL] [--rep EMAIL] [--no-photo]

--lecturer  an APPROVED lecturer account that owns the class (default lecturer@apu.edu.my, the Mac demo lecturer)
--rep       an existing student account to make class rep (default sazzad@mail.apu.edu.my; skipped if not found)
"""
import argparse
import secrets
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from sqlalchemy import func, select  # noqa: E402

from notesynth import db as D  # noqa: E402
from notesynth.services import auth, classes as C, notes as N, qol, tasks, uploads  # noqa: E402

CODE, NAME, TERM = "PRECALC-DEMO", "Pre-Calculus", "November 2026 (demo)"
ASSETS = ROOT / "scripts" / "demo_assets"

WEEKS = [
    ("Coordinate geometry and straight lines",
     "Points on the Cartesian plane, the distance and midpoint formulas, gradient, the equation of a straight line "
     "(y = mx + c and y - y1 = m(x - x1)), parallel and perpendicular lines, and the area of a triangle.",
     ["Distance and midpoint formulas", "Gradient and the equation of a line", "Parallel and perpendicular lines"]),
    ("Functions and their graphs",
     "What a function is, domain and range, composite functions f(g(x)), inverse functions, and transformations of "
     "graphs (shifts, stretches and reflections).",
     ["Domain and range", "Composite and inverse functions", "Graph transformations"]),
    ("Exponential and logarithmic functions",
     "Exponential growth and decay, the number e, logarithms as the inverse of exponentials, the laws of logarithms, "
     "change of base, and solving exponential equations.",
     ["Exponential growth and decay", "Laws of logarithms", "Solving exponential equations"]),
    ("Trigonometry",
     "Radians and degrees, the unit circle, sine, cosine and tangent of special angles, graphs of the trig functions "
     "(amplitude and period), and the Pythagorean identities.",
     ["Radians and the unit circle", "Graphs of sin, cos and tan", "Trig identities"]),
]

TASKS = [  # (week, kind, title, details, due in days or None)
    (1, "class_task", "Distance and midpoint practice",
     "Find the distance and the midpoint between P(-4, 3) and Q(2, -5), then the equation of the line through P and Q.",
     None),
    (2, "assignment", "Problem set 1: functions",
     "Questions 1-10 on domain, range, composite and inverse functions from the problem sheet. Show your working.", 10),
    (3, "question", "Why can't we take the log of a negative number?",
     "Think about it before class; we'll start week 4 with it.", None),
]


def main():
    ap = argparse.ArgumentParser(description="Add the Pre-Calculus demo class.")
    ap.add_argument("--lecturer", default="lecturer@apu.edu.my")
    ap.add_argument("--rep", default="sazzad@mail.apu.edu.my")
    ap.add_argument("--no-photo", action="store_true", help="don't add the week 1 handwritten photo")
    a = ap.parse_args()

    D.init_engine()
    db = D.SessionLocal()
    lec = db.scalar(select(D.User).where(func.lower(D.User.email) == a.lecturer.strip().lower()))
    if not lec or lec.role != "lecturer" or lec.lecturer_status != "approved":
        sys.exit(f"{a.lecturer} isn't an approved lecturer in this database. Run again with "
                 "--lecturer <email of an approved lecturer account>.")
    cls = db.scalar(select(D.Class).where(D.Class.owner_id == lec.id, D.Class.code == CODE))
    if cls:
        if not cls.join_code_expires or cls.join_code_expires.replace(tzinfo=None) < D.now().replace(tzinfo=None):
            C.new_code(db, lec, cls, code_days=30)
        added = add_classmates(db, lec, cls, photo=not a.no_photo)
        print(f"The Pre-Calculus class is already there. Join code: {cls.join_code}"
              + (f"  (added {added} notes/photos)" if added else ""))
        return
    cls = C.create_class(db, lec, CODE, NAME, TERM, len(WEEKS), allow_other_universities=True, code_days=30)
    weeks = C.weeks_of(db, cls)
    for w, (title, _, _) in zip(weeks, WEEKS):
        w.title = title
    db.commit()
    for w, (_, about, subtopics) in zip(weeks, WEEKS):
        tasks.set_instructions(db, lec, w.id, f"This week: {about}")
        for t in subtopics:
            qol.add_topic(db, lec, w.id, t)
    for n, kind, title, details, due in TASKS:
        tasks.post(db, lec, weeks[n - 1].id, kind, title, details, date.today() + timedelta(days=due) if due else None)
    for w in weeks[:2]:
        qol.open_now(db, lec, w.id, True)
    rep = db.scalar(select(D.User).where(func.lower(D.User.email) == a.rep.strip().lower()))
    if rep and rep.role == "student":
        C.request_join(db, rep, cls.join_code)
        C.decide(db, lec, cls, rep.id, True)
        C.set_rep_status(db, lec, cls, rep.id, True)
    elif a.rep:
        print(f"  (no student account {a.rep} here - no class rep set; join with the code and make yourself rep)")
    db.commit()
    added = add_classmates(db, lec, cls, photo=not a.no_photo)
    print(f"Added '{NAME}' ({CODE}) with {len(WEEKS)} weeks and {added} classmates' notes/photos.")
    print(f"  Join code: {cls.join_code}   (valid for 30 days; students from other universities can ask to join)")


def _demo_university(db):
    from precalc_classmates import DEMO_DOMAIN, DEMO_UNIVERSITY
    inst = auth.institution_for_email(db, f"x@{DEMO_DOMAIN}")
    if inst is None:
        db.add(D.Institution(name=DEMO_UNIVERSITY, email_domain=DEMO_DOMAIN, country="Demo", source="admin"))
        db.commit()


def add_classmates(db, lec, cls, photo=True) -> int:
    """The four simulated classmates join and write their notes (only where they haven't written yet)."""
    from precalc_classmates import NOTES, PHOTO, STUDENTS
    _demo_university(db)
    weeks = {w.n: w for w in C.weeks_of(db, cls)}
    added = 0
    for key, (name, email) in STUDENTS.items():
        u = db.scalar(select(D.User).where(D.User.email == email))
        if not u:
            u = auth.signup(db, email, name, secrets.token_urlsafe(24))   # never signs in
            u.email_verified = True
            db.commit()
        m = db.scalar(select(D.Membership).where(D.Membership.class_id == cls.id, D.Membership.user_id == u.id))
        if not m:
            C.request_join(db, u, cls.join_code)
            m = db.scalar(select(D.Membership).where(D.Membership.class_id == cls.id, D.Membership.user_id == u.id))
        if m.status != "active":
            C.decide(db, lec, cls, u.id, True)
        for n, by in NOTES.items():
            w = weeks.get(n)
            if not w or key not in by:
                continue
            have = db.scalar(select(D.Note).where(D.Note.week_id == w.id, D.Note.author_id == u.id))
            if not (have and (have.raw_text or "").strip()):
                N.save_note(db, u, w.id, by[key])
                added += 1
            if photo and PHOTO.get(n, ("",))[0] == key:
                old = db.scalar(select(D.Upload).where(D.Upload.week_id == w.id, D.Upload.author_id == u.id))
                if old is not None and old.status != "done":       # couldn't be read last time: try again
                    uploads.remove(db, u, old.id)
                    old = None
                if old is None:
                    fname = PHOTO[n][1]
                    r = uploads.add(db, u, w.id, fname, (ASSETS / fname).read_bytes())
                    print(f"  photo for week {n}: " + ("read" if r.get("status") == "done" else "couldn't be read"))
                    added += 1
    return added


if __name__ == "__main__":
    main()
