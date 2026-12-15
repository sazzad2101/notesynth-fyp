"""
Lecturer screens. 22 Nov 2026: reorganised class-first (approved sample: Claude outputs/lecturer-portal-sample.html).
Sidebar: My classes · To do · Download Centre.

  My classes  - one card per class: what is waiting (questions, join requests, live now), the numbers, and buttons
                that act straight away (Open, Start live, Join code, Answer questions). Create a class. Always the
                list first, even with one class (Sazzad, 22 Nov).
  One class   - everything about it under one set of tabs, with a class switcher:
                Overview (taking part, charts, weeks worth checking, where the class disagrees)
                Questions (Waiting for you - the anonymous inbox; Topics needing attention)
                Live (start on this week, the session, past sessions)
                Classwork (instructions and tasks, opening on this week)
                QoL (results, and setting up the sub-topics and schedule)
                Class settings (Members and access, Weeks/Topics, Hand over or end)
  To do       - everything waiting across all classes, each done right there: anonymous questions, join requests,
                colleagues waiting for lecturer approval, classes offered to you; plus pointers (topics students
                keep asking about, students from other universities).
  While live questions are on in any class, a "Live now" bar shows on every page.
Aggregates only, as before: never who wrote what or who hasn't written.
"""

import streamlit as st

from notesynth.config import PUBLIC_API_URL
from notesynth.ui.common import (approve_lecturer_button, approve_lecturer_confirm, call, remember_units, unit_setting, uw, staff_id_view, confirm_delete, date, delete_toolbar, esc, find_box, found, go, guarded_text,
                                 mode, pl, sidebar, view_tabs, week_label)
from notesynth.ui.common import bar, card, group, row
from notesynth.ui.notebook import task_card

ITEMS = [("My classes", "teach", ":material/school:"),                      # 22 Nov: class-first
         ("To do", "todo", ":material/checklist:"),
         ("Download Centre", "downloads", ":material/download:")]
OLD_PAGES = {"dashboard": ("dash_class", "overview"), "questions": ("q_class", "questions"),
             "live": ("live_class", "live"), "manage": ("manage_class", "settings")}   # links from before 22 Nov
TABS = ("overview", "questions", "live", "classwork", "qol", "settings")


def _pick(cards, key):
    cid = st.session_state.get(key)
    return next((c for c in cards if c["id"] == cid), None)


def _back(key, label="← All classes"):
    if st.button(label, key=f"back-{key}"):
        st.session_state.pop(key, None); st.rerun()


# ------------------------------------------------------------------ colleagues waiting (verified lecturers)
def colleague_requests():
    v = call("GET", "/lecturer-requests")
    if not v or not v["pending"]:
        return
    for r in v["pending"]:
        with card():
            st.markdown("**A colleague is waiting for lecturer approval**")
            a, b, c = st.columns([4, 1, 1], vertical_alignment="center")
            extra = " · ".join(x for x in [r["department"], r.get("backup_email") and f"backup {r['backup_email']}"] if x)
            a.markdown(f"{esc(r['name'])} · {esc(r['email'])}" + (f"<br><span class='ns-cap'>{esc(extra)}</span>" if extra else ""),
                       unsafe_allow_html=True)
            asking = st.session_state.get(f"apl-ask-la-{r['id']}")
            if not asking:
                with b:
                    approve_lecturer_button(r, f"la-{r['id']}")
                if c.button("Decline", key=f"ld-{r['id']}", use_container_width=True):
                    call("POST", f"/lecturer-requests/{r['id']}", json={"approve": False}, ok="Declined"); st.rerun()
            approve_lecturer_confirm(r, f"la-{r['id']}")
            staff_id_view(r)


def handover_row(cls):
    """10 Nov: give the class to a colleague - an approved lecturer at the same university, who accepts or declines.
    (Before deleting an account, or when someone else takes over a module.) A row; the form opens under it."""
    cid = cls["id"]
    to = cls.get("transfer_to")
    if to:
        _, right = row(f"handover-{cid}", "handover", "Hand over to another lecturer",
                       f"Offered to <b>{esc(to['name'])}</b> ({esc(to['email'])}) · waiting", "<span class='ns-tag warn'>Offered</span>")
        if right.button("Take the offer back", key=f"ho-cancel-{cid}"):
            if call("DELETE", f"/classes/{cid}/transfer", ok="Offer taken back"):
                st.rerun()
        return
    opened = bool(st.session_state.get(f"_ho-open-{cid}"))
    box, right = row(f"handover-{cid}", "handover", "Hand over to another lecturer")
    if right.button("Close" if opened else "Hand over", key=f"mc-hand-{'x' if opened else 'o'}-{cid}"):
        st.session_state[f"_ho-open-{cid}"] = not opened
        st.rerun()
    if opened:
        with box:
            with st.form(f"ho-form-{cid}", border=False):
                a, b = st.columns([3, 1], vertical_alignment="bottom")
                email = a.text_input("Their NoteSynth email", key=f"ho-email-{cid}", placeholder="name@university.edu")
                if b.form_submit_button("Offer class", type="primary", use_container_width=True):
                    if call("POST", f"/classes/{cid}/transfer", json={"email": email},
                            ok="Offered - they'll see it in their To do"):
                        st.session_state.pop(f"_ho-open-{cid}", None)
                        st.rerun()


def end_class_row(cls):
    k = f"end-{cls['id']}"
    box, right = row(k, "flag", "End of term")
    if not st.session_state.get(k):
        with right.container(key=f"nsdanger-{k}"):
            if st.button("End class", key=f"mc-end-{cls['id']}"):
                st.session_state[k] = True; st.rerun()
        return
    with box:
        st.warning(f"End {cls['name']} for everyone? This can't be undone.")
        y, n = bar(k + "-ask", 2)
        with y.container(key=f"nshot-{k}"):
            if st.button("End class", type="primary", key=k + "-yes"):
                if call("POST", f"/classes/{cls['id']}/end", ok="Class ended"):
                    st.session_state.pop(k, None); st.rerun()
        if n.button("Cancel", key=k + "-no"):
            st.session_state.pop(k, None); st.rerun()


def transfer_offers():
    """Classes a colleague is handing over to this lecturer (in To do)."""
    offers = call("GET", "/me/transfer-offers") or []
    for o in offers:
        with card(key=f"offer-{o['class_id']}"):
            st.markdown(f"**{esc(o['from'])} wants to hand a class over to you**")
            a, b, c = st.columns([4, 1, 1], vertical_alignment="center")
            a.markdown(f"{esc(o['name'])} · {esc(o['code'])}" + (f" · {esc(o['term'])}" if o.get("term") else "") +
                       f"<br><span class='ns-cap'>{pl(o['students'], 'student')} · from {esc(o['from_email'])}</span>",
                       unsafe_allow_html=True)
            if b.button("Accept", key=f"of-yes-{o['class_id']}", type="primary", use_container_width=True):
                if call("POST", f"/transfer-offers/{o['class_id']}", json={"accept": True},
                        ok=f"{o['name']} is now your class"):
                    st.rerun()
            if c.button("Decline", key=f"of-no-{o['class_id']}", use_container_width=True):
                if call("POST", f"/transfer-offers/{o['class_id']}", json={"accept": False}, ok="Declined"):
                    st.rerun()


# ------------------------------------------------------------------ My classes (22 Nov)
def open_class(cid, tab=None, **more):
    """Open one class (optionally on a tab) from anywhere."""
    extra = {f"vt-cw-{cid}": tab} if tab else {}
    go("teach", dash_class=cid, **extra, **more)


def _current_week_id(cls):
    n = cls.get("week_now") or 0
    return next((w["id"] for w in cls.get("weeks", []) if w["n"] == n), None)


@st.dialog("Join code")
def join_code_dialog(cls):
    st.markdown(f"<div class='ns-cap'>{esc(cls['code'])} · {esc(cls['name'])}</div>"
                f"<div class='ns-joincode' style='font-size:2.6rem;text-align:center;margin:14px 0 6px'>"
                f"{esc(cls['join_code'])}</div>", unsafe_allow_html=True)
    st.caption("Students: NoteSynth → Join a class, or scan the QR code on the full-screen page.")
    a, b = st.columns(2)
    with a.container(key=f"mc-full-dlg-{cls['id']}"):
        st.link_button("Full screen", f"{PUBLIC_API_URL}/present/{cls['join_code']}", type="primary",
                       use_container_width=True,
                       help="Opens the code in a new tab - click Full screen there (or press F) for the projector.")
    if b.button("New code", key=f"mc-newcode-dlg-{cls['id']}", use_container_width=True,
                help="Makes a new code; the old one stops working."):
        call("POST", f"/classes/{cls['id']}/join-code", ok="New code made")
        st.rerun()


def classes_page(cards, live_ids):
    if st.session_state.get("creating"):
        create_class_form()
        return
    cls = _pick(cards, "dash_class")
    if cls:
        class_workspace(cls, cards, live_ids)
        return
    active = [c for c in cards if not c["archived"]]
    old = [c for c in cards if c["archived"]]
    head = st.columns([4, 1.4], vertical_alignment="bottom")
    head[0].markdown("# My classes")
    if head[1].button("Create a class", type="primary", use_container_width=True, icon=":material/add:"):
        st.session_state.creating = True; st.rerun()
    sel = view_tabs({"active": f"Active ({len(active)})", "old": f"Ended ({len(old)})"}, "teach")
    if sel == "old":
        if not old:
            st.caption("No ended classes.")
        with group("classes-old"):
            for c in old:
                _, right = row(f"cls-{c['id']}", "book", esc(c["name"]), f"{esc(c['code'])} · ended")
                if right.button("View", key=f"view-{c['id']}"):
                    open_class(c["id"])
        return
    if not active:
        st.caption("No classes yet. Press Create a class to make your first one.")
    for c in active:
        class_card(c, c["id"] in live_ids)


def class_card(c, live):
    cid = c["id"]
    with card(key=f"tc-{cid}"):
        a, b = st.columns([5, 1.4], vertical_alignment="top")
        a.markdown(f"<div class='ns-code'>{esc(c['code'])}</div>"
                   f"<div style='font-size:1.35rem;font-weight:600;line-height:1.2'>{esc(c['name'])}</div>",
                   unsafe_allow_html=True)
        if c.get("week_now"):
            b.markdown(f"<div style='text-align:right'><span class='ns-tag'>{uw(c)} {c['week_now']} of "
                       f"{len(c.get('weeks') or [])}</span></div>", unsafe_allow_html=True)
        needs = []
        if live:
            needs.append("<span class='ns-tag live'>● Live now</span>")
        if c["waiting_questions"]:
            needs.append(f"<span class='ns-tag warn'>{pl(c['waiting_questions'], 'question')} waiting</span>")
        if c.get("pending"):
            needs.append(f"<span class='ns-tag warn'>{pl(c['pending'], 'join request')}</span>")
        if c.get("outsiders"):
            needs.append(f"<span class='ns-tag warn'>{pl(c['outsiders'], 'member')} from another university</span>")
        if c.get("topics"):
            needs.append(f"<span class='ns-tag'>Students asking about {pl(c['topics'], 'topic')}</span>")
        if not needs:
            needs.append("<span class='ns-tag ok'>Nothing waiting</span>")
        st.markdown(" ".join(needs), unsafe_allow_html=True)
        st.markdown(f"<div class='ns-cap' style='margin:6px 0 2px'><b>{c['students']}</b> students &nbsp;·&nbsp; "
                    f"<b>{c['taking_part']}%</b> taking part &nbsp;·&nbsp; <b>{c['disagreements']}</b> "
                    f"disagreement{'' if c['disagreements'] == 1 else 's'}</div>", unsafe_allow_html=True)
        btns = [("Open", "open", "primary", None)]
        btns.append(("Live questions" if live else "Start live", "live", "secondary", ":material/sensors:"))
        btns.append(("Join code", "join", "secondary", ":material/qr_code_2:"))
        if c["waiting_questions"]:
            btns.append(("Answer questions", "questions", "secondary", ":material/forum:"))
        if c.get("pending"):
            btns.append(("Join requests", "requests", "secondary", ":material/person_add:"))
        cols = st.container(key=f"nsbar-tc-{cid}").columns(len(btns))
        for col, (label, what, kind, icon) in zip(cols, btns):
            if col.button(label, key=f"tc-{what}-{cid}", type=kind, icon=icon, use_container_width=True):
                if what == "open":
                    open_class(cid)
                elif what == "join":
                    join_code_dialog(c)
                elif what == "requests":
                    open_class(cid, "settings", **{f"vt-cs-{cid}": "members"})
                else:
                    open_class(cid, what)


def class_workspace(cls, cards, live_ids):
    from notesynth.ui.common import here
    cid = cls["id"]
    here(cls["name"])
    st.session_state["_last_dash_class"] = cid
    top = st.columns([3, 2.2], vertical_alignment="center")
    with top[0]:
        if st.button("← My classes", key="back-dash_class"):
            st.session_state.pop("dash_class", None)
            st.rerun()
    others = [c for c in cards if not c["archived"] or c["id"] == cid]
    if len(others) > 1:
        pick = top[1].selectbox("Class", [c["id"] for c in others], index=[c["id"] for c in others].index(cid),
                                key=f"t-switch-{cid}", label_visibility="collapsed",
                                format_func=lambda i: next(f"{c['code']} · {c['name']}" for c in others if c["id"] == i))
        if pick != cid:
            open_class(pick, st.session_state.get(f"vt-cw-{cid}"))
    st.markdown(f"# {esc(cls['name'])}")
    st.caption(" · ".join(x for x in [cls["code"], pl(cls["students"], "student"),
                                      f"{uw(cls)} {cls['week_now']}" if cls.get("week_now") else "",
                                      cls.get("term") or "", "ended" if cls["archived"] else ""] if x))
    q, p = cls["waiting_questions"], cls.get("pending", 0)
    goto = st.session_state.pop("_goto_tab", None)
    if goto in TABS:
        st.session_state[f"vt-cw-{cid}"] = goto
    tab = view_tabs({"overview": "Overview", "questions": f"Questions ({q})" if q else "Questions",
                     "live": "Live ●" if cid in live_ids else "Live", "classwork": "Classwork", "qol": "QoL",
                     "settings": f"Class settings ({p})" if p else "Class settings"}, f"cw-{cid}")
    if tab == "overview":
        overview_tab(cls)
    elif tab == "questions":
        questions_tab(cls)
    elif tab == "live":
        from notesynth.ui.live import live_detail
        live_detail(cid, embedded=True, default_week=_current_week_id(cls))
    elif tab == "classwork":
        lecturer_classwork(cls)
    elif tab == "qol":
        qol_tab(cls)
    else:
        settings_tab(cls)


def overview_tab(cls):
    v = call("GET", f"/classes/{cls['id']}/overview")
    if v is None:
        return
    latest = max([r["week"] for r in v["weeks"] if r["writers"]], default=0)
    m = st.columns(3)
    ch = v.get("change")
    m[0].metric("Taking part", f"{v['latest_participation']}%",
                delta=(f"{ch['points']:+d} points since {uw(cls, lower=True)} {ch['since_week']}" if ch and ch["points"] else None),
                help="Share of the class who wrote notes in the latest week with notes.")
    m[1].metric(f"{uw(cls, plural=True)} with notes", f"{v['weeks_with_notes']} of {v['weeks_total']}")
    m[2].metric("Disagreements", v["disagreements"])
    if v["disagreements"]:
        m[2].caption(f"across {pl(v['disagreement_weeks'], uw(cls, lower=True))}")
    if v.get("topics") or v.get("open_questions"):
        a, b = st.columns([4, 1.2], vertical_alignment="center")
        parts = []
        if v.get("topics"):
            parts.append(f"Students are asking about {pl(v['topics'], 'topic')}")
        if v.get("open_questions"):
            parts.append(f"{pl(v['open_questions'], 'anonymous question')} {'is' if v['open_questions'] == 1 else 'are'} "
                         "waiting for you")
        a.info(", and ".join(parts) + ".", icon=":material/forum:")
        if b.button("Open questions", key="dash-q", use_container_width=True):
            st.session_state["_goto_tab"] = "questions"; st.rerun()     # applied before the tabs are drawn
    dashboard_charts(v)
    st.markdown(f"### {uw(cls, plural=True)} worth checking")
    rows = []
    for r in v["weeks"]:
        if not r["writers"]:
            note = "No notes yet"
        elif r["week"] == latest:
            note = "This week"
        elif r["participation"] < 50:
            note = "Few students"
        elif r["only_one"]:
            note = "Points from one student"
        else:
            continue
        rows.append({uw(cls): week_label(r["week"], r["title"]), "Students who contributed": r["writers"],
                     "Points from one student": r["only_one"] if r["writers"] else None, "Why": note})
    if rows:
        st.dataframe(rows, hide_index=True, use_container_width=True)
    else:
        st.caption("Nothing stands out.")
    st.markdown("### Where your class does not agree")
    dis = [(r, g, info) for r in v["weeks"]
           for g, info in zip(r["disagreements"], r.get("disagreement_info") or [{}] * len(r["disagreements"]))]
    if not dis:
        st.caption("No disagreements in the class notes.")
    with st.container(key=f"study-dash-{cls['id']}"):
        for r, g, info in dis:
            with card():
                st.markdown(f"**{esc(week_label(r['week'], r['title']))}**")
                st.markdown("<br>".join(f"<b>{pl(x['students'], 'student')}</b> &nbsp; {esc(x['text'])}" for x in g),
                            unsafe_allow_html=True)
                if info.get("key"):
                    disagreement_answer(cls, r["week"], info)
    st.caption("QoL results are on the QoL tab.")


def disagreement_answer(cls, week_n, info):
    """3 Nov: answer a disagreement for the whole class (shown to every student under 'Answered for the whole
    class' in their Questions tab, with nobody shown as having asked)."""
    for a in info.get("answers") or []:
        st.markdown(f"<span class='ns-cap'>Your answer to the class:</span> {esc(a)}", unsafe_allow_html=True)
    k = f"dans-{cls['id']}-{info['key']}"
    if not st.session_state.get(k):
        if st.button("Answer for the whole class" if not info.get("answers") else "Add another answer",
                     key=k + "-open", icon=":material/campaign:"):
            st.session_state[k] = True; st.rerun()
        return
    n = st.session_state.get(k + "-n", 0)
    with st.container(key=f"ns-needtext-{k}"):          # Post answer stays greyed out until something is typed
        text = st.text_area("Your answer for the whole class", key=f"{k}-text-{n}", height=110,
                            placeholder="Which version is right, and why. Every student in the class will see this.")
        a, b, _ = st.columns([1.3, 1, 3])
        post = a.button("Post answer", type="primary", key=k + "-post", use_container_width=True)
        cancel = b.button("Cancel", key=k + "-cancel", use_container_width=True)
    if post:
        if call("POST", f"/classes/{cls['id']}/disagreements/answer",
                json={"week": week_n, "key": info["key"], "text": text}, ok="Posted to the whole class"):
            st.session_state.pop(k, None); st.session_state[k + "-n"] = n + 1; st.rerun()
    if cancel:
        st.session_state.pop(k, None); st.session_state[k + "-n"] = n + 1; st.rerun()


# ------------------------------------------------------------------ dashboard charts
# Colours: the dataviz reference palette (slot 1 blue, slot 2 orange), validated for both modes against the
# app's surfaces (scripts/validate_palette.js: CVD and normal-vision separation pass; light orange is below 3:1,
# so the "Weeks worth checking" table and the hover tooltips carry the numbers too).
_SERIES = {"light": ("#2a78d6", "#eb6834"), "dark": ("#3987e5", "#d95926")}
_INK = {"light": ("#52514e", "#e3e3e0"), "dark": ("#c3c2b7", "#2a2a2a")}      # axis text, gridlines


def _style(chart):
    """Recessive axes and gridlines in text colours; transparent so the page colour shows through."""
    ink, grid = _INK[mode()]
    return (chart.configure(background="transparent").configure_view(stroke=None)
            .configure_axis(labelColor=ink, titleColor=ink, gridColor=grid, domain=False, tickColor=grid,
                            labelFontSize=12, titleFontSize=12, titleFontWeight="normal")
            .configure_legend(labelColor=ink, labelFontSize=11, symbolType="square"))


def dashboard_charts(v):
    """Three small charts over the weeks: taking part, what the class notes hold, and disagreements.
    Aggregates only, like the rest of the dashboard."""
    import altair as alt
    import pandas as pd
    weeks = v["weeks"]
    if not any(r["writers"] for r in weeks):
        return
    m = mode()
    c1, c2 = _SERIES[m]
    surface = "#000000" if m == "dark" else "#f6f6f6"
    order = [f"W{r['week']}" for r in weeks]
    base = pd.DataFrame([{"Week": f"{uw()[0]}{r['week']}", "Title": week_label(r["week"], r["title"]),
                          "Taking part (%)": r["participation"], "Students": f"{r['writers']} of {v['students']}",
                          "Disagreements": len(r["disagreements"])} for r in weeks])
    x = alt.X("Week:N", sort=order, title=None, axis=alt.Axis(labelAngle=0),
              scale=alt.Scale(paddingInner=0.45, paddingOuter=0.25))
    tip = [alt.Tooltip("Title:N", title=uw())]

    st.markdown("### Taking part, week by week")
    part = (alt.Chart(base).mark_bar(color=c1, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
            .encode(x=x, y=alt.Y("Taking part (%):Q", scale=alt.Scale(domain=[0, 100]), title="% of the class",
                                 axis=alt.Axis(tickCount=5)),
                    tooltip=tip + [alt.Tooltip("Taking part (%):Q", title="Taking part (%)"),
                                   alt.Tooltip("Students:N", title="Students who wrote notes")]))
    st.altair_chart(_style(part.properties(height=200)), use_container_width=True)

    a, b = st.columns(2)
    pts = []
    for r in weeks:
        pts.append({"Week": f"{uw()[0]}{r['week']}", "Title": week_label(r["week"], r["title"]),
                    "Kind": "Written by several students", "Points": r["points"] - r["only_one"], "o": 0})
        pts.append({"Week": f"{uw()[0]}{r['week']}", "Title": week_label(r["week"], r["title"]),
                    "Kind": "Written by one student", "Points": r["only_one"], "o": 1})
    with a:
        st.markdown("**Points in the class notes**")
        sq = "display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 5px 0 0"
        st.markdown(f"<span class='ns-cap'><span style='{sq};background:{c1}'></span>written by several students"
                    f" &nbsp; <span style='{sq};background:{c2}'></span>by one student</span>", unsafe_allow_html=True)
        stack = (alt.Chart(pd.DataFrame(pts)).mark_bar(stroke=surface, strokeWidth=2)
                 .encode(x=x, y=alt.Y("Points:Q", title="points", axis=alt.Axis(tickMinStep=1)),
                         color=alt.Color("Kind:N", scale=alt.Scale(domain=["Written by several students",
                                                                           "Written by one student"], range=[c1, c2]),
                                         legend=None),
                         order=alt.Order("o:Q"),
                         tooltip=tip + [alt.Tooltip("Kind:N", title="Points"), alt.Tooltip("Points:Q", title="How many")])
                 .properties(height=230))
        st.altair_chart(_style(stack), use_container_width=True)
    with b:
        st.markdown("**Disagreements**")
        st.markdown("<span class='ns-cap'>where notes say different things</span>",
                    unsafe_allow_html=True)
        dis = (alt.Chart(base).mark_bar(color=c1, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
               .encode(x=x, y=alt.Y("Disagreements:Q", title="disagreements",
                                    scale=alt.Scale(domainMin=0, nice=True),
                                    axis=alt.Axis(tickMinStep=1, format="d")),
                       tooltip=tip + [alt.Tooltip("Disagreements:Q", title="Disagreements")])
               .properties(height=230))
        st.altair_chart(_style(dis), use_container_width=True)


# ------------------------------------------------------------------ QoL (quality of learning)
def _when(iso):
    from datetime import datetime
    try:
        return datetime.fromisoformat(iso).strftime("%a %-d %b, %-I:%M %p").replace("AM", "am").replace("PM", "pm")
    except Exception:
        return iso or ""


def qol_setup(cls):
    """QoL tab > Set up: the sub-topics for each week, and when each week opens to students."""
    cid = cls["id"]
    v = call("GET", f"/classes/{cid}/qol/results")
    if v is None:
        return
    if cls.get("unit") == "topic":                     # 4 Nov: topics aren't tied to dates - opened by hand below
        st.caption("This class is organised by topic, so each topic's check-in is opened by hand below.")
    else:
        with card():
            st.markdown("**When weeks open**")
            st.caption(f"Week 1 opens at the time you set; each next week opens 7 days later ({v['timezone']} time). "
                       "You can also open a week by hand below.")
            from datetime import datetime, time as dtime
            cur = datetime.fromisoformat(v["first_open"]) if v.get("first_open") else None
            a, b, c = st.columns([1.3, 1, 1.2], vertical_alignment="bottom")
            d = a.date_input("Week 1 opens on", value=cur.date() if cur else None, key=f"qol-d-{cid}", format="DD/MM/YYYY")
            tm = b.time_input("at", value=cur.time() if cur else dtime(10, 0), key=f"qol-t-{cid}", step=900)
            if c.button("Save", key=f"qol-save-{cid}", type="primary", use_container_width=True, disabled=d is None):
                if call("PUT", f"/classes/{cid}/qol/schedule", json={"first_open": f"{d.isoformat()}T{tm.strftime('%H:%M')}"},
                        ok="Schedule saved"):
                    st.rerun()
            if cur:
                x, y = st.columns([3, 1.2], vertical_alignment="center")
                x.caption(f"Week 1 opens {_when(v['first_open'])}, then weekly.")
                if y.button("Turn off", key=f"qol-off-{cid}", use_container_width=True):
                    call("PUT", f"/classes/{cid}/qol/schedule", json={"first_open": None}, ok="Schedule off")
                    for k in (f"qol-d-{cid}", f"qol-t-{cid}"):
                        st.session_state.pop(k, None)
                    st.rerun()
    for wk in v["weeks"]:
        if wk["open"]:
            status = "Open to students"
        elif wk["scheduled_open"]:
            status = f"Opens {_when(wk['scheduled_open'])}"
        else:
            status = "Not open"
        with st.expander(f"{week_label(wk['week'], wk['title'])} · {len(wk['topics'])} sub-topics · {status}",
                         expanded=False):
            for t in wk["topics"]:
                x, y = st.columns([5, 1], vertical_alignment="center")
                new = x.text_input("Sub-topic", t["text"], key=f"qt-{t['id']}", label_visibility="collapsed")
                if new.strip() and new != t["text"]:
                    call("PATCH", f"/qol/topics/{t['id']}", json={"text": new}, ok="Saved")
                if y.button(":material/delete:", key=f"qtd-{t['id']}", help="Delete this sub-topic (and its answers)"):
                    call("DELETE", f"/qol/topics/{t['id']}", ok="Deleted"); st.rerun()
            n = st.session_state.get(f"qn-{wk['week_id']}", 0)
            with st.form(f"qadd-{wk['week_id']}-{n}", border=False):
                x, y = st.columns([5, 1], vertical_alignment="bottom")
                txt = x.text_input("Add a sub-topic", placeholder="e.g. Counting usable hosts in a subnet",
                                   label_visibility="collapsed")
                if y.form_submit_button("Add", use_container_width=True) and txt.strip():
                    if call("POST", f"/weeks/{wk['week_id']}/qol/topics", json={"text": txt}):
                        st.session_state[f"qn-{wk['week_id']}"] = n + 1
                        st.rerun()
            if wk["topics"]:
                if wk["opened_by_hand"]:
                    if st.button("Hide again", key=f"qh-{wk['week_id']}",
                                 help="Undo 'Open now' (the schedule still applies)"):
                        call("POST", f"/weeks/{wk['week_id']}/qol/open", json={"open": False}); st.rerun()
                elif not wk["open"] and st.button("Open now", key=f"qo-{wk['week_id']}", type="primary"):
                    call("POST", f"/weeks/{wk['week_id']}/qol/open", json={"open": True}, ok="Open to students")
                    st.rerun()


def qol_results(cls):
    """Dashboard: how each week's sub-topics landed - counts only, never who."""
    v = call("GET", f"/classes/{cls['id']}/qol/results")
    if v is None:
        return
    st.markdown("### Quality of learning")
    # every week students can answer now, AND any closed week that already has answers (e.g. opened, answered,
    # then hidden again) - its answers are still worth seeing (21 Oct fix)
    shown = [w for w in v["weeks"] if w["topics"] and (w["open"] or any(t["got"] or t["issue"] for t in w["topics"]))]
    if not shown:
        st.caption("No QoL check-ins open yet. Add sub-topics for each week under Set up sub-topics and schedule.")
        return
    import altair as alt
    import pandas as pd
    pick = st.selectbox(uw(cls), [w["week"] for w in shown][::-1], key=f"qolwk-{cls['id']}",
                        format_func=lambda n: week_label(n, next(w["title"] for w in shown if w["week"] == n)))
    wk = next(w for w in shown if w["week"] == pick)
    if wk["open"]:
        st.markdown("<span class='ns-tag ok'>Open</span> <span class='ns-cap'>students can answer now</span>",
                    unsafe_allow_html=True)
    else:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from notesynth.config import TIMEZONE
        so = wk.get("scheduled_open")
        now = datetime.now(ZoneInfo(TIMEZONE)).replace(tzinfo=None).isoformat()
        later = f" It opens on schedule {_when(so)}." if so and so > now else ""
        st.markdown("<span class='ns-tag'>Closed</span> <span class='ns-cap'>students can't answer right now - "
                    f"these are the answers given while it was open.{esc(later)}</span>", unsafe_allow_html=True)
    m = mode()
    c1, c2 = _SERIES[m]
    rest = "#c9ccd1" if m == "light" else "#3a3e45"
    surface = "#000000" if m == "dark" else "#f6f6f6"
    rows = []
    for i, t in enumerate(wk["topics"]):
        none = max(0, v["students"] - t["got"] - t["issue"])
        for kind, n, o in (("Got it", t["got"], 0), ("Still have issues", t["issue"], 1), ("Not answered", none, 2)):
            rows.append({"Topic": t["text"], "i": i, "Answer": kind, "Students": n, "o": o})
    df = pd.DataFrame(rows)
    sq = "display:inline-block;width:10px;height:10px;border-radius:2px;margin:0 5px 0 0"
    st.markdown(f"<span class='ns-cap'><span style='{sq};background:{c1}'></span>got it &nbsp; "
                f"<span style='{sq};background:{c2}'></span>still have issues &nbsp; "
                f"<span style='{sq};background:{rest}'></span>not answered · out of {pl(v['students'], 'student')}</span>",
                unsafe_allow_html=True)
    chart = (alt.Chart(df).mark_bar(stroke=surface, strokeWidth=2)
             .encode(y=alt.Y("Topic:N", sort=alt.SortField("i"), title=None,
                             scale=alt.Scale(paddingInner=0.35, paddingOuter=0.2),
                             axis=alt.Axis(labelLimit=260, labelFontSize=12, labelOverlap=False)),
                     x=alt.X("Students:Q", title="students", stack="zero", axis=alt.Axis(tickMinStep=1, format="d")),
                     color=alt.Color("Answer:N", scale=alt.Scale(domain=["Got it", "Still have issues", "Not answered"],
                                                                 range=[c1, c2, rest]), legend=None),
                     order=alt.Order("o:Q"),
                     tooltip=[alt.Tooltip("Topic:N"), alt.Tooltip("Answer:N"), alt.Tooltip("Students:Q")])
             .properties(height=alt.Step(40)))
    st.altair_chart(_style(chart), use_container_width=True)
    worst = sorted([t for t in wk["topics"] if t["issue"]], key=lambda t: -t["issue"])[:3]
    if worst:
        st.markdown("**Most \"still have issues\":** " + " · ".join(f"{esc(t['text'])} ({t['issue']})" for t in worst),
                    unsafe_allow_html=True)


def qol_tab(cls):
    """22 Nov: the class's QoL in one place - the results, and setting up the sub-topics and when weeks open."""
    sub = view_tabs({"results": "Results", "setup": "Set up sub-topics and schedule"}, f"qol-{cls['id']}")
    if sub == "results":
        qol_results(cls)
    else:
        st.caption("List a few sub-topics per week; students mark each \"Got it\" or \"Still have issues\", "
                   "anonymously.")
        qol_setup(cls)


# ------------------------------------------------------------------ Student questions
def questions_tab(cls):
    inbox = call("GET", f"/classes/{cls['id']}/questions")
    if inbox is None:
        return
    waiting = f"Waiting for you ({len(inbox['open'])})"
    tabs = ({"inbox": waiting, "topics": "Topics needing attention"} if inbox["open"]       # opens on what's waiting
            else {"topics": "Topics needing attention", "inbox": waiting})
    sel = view_tabs(tabs, f"q-{cls['id']}")
    if sel == "topics":
        topics_briefing(cls)
    if sel == "inbox":
        anonymous_inbox(inbox, cls["id"])


def topics_briefing(cls):
    cid = cls["id"]
    v = call("GET", f"/classes/{cid}/topics", timeout=120)
    if v is None:
        return
    st.caption(f"From {pl(v['asked_total'], 'question')} students asked NoteGenie · topics need at least "
               f"{v['floor']} students")
    if v["new_since"]:
        a, b = st.columns([3, 1], vertical_alignment="center")
        a.markdown(f"<span class='ns-cap'>{pl(v['new_since'], 'new question')} since this briefing"
                   + (f" (built {date(v['built_at'])})" if v["built_at"] else "") + "</span>", unsafe_allow_html=True)
        if b.button("Update briefing", key=f"tp-refresh-{cid}", use_container_width=True):
            with st.spinner("Grouping questions…"):
                call("POST", f"/classes/{cid}/topics/refresh", timeout=120)
            st.rerun()
    if not v["topics"]:
        st.caption("No topics yet.")
    titles = {w["n"]: w["title"] for w in cls["weeks"]}
    with st.container(key=f"study-topics-{cid}"):
        for i, t in enumerate(v["topics"]):
            with card():
                hot = t["students"] >= 5 or t["trend"] in ("rising", "new this week")
                tag = "Needs attention" if hot else "Worth a look"
                where = " · ".join(week_label(w, titles.get(w, "")) for w in t["weeks"][:2])
                trend = (f" · up from {t['last_week']} last week" if t["this_week"] > t["last_week"] and t["last_week"]
                         else f" · {t['trend']}" if t["trend"] not in ("steady",) else "")
                a, b = st.columns([4, 1.3], vertical_alignment="top")
                a.markdown(f"<span class='ns-tag{' warn' if hot else ''}' style='margin-left:0'>{tag}</span> "
                           f"<span class='ns-cap'>{esc(where)}{' · ' if where else ''}{t['questions']} questions from "
                           f"{t['students']} students{trend}</span><br>"
                           f"<span style='font-size:1.1rem;font-weight:600'>{esc(t['label'])}</span>",
                           unsafe_allow_html=True)
                if b.button("Mark as retaught", key=f"tp-done-{cid}-{t['key']}", use_container_width=True,
                            help="Takes this topic off the list. Its questions won't be grouped again."):
                    call("POST", f"/classes/{cid}/topics/{t['key']}/retaught", ok="Marked as retaught"); st.rerun()
                notes = [esc(t["summary"])] if t["summary"] else []
                if t["disagreement_weeks"]:
                    notes.append("The " + ", ".join(f"{uw(cls)} {w}" for w in t["disagreement_weeks"])
                                 + " class notes <span class='ns-dis'>disagree</span> on the same point.")
                if t["not_covered"]:
                    notes.append(f"The class notes didn't answer {t['not_covered']} of these questions.")
                st.markdown(" ".join(notes), unsafe_allow_html=True)
                for e in t["examples"]:
                    st.markdown(f"<div class='ns-quote'>{esc(e)}</div>", unsafe_allow_html=True)
    if v.get("hidden"):
        st.caption(f"{pl(v['hidden'], 'more topic')} {'is' if v['hidden'] == 1 else 'are'} hidden because fewer than "
                   f"{v['floor']} students asked about {'it' if v['hidden'] == 1 else 'them'}.")


def restrict_menu(path, key, session=False):
    """'Restrict' popover on a question: stop whoever asked it from asking more. The lecturer never learns who."""
    with st.popover("Restrict", help="Stop whoever asked this from asking more. You still won't know who it was."):
        restrict_controls(path, key, session)


def restrict_controls(path, key, session=False, primary=True):
    st.caption("Stops whoever asked this from sending more questions in this class, and hides this one. "
               "You still won't know who it was.")
    opts = (["session"] if session else []) + ["1", "2", "3"]
    labels = {"session": "For the rest of this live session", "1": "For 1 week", "2": "For 2 weeks",
              "3": "For 3 weeks"}
    pick = st.radio("How long", opts, format_func=labels.get, key=key + "-len", label_visibility="collapsed")
    if st.button("Restrict", type="primary" if primary else "secondary", key=key + "-go", use_container_width=True,
                 icon=":material/block:"):
        body = {"scope": pick} if session else {"weeks": int(pick)}
        if call("POST", path, json=body, ok="Restricted. To undo it, press Lift now under Restricted askers."):
            st.rerun()


def restrictions_list(class_id):
    """Restrictions still running in a class, each with Lift now (21 Oct: a box you can see, not a folded list)."""
    rs = call("GET", f"/classes/{class_id}/restrictions") or []
    if not rs:
        return
    with card(key=f"restricted-{class_id}"):
        st.markdown(f"**:material/block: Restricted askers ({len(rs)})**")
        for r in rs:
            a, b = st.columns([4, 1.2], vertical_alignment="center")
            until = "until this live session ends" if r["kind"] == "session" else f"until {date(r['until'])}"
            with a:
                st.markdown(f"<span class='ns-cap'>Restricted {until}</span>", unsafe_allow_html=True)
                guarded_text(r["because"], r.get("flagged"), f"rs{r['id']}")
            if b.button("Lift now", key=f"lift-{r['id']}", use_container_width=True):
                call("POST", f"/restrictions/{r['id']}/lift", ok="Restriction lifted - they can ask again"); st.rerun()


def hidden_questions(v, sp=None):
    """Questions the lecturer reported or that were hidden by a restriction, with Unhide (21 Oct)."""
    hid = v.get("hidden") or []
    if not hid:
        return
    with st.expander(f"Hidden by you ({len(hid)})"):
        for q in hid:
            a, b = st.columns([4, 1.2], vertical_alignment="center")
            with a:
                if sp:
                    st.checkbox("Select", key=f"{sp}{q['id']}")
                guarded_text(q["question"], q.get("flagged"), f"hq{q['id']}")
            if b.button("Unhide", key=f"unhide-{q['id']}", use_container_width=True):
                call("POST", f"/questions/{q['id']}/unhide", ok="Question is back"); st.rerun()


def anonymous_inbox(v, class_id):
    if v["open"] or v["answered"]:
        terms = find_box(f"qfind-l-{class_id}", "Search questions and your answers")
        if terms:
            keep = lambda q: found(terms, q["question"], *[r["text"] for r in q["replies"]])  # noqa: E731
            v = dict(v, open=[q for q in v["open"] if keep(q)], answered=[q for q in v["answered"] if keep(q)])
            st.caption(f"{pl(len(v['open']) + len(v['answered']), 'question')} match.")
    restrictions_list(class_id)
    sp = f"qsel-{class_id}-"                                # ticked questions: f"{sp}{id}"
    total = len(v["open"]) + len(v["answered"]) + len(v.get("hidden") or [])
    if total:
        delete_toolbar(sp, f"qdel-{class_id}", f"/classes/{class_id}/questions/delete", total)
    if not v["open"]:
        st.caption("No questions waiting.")
    for q in v["open"]:
        with card():
            a, b = st.columns([6, 1], vertical_alignment="center")
            a.markdown(f"<span class='ns-cap'>{date(q['at'])}</span>", unsafe_allow_html=True)
            b.checkbox("Select", key=f"{sp}{q['id']}")
            guarded_text(q["question"], q.get("flagged"), f"aq{q['id']}",
                         render=lambda t: st.markdown(f"<b>{esc(t)}</b>", unsafe_allow_html=True))
            # 3 Nov: one main button (Send answer, greyed out until something is typed); Report, Restrict and
            # Delete moved into one "Report or delete" pop-up so Delete isn't hit by mistake
            with st.container(key=f"ns-needtext-q{q['id']}"):
                ans = st.text_area("Answer", key=f"qa-{q['id']}", label_visibility="collapsed", placeholder="Your answer")
                scope = st.radio("Send to", ["private", "class"], horizontal=True, key=f"qs-{q['id']}",
                                 format_func={"private": "This student only", "class": "The whole class"}.get)
                a, b, _ = st.columns([1.4, 1.6, 2.2], vertical_alignment="center")
                send = a.button("Send answer", type="primary", key=f"qsend-{q['id']}", use_container_width=True)
            if send:
                if ans.strip():
                    call("POST", f"/questions/{q['id']}/reply", json={"text": ans, "scope": scope}, ok="Answer sent"); st.rerun()
                else:
                    st.warning("Write an answer first.")
            with b, st.popover("Report or delete", icon=":material/more_horiz:", use_container_width=True):
                st.markdown("**Report**")
                if st.button("Report and hide", key=f"qrep-{q['id']}", use_container_width=True, icon=":material/flag:"):
                    call("POST", f"/questions/{q['id']}/report", ok="Question hidden"); st.rerun()
                st.divider()
                st.markdown("**Restrict**")
                restrict_controls(f"/questions/{q['id']}/restrict", f"rq-{q['id']}", primary=False)
                st.divider()
                st.markdown("**Delete**")
                confirm_delete(f"lq-{q['id']}", lambda qid=q["id"]: call("DELETE", f"/questions/{qid}", ok="Question deleted"),
                               label="Delete for good", wide=True, question="Delete this question for good?",
                               icon=":material/delete:")
    if v["answered"]:
        with st.expander(f"Answered ({len(v['answered'])})", expanded=bool(st.session_state.get(f"qfind-l-{class_id}"))):
            for q in v["answered"]:
                st.checkbox("Select", key=f"{sp}{q['id']}")
                guarded_text(q["question"], q.get("flagged"), f"aq{q['id']}",
                             render=lambda t: st.markdown(f"**Q:** {esc(t)}"))
                for r in q["replies"]:
                    st.markdown(f"**A** ({'whole class' if r['scope'] == 'class' else 'to the student'}): "
                                f"{esc(r['text'])}")
    hidden_questions(v, sp)


# ------------------------------------------------------------------ Class settings
def create_class_form():
    if st.button("← My classes", key="create-back"):
        st.session_state.pop("creating", None); st.rerun()
    st.markdown("# Create a class")
    with st.form("create"):
        c1, c2 = st.columns([1, 2])
        code = c1.text_input("Class code", placeholder="CT032-3-3")
        name = c2.text_input("Class name", placeholder="Further Artificial Intelligence")
        c3, c4 = st.columns([1, 2])
        weeks = c3.number_input("Weeks or topics", 1, 30, 14)
        term = c4.text_input("Term", placeholder="October 2026 – January 2027")
        unit = st.radio("Organised by", ["week", "topic"], horizontal=True,
                        format_func={"week": "Weeks (Week 1, Week 2 …)", "topic": "Topics (a topic can run over several weeks)"}.get,
                        help="Topics suit subjects that teach one topic over several weeks. You or a class rep can change this later.")
        allow = st.checkbox("Allow students from other universities to request to join",
                            help="Off by default: only your university's emails can join. Turn on for exchange students "
                                 "or joint programmes. You can change this later.")
        if st.form_submit_button("Create class", type="primary"):
            c = call("POST", "/classes", json={"code": code, "name": name, "term": term, "weeks": int(weeks),
                                               "allow_other_universities": allow, "unit": unit})
            if c:
                st.session_state.pop("creating", None)
                open_class(c["id"], "settings")


def settings_tab(cls):
    """Class settings: Members and access · Weeks/Topics · Hand over or end."""
    cid = cls["id"]
    mem = call("GET", f"/classes/{cid}/members")
    if mem is None:
        return
    n = len(mem["pending"])
    subs = {"members": f"Members and access ({n})" if n else "Members and access", "weeks": uw(cls, plural=True)}
    if not cls.get("archived"):
        subs["end"] = "Hand over or end"
    sub = view_tabs(subs, f"cs-{cid}")
    if sub == "members":
        members_tab(cls, mem)
    elif sub == "weeks":
        weeks_editor(cls)
    else:
        with group(f"admin-{cid}"):
            handover_row(cls)
            end_class_row(cls)


def weeks_editor(cls):
    unit_setting(cls)
    for w in cls["weeks"]:
        new = st.text_input(f"{uw(cls)} {w['n']}", w["title"], key=f"wt{w['id']}", placeholder="Title (optional)")
        if new != w["title"]:
            call("PATCH", f"/weeks/{w['id']}", json={"title": new}, ok=f"{uw(cls)} {w['n']} renamed")
    if st.button(f"Add a {uw(cls, lower=True)}"):
        call("POST", f"/classes/{cls['id']}/weeks", json={"title": ""}, ok=f"{uw(cls)} added"); st.rerun()


def members_tab(cls, mem):
    """10 Nov (fewer cards): the join code is one line with its two buttons; everything else is a row with one
    control; people are rows."""
    cid = cls["id"]
    active = mem["active"]
    with group(f"join-{cid}"):
        _, right = row(f"join-{cid}", "qr", f"<span class='ns-joincode'>{esc(mem['join_code'])}</span>",
                       f"Join code · expires {date(mem['join_code_expires'])}", ratio=(2, 2))
        b1, b2 = right.container(key=f"nsbar-join-{cid}").columns(2)
        with b1.container(key=f"mc-full-{cid}"):
            st.link_button("Full screen", f"{PUBLIC_API_URL}/present/{mem['join_code']}", type="primary",
                           help="Opens the code in a new tab - click Full screen there (or press F) for the projector.")
        if b2.button("New code", key=f"mc-newcode-{cid}"):
            call("POST", f"/classes/{cid}/join-code", ok="New code made"); st.rerun()
        # class reps
        reps = [x for x in active if x["is_rep"]]
        cap = mem.get("max_reps", 3)
        n = mem.get("flags_open", 0)
        flag = ""
        if n:
            flag = (f"<br><span class='ns-tag warn'>{pl(n, 'flagged note')} waiting</span> "
                    + ("Your class reps review these." if reps else
                       "Appoint a class rep to review them - you don't read students' notes."))
        box, _ = row(f"reps-{cid}", "users", f"Class reps ({len(reps)} of {cap})", flag[4:] if flag else "")
        others = [x for x in active if not x["is_rep"]]
        if len(reps) < cap and others:
            with box:
                x, y = st.columns([3, 1], vertical_alignment="center")
                pick = x.selectbox("Add a class rep", [None] + [o["user_id"] for o in others], key=f"addrep-{cid}",
                                   label_visibility="collapsed",
                                   format_func=lambda i: "Add a class rep…" if i is None else
                                   next(o["name"] for o in others if o["user_id"] == i))
                if y.button("Add", key=f"addrep-go-{cid}", use_container_width=True, disabled=pick is None):
                    if call("POST", f"/classes/{cid}/reps/{pick}", ok="Class rep added"):
                        st.session_state.pop(f"addrep-{cid}", None); st.rerun()
        for r in reps:
            _, right = row(f"rep-{r['user_id']}", "", esc(r["name"]), "Class rep", sub=True)
            if right.button("Not rep", key=f"rmrep-{r['user_id']}",
                            help="Stop this student being a class rep (they stay in the class)."):
                call("DELETE", f"/classes/{cid}/reps/{r['user_id']}", ok="No longer a class rep"); st.rerun()
        integrity_rows(cls, mem)
    st.markdown(f"#### Waiting to join ({len(mem['pending'])})")
    if not mem["pending"]:
        st.caption("Nobody is waiting.")
    else:
        with group(f"pending-{cid}"):
            for p in mem["pending"]:
                chip = f"<span class='ns-tag warn'>Other university · {esc(p['university'])}</span>" if p["outsider"] else ""
                _, right = row(f"pend-{p['user_id']}", "user", esc(p["name"]), esc(p["email"]), chip, ratio=(2.4, 2))
                c2, c3 = right.container(key=f"nsbar-pend-{p['user_id']}").columns(2)
                if c2.button("Approve", key=f"ap{p['user_id']}", type="primary"):
                    call("POST", f"/classes/{cid}/members/{p['user_id']}/decide", json={"approve": True}); st.rerun()
                if c3.button("Decline", key=f"de{p['user_id']}"):
                    call("POST", f"/classes/{cid}/members/{p['user_id']}/decide", json={"approve": False}); st.rerun()
    with st.expander(f"Members ({len(mem['active'])})"):
        for a in mem["active"]:
            st.markdown(f"{esc(a['name'])} · {esc(a['email'])}"
                        + (" · class rep" if a["is_rep"] else "")
                        + (f" <span class='ns-tag'>{esc(a['university'])}</span>" if a["outsider"] else ""),
                        unsafe_allow_html=True)
    if mem["removed"]:
        with st.expander(f"Removed ({len(mem['removed'])})"):
            for r in mem["removed"]:
                st.markdown(f"{esc(r['name'])} · removed {date(r['removed_at'])}" + (" · blocked" if r["blocked"] else ""))
                if r["blocked"] and st.button("Unblock", key=f"ub{r['user_id']}"):
                    call("POST", f"/classes/{cid}/members/{r['user_id']}/unblock", ok="Unblocked"); st.rerun()


def integrity_rows(cls, mem):
    """Class integrity: who may ask to join, and the students from other universities (with Remove)."""
    k = mem["counts"]
    allow_now = mem["allow_other_universities"]
    _, right = row(f"allow-{cls['id']}", "globe", "Students from other universities can ask to join",
                   f"<b>{k['home']}</b> from {esc(mem['home_university'])} · <b>{k['other_universities']}</b> from "
                     "another university")
    allow = right.toggle("Students from other universities can ask to join", value=allow_now, key=f"allow-{cls['id']}",
                         label_visibility="collapsed")
    if allow != allow_now:
        r = call("POST", f"/classes/{cls['id']}/settings/allow-other-universities",
                 json={"allow_other_universities": allow}, ok="Setting saved")
        if r:
            if not allow and r["pending_declined"]:
                st.toast(f"{r['pending_declined']} waiting request(s) from other universities declined")
            st.rerun()
    for o in mem["outsiders"]:
        weeks = ", ".join(map(str, o.get("weeks_contributed", []))) or "none yet"
        key = f"rm-{cls['id']}-{o['user_id']}"
        box, right = row(f"out-{o['user_id']}", "", esc(o["name"]),
                         f"{esc(o['email'])}<br>Joined {date(o['decided_at'])} · approved by {esc(o['decided_by'] or '?')} · "
                         f"contributed to weeks {weeks}", f"<span class='ns-tag warn'>{esc(o['university'])}</span>",
                         sub=True)
        with right.container(key=f"nsdanger-{key}"):
            if st.button("Remove", key=key):
                st.session_state[key + "-open"] = True
        if st.session_state.get(key + "-open"):
            with box:
                st.markdown(f"**Remove {esc(o['name'])} from {esc(cls['name'])}?**\n"
                            "- They lose access to the class straight away.\n"
                            "- Their contributions are taken out of the class notes, and the weeks they wrote in "
                            "are rebuilt without them.\n"
                            "- Their own notes stay in their Personal notes. Nothing of theirs is deleted.")
                block = st.checkbox("Also stop them rejoining with a new code", key=key + "-block")
                b1, b2 = bar(key + "-ask", 2)
                with b1.container(key=f"nshot-{key}"):
                    if st.button("Remove from class", type="primary", key=key + "-yes"):
                        r = call("POST", f"/classes/{cls['id']}/members/{o['user_id']}/remove", json={"block": block})
                        if r:
                            st.session_state.pop(key + "-open", None)
                            st.toast(f"Removed. Rebuilding weeks {r['weeks_rebuilding'] or 'none'}.")
                            st.rerun()
                if b2.button("Cancel", key=key + "-no"):
                    st.session_state.pop(key + "-open", None); st.rerun()


def lecturer_classwork(cls):
    tv = call("GET", f"/classes/{cls['id']}/tasks")
    if tv is None:
        return
    weeks = cls["weeks"]
    now = _current_week_id(cls)                    # 22 Nov: opens on this week
    ids = [w["id"] for w in weeks]
    pick = st.selectbox(uw(cls), ids, key=f"cw-week-{cls['id']}", index=ids.index(now) if now in ids else 0,
                        format_func=lambda i: next(week_label(w['n'], w['title'], cls)
                                                   for w in weeks if w["id"] == i))
    cur = next(x for x in tv["weeks"] if x["week_id"] == pick)
    with group(f"classwork-{cls['id']}"):
        io = bool(st.session_state.get(f"_ins-open-{pick}"))
        has = bool((cur["instructions"] or "").strip())
        box, right = row(f"ins-{pick}", "book", "Instructions for this week",
                         esc(cur["instructions"]) if has else "None yet")
        if right.button("Close" if io else ("Edit" if has else "Write"), key=f"mc-instr-{'x' if io else 'o'}-{pick}"):
            st.session_state[f"_ins-open-{pick}"] = not io
            st.rerun()
        if io:
            with box:
                ins = st.text_area("Instructions", cur["instructions"], key=f"ins-{pick}", label_visibility="collapsed",
                                   placeholder="Optional. e.g. Read chapter 3 before Thursday's lab.")
                if st.button("Save instructions", key=f"ins-save-{pick}", type="primary"):
                    call("PUT", f"/weeks/{pick}/instructions", json={"text": ins}, ok="Instructions saved")
                    st.session_state.pop(f"_ins-open-{pick}", None)
                    st.rerun()
        to = bool(st.session_state.get(f"_task-open-{pick}"))
        box, right = row(f"task-{pick}", "task", "Post a task")
        if right.button("Close" if to else "New task", key=f"mc-task-{'x' if to else 'o'}-{pick}",
                        type="secondary" if to else "primary"):
            st.session_state[f"_task-open-{pick}"] = not to
            st.rerun()
        if to:
            with box:
                n = st.session_state.get(f"task-n-{pick}", 0)
                kinds = {"assignment": "Assignment", "class_task": "Class task", "question": "Question"}
                kind = st.radio("Type", list(kinds), format_func=kinds.get, horizontal=True, key=f"tk-{pick}-{n}")
                title = st.text_input("Title", key=f"tt-{pick}-{n}")
                details = st.text_area("Details", key=f"td-{pick}-{n}", placeholder="Optional")
                has_due = st.checkbox("Due date", key=f"tdd-{pick}-{n}")
                due = st.date_input("Due on", key=f"tdu-{pick}-{n}", format="DD/MM/YYYY") if has_due else None
                if st.button("Post task", type="primary", key=f"tp-{pick}-{n}") and title.strip():
                    if call("POST", f"/classes/{cls['id']}/tasks", ok="Task posted",
                            json={"week_id": pick, "kind": kind, "title": title, "details": details,
                                  "due_on": due.isoformat() if due else None}):
                        st.session_state[f"task-n-{pick}"] = n + 1
                        st.session_state.pop(f"_task-open-{pick}", None)
                        st.rerun()
    if cur["tasks"]:
        st.markdown("#### Posted for this week")
        for t in cur["tasks"]:
            with card():
                a, b = st.columns([5, 1])
                with a:
                    task_card(t)
                if b.button("Delete", key=f"tdel-{t['id']}"):
                    call("DELETE", f"/tasks/{t['id']}", ok="Task deleted"); st.rerun()
    rows = [{"Week": x["week"], "Type": t["kind_label"], "Title": t["title"], "Due": t["due_on"] or ""}
            for x in tv["weeks"] for t in x["tasks"]]
    if rows:
        with st.expander(f"All weeks ({len(rows)} tasks)"):
            st.dataframe(rows, hide_index=True, use_container_width=True)




# ------------------------------------------------------------------ To do (22 Nov)
def todo_counts(cards, colleagues, offers):
    active = [c for c in cards if not c["archived"]]
    return (sum(c["waiting_questions"] for c in active) + sum(c.get("pending", 0) for c in active)
            + len(colleagues) + len(offers))


def _todo_question(q, cls):
    """One waiting anonymous question, answerable right here (more options: the class's Questions tab)."""
    qid = q["id"]
    with card(key=f"td-q-{qid}"):
        st.markdown(f"<span class='ns-code'>{esc(cls['code'])}</span> <span class='ns-cap'>· {date(q['at'])}</span>",
                    unsafe_allow_html=True)
        guarded_text(q["question"], q.get("flagged"), f"tdq{qid}",
                     render=lambda t: st.markdown(f"<b>{esc(t)}</b>", unsafe_allow_html=True))
        with st.container(key=f"ns-needtext-td{qid}"):
            ans = st.text_area("Answer", key=f"tdqa-{qid}", label_visibility="collapsed", placeholder="Your answer")
            scope = st.radio("Send to", ["private", "class"], horizontal=True, key=f"tdqs-{qid}",
                             format_func={"private": "This student only", "class": "The whole class"}.get)
            a, b, _ = st.columns([1.4, 1.8, 2], vertical_alignment="center")
            send = a.button("Send answer", type="primary", key=f"tdqsend-{qid}", use_container_width=True)
        if b.button("More options", key=f"tdqmore-{qid}", use_container_width=True,
                    help="Report, restrict or delete - on the class's Questions tab"):
            open_class(cls["id"], "questions", **{f"vt-q-{cls['id']}": "inbox"})
        if send:
            if ans.strip():
                call("POST", f"/questions/{qid}/reply", json={"text": ans, "scope": scope}, ok="Answer sent"); st.rerun()
            else:
                st.warning("Write an answer first.")


def _todo_requests(cls):
    mem = call("GET", f"/classes/{cls['id']}/members")
    if not mem or not mem["pending"]:
        return
    with group(f"td-pending-{cls['id']}"):
        for p in mem["pending"]:
            chip = f"<span class='ns-tag warn'>Other university · {esc(p['university'])}</span>" if p["outsider"] else ""
            _, right = row(f"td-pend-{p['user_id']}", "user", esc(p["name"]),
                           f"{esc(p['email'])} · wants to join <b>{esc(cls['code'])}</b>", chip, ratio=(2.4, 2))
            c2, c3 = right.container(key=f"nsbar-tdpend-{p['user_id']}").columns(2)
            if c2.button("Approve", key=f"tdap{p['user_id']}-{cls['id']}", type="primary"):
                call("POST", f"/classes/{cls['id']}/members/{p['user_id']}/decide", json={"approve": True},
                     ok="Approved"); st.rerun()
            if c3.button("Decline", key=f"tdde{p['user_id']}-{cls['id']}"):
                call("POST", f"/classes/{cls['id']}/members/{p['user_id']}/decide", json={"approve": False},
                     ok="Declined"); st.rerun()


def todo_page(cards, colleagues, offers):
    st.markdown("# To do")
    st.caption("Everything waiting for you, across all your classes. Each one can be done right here.")
    active = [c for c in cards if not c["archived"]]
    if not todo_counts(cards, colleagues, offers):
        st.success("All done. Nothing is waiting for you.", icon=":material/task_alt:")
    qs = [c for c in active if c["waiting_questions"]]
    if qs:
        st.markdown(f"### Anonymous questions ({sum(c['waiting_questions'] for c in qs)})")
        for c in qs:
            v = call("GET", f"/classes/{c['id']}/questions")
            for q in (v or {}).get("open", []):
                _todo_question(q, c)
    req = [c for c in active if c.get("pending")]
    if req:
        st.markdown(f"### Asking to join a class ({sum(c['pending'] for c in req)})")
        for c in req:
            _todo_requests(c)
    if colleagues:
        st.markdown(f"### Colleagues waiting for lecturer approval ({len(colleagues)})")
        colleague_requests()
    if offers:
        st.markdown(f"### Classes offered to you ({len(offers)})")
        transfer_offers()
    # pointers, not tasks: they don't count in the To do number
    hints = [c for c in active if c.get("topics") or c.get("outsiders")]
    if hints:
        st.markdown("### Worth a look")
        with group("td-hints"):
            for c in hints:
                if c.get("topics"):
                    _, right = row(f"td-top-{c['id']}", "chart", f"Students keep asking about {pl(c['topics'], 'topic')}",
                                   f"{esc(c['code'])} · {esc(c['name'])}")
                    if right.button("See topics", key=f"td-topics-{c['id']}"):
                        open_class(c["id"], "questions", **{f"vt-q-{c['id']}": "topics"})
                if c.get("outsiders"):
                    _, right = row(f"td-out-{c['id']}", "globe",
                                   f"{pl(c['outsiders'], 'member')} from another university",
                                   f"{esc(c['code'])} · {esc(c['name'])} · check they should be in this class")
                    if right.button("Review", key=f"td-rev-{c['id']}"):
                        open_class(c["id"], "settings", **{f"vt-cs-{c['id']}": "members"})


# ------------------------------------------------------------------ "Live now" bar (22 Nov)
def live_bar(rows):
    """While live questions are on in a class: a bar on every page, unless that class's Live tab is open."""
    page = st.session_state.get("page")
    cur = st.session_state.get("dash_class")
    for r in rows:
        if not r["live"]:
            continue
        if page == "teach" and cur == r["class_id"] and st.session_state.get(f"vt-cw-{cur}") == "live":
            continue
        with st.container(key=f"ns-livebar-{r['class_id']}"):
            a, b = st.columns([4, 1.2], vertical_alignment="center")
            a.markdown(f"<span class='ns-tag live'>● Live now</span> &nbsp;<b>{esc(r['code'])}</b> {esc(r['name'])}"
                       f" <span class='ns-cap'>· {pl(r['questions'], 'question')}</span>", unsafe_allow_html=True)
            if b.button("Open", key=f"livebar-open-{r['class_id']}", type="primary", use_container_width=True):
                open_class(r["class_id"], "live")


# ------------------------------------------------------------------ the lecturer app
def lecturer_home(user):
    if user["lecturer_status"] != "approved":
        from notesynth.ui.account import pending_lecturer_home
        pending_lecturer_home(user)
        return
    page = st.session_state.get("page")
    if page in OLD_PAGES:                                   # an address or bookmark from before 22 Nov
        key, tab = OLD_PAGES[page]
        cid = st.session_state.get(key)
        st.session_state.page = "teach"
        if cid:
            st.session_state.dash_class = cid
            st.session_state[f"vt-cw-{cid}"] = tab
    cards = call("GET", "/teach/classes") or []
    remember_units(cards)
    colleagues = (call("GET", "/lecturer-requests") or {}).get("pending", [])
    offers = call("GET", "/me/transfer-offers") or []
    n = todo_counts(cards, colleagues, offers)
    items = [ITEMS[0], (f"To do · {n}" if n else "To do", "todo", ":material/checklist:"), ITEMS[2]]
    page = sidebar(user, items, f"Lecturer · {user.get('institution') or ''}")
    if page in ("settings", "profile"):
        from notesynth.ui import account
        (account.settings_page if page == "settings" else account.profile_page)(user)
        return
    rows = call("GET", "/me/live") or []
    live_bar(rows)
    live_ids = {r["class_id"] for r in rows if r["live"]}
    if page == "todo":
        todo_page(cards, colleagues, offers)
    elif page == "downloads":
        from notesynth.ui.downloads import download_centre
        download_centre(user)
    else:
        classes_page(cards, live_ids)
