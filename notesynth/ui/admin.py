"""
Administrator screens. 6 Dec 2026: three pages instead of six (approved sample: Claude outputs/
admin-portal-sample-v2.html). Sidebar: To do · Universities · System.

  To do        - only what needs the administrator: lecturer requests (a row per university with its count ->
                 Check and approve opens that university's requests), email verification requests, unknown email
                 domains, emails that failed, new bug reports, and a storage warning past 80%.
  Universities - the list; one page per university: Overview, People, Classes, Emails, Settings.
  System       - Usage (storage first), Emails (a row per university -> Show emails), Activity, Bug reports.
The administrator exists for moderation and support: no admin screen shows notes or who wrote what.
"""
import streamlit as st

from notesynth.ui.common import api, approve_lecturer_button, approve_lecturer_confirm, call, date, esc, pl, sidebar, staff_id_view, view_tabs
from notesynth.ui.common import card, group, row

ITEMS = [("To do", "todo", ":material/checklist:"),
         ("Universities", "unis", ":material/account_balance:"),
         ("System", "sys", ":material/monitoring:")]
OLD_PAGES = {"approvals": ("todo", None), "verify": ("todo", "manual"), "universities": ("unis", None),
             "usage": ("sys", "usage"), "bugs": ("sys", "bugs"), "activity": ("sys", "activity")}   # before 6 Dec
from notesynth.ui.activity import ENABLED as _ACTIVITY  # Activity (16 Nov) - remove with ui/activity.py


def verification_page():
    """6 Nov: students whose confirmation code never arrived (often blocked by university mail) send their student ID
    number and a photo of the card. Approving confirms the account, like typing the code."""
    st.markdown("# Email verification")
    v = call("GET", "/admin/manual-verifications")
    if v is None:
        return
    sel = view_tabs({"wait": f"Waiting ({len(v['pending'])})", "ok": f"Approved ({len(v['approved'])})",
                     "no": f"Declined ({len(v['declined'])})"}, "manualv")
    if sel == "wait":
        if not v["pending"]:
            st.caption("Nobody is waiting.")
        for r in v["pending"]:
            with card():
                st.markdown(f"**{esc(r['name'])}**<br><span class='ns-cap'>{esc(r['email'])}"
                            + (f" · {esc(r['university'])}" if r["university"] else " · <i>university not recognised</i>")
                            + "</span>", unsafe_allow_html=True)
                st.markdown(f"<span class='ns-cap'>Student ID number: <b>{esc(r['student_number'])}</b> · Requested "
                            f"{date(r['requested_at'])}</span>", unsafe_allow_html=True)
                _photo(r)
                k = f"mv-{r['id']}"
                if st.session_state.get(k + "-decline"):
                    reason = st.text_input("Reason (optional - the student sees it)", key=k + "-reason",
                                           placeholder="e.g. The photo is blurry / the name doesn't match")
                    a, b, _ = st.columns([1, 1, 3])
                    if a.button("Decline", type="primary", key=k + "-dyes", use_container_width=True):
                        call("POST", f"/admin/manual-verifications/{r['id']}", json={"approve": False, "note": reason},
                             ok="Declined")
                        st.session_state.pop(k + "-decline", None); st.rerun()
                    if b.button("Cancel", key=k + "-dno", use_container_width=True):
                        st.session_state.pop(k + "-decline", None); st.rerun()
                elif st.session_state.get(k + "-approve"):
                    st.markdown(f"Confirm **{esc(r['name'])}**'s account? They'll be able to sign in straight away.")
                    a, b, _ = st.columns([1.2, 1, 2.8])
                    if a.button("Yes, approve", type="primary", key=k + "-ayes", use_container_width=True):
                        call("POST", f"/admin/manual-verifications/{r['id']}", json={"approve": True},
                             ok="Approved - the account is confirmed")
                        st.session_state.pop(k + "-approve", None); st.rerun()
                    if b.button("Cancel", key=k + "-ano", use_container_width=True):
                        st.session_state.pop(k + "-approve", None); st.rerun()
                else:
                    a, b, _ = st.columns([1, 1, 3])
                    if a.button("Approve", type="primary", key=k + "-ok", use_container_width=True):
                        st.session_state[k + "-approve"] = True; st.rerun()
                    if b.button("Decline", key=k + "-no", use_container_width=True):
                        st.session_state[k + "-decline"] = True; st.rerun()
    if sel == "ok":
        if not v["approved"]:
            st.caption("No manual approvals yet.")
        for r in v["approved"]:
            st.markdown(f"**{esc(r['name'])}** · {esc(r['email'])}<br><span class='ns-cap'>Student ID "
                        f"{esc(r['student_number'])} · approved by {esc(r['decided_by'] or 'the administrator')}"
                        f"{' · ' + date(r['decided_at']) if r['decided_at'] else ''}</span>", unsafe_allow_html=True)
    if sel == "no":
        if not v["declined"]:
            st.caption("Nothing declined.")
        for r in v["declined"]:
            a, b = st.columns([5, 1.4], vertical_alignment="center")
            a.markdown(f"**{esc(r['name'])}** · {esc(r['email'])}<br><span class='ns-cap'>"
                       f"{esc(r['note'] or 'No reason given')}{' · ' + date(r['decided_at']) if r['decided_at'] else ''}"
                       "</span>", unsafe_allow_html=True)
            if b.button("Reconsider", key=f"mvrc-{r['id']}", use_container_width=True):
                call("POST", f"/admin/manual-verifications/{r['id']}/reconsider", ok="Back under Waiting"); st.rerun()


def _photo(r):
    k = f"mv-show-{r['id']}"
    if not r.get("has_photo"):
        st.caption("No photo.")
        return
    shown = st.session_state.get(k)
    if st.button("Hide student ID" if shown else "View student ID", icon=":material/badge:", key=k + "-btn"):
        st.session_state[k] = not shown; st.rerun()
    if shown:
        try:
            st.image(api("GET", f"/admin/manual-verifications/{r['id']}/photo", raw=True), width=420)
        except RuntimeError as e:
            st.caption(str(e))


# ------------------------------------------------------------------ bug reports (22 Oct)
def browser_label(ua):
    """'Safari on Mac' from a browser's User-Agent text."""
    ua = ua or ""
    name = ("Edge" if "Edg/" in ua else "Opera" if "OPR/" in ua else "Firefox" if "Firefox/" in ua
            else "Chrome" if ("Chrome/" in ua or "CriOS/" in ua) else "Safari" if "Safari/" in ua else "")
    osn = ("iPhone" if "iPhone" in ua else "iPad" if "iPad" in ua else "Android" if "Android" in ua
           else "Mac" if "Mac OS X" in ua else "Windows" if "Windows" in ua else "Linux" if "Linux" in ua else "")
    return " on ".join(x for x in (name, osn) if x) or "unknown browser"


def _when(iso):
    from datetime import datetime
    try:
        return datetime.fromisoformat(iso).strftime("%-d %b, %-I:%M %p").replace("AM", "am").replace("PM", "pm")
    except Exception:
        return iso or ""


def bugs_page(title=True):
    if title:
        st.markdown("# Bug reports")
    v = call("GET", "/admin/bugs")
    if v is None:
        return
    n = v["counts"]
    sel = view_tabs({"new": f"New ({n['new']})", "seen": f"Seen ({n['seen']})", "fixed": f"Fixed ({n['fixed']})",
                     "all": f"All ({len(v['reports'])})"}, "bugs")
    rows = [r for r in v["reports"] if sel == "all" or r["status"] == sel]
    if not rows:
        st.caption({"new": "No new reports.", "seen": "Nothing marked seen.", "fixed": "Nothing marked fixed yet.",
                    "all": "No bug reports yet."}[sel])
    for r in rows:
        with card(key=f"bug-{r['id']}"):
            tag = {"new": "<span class='ns-tag live'>New</span>", "seen": "<span class='ns-tag'>Seen</span>",
                   "fixed": "<span class='ns-tag ok'>Fixed</span>"}[r["status"]]
            st.markdown(f"<span class='ns-cap'>{esc(_when(r['at']))}</span> {tag}<br><b>{esc(r['where'] or r['page'])}</b>",
                        unsafe_allow_html=True)
            st.markdown(f"<div style='white-space:pre-wrap;margin:.3rem 0 .4rem'>{esc(r['text'])}</div>",
                        unsafe_allow_html=True)
            st.markdown(f"<span class='ns-cap'>{esc(r['name'])} · {esc(r['email'])} · {esc(r['role'])} · "
                        f"{esc(browser_label(r['browser']))}"
                        + (f" · address <code>{esc(r['page'])}</code>" if r["page"] and r["page"] != "?" else "")
                        + "</span>", unsafe_allow_html=True)
            if r["has_screenshot"]:
                with st.expander("Screenshot"):
                    try:
                        st.image(api("GET", f"/admin/bugs/{r['id']}/screenshot", raw=True))
                    except RuntimeError:
                        st.caption("Couldn't load the screenshot.")
            nxt = {"new": [("Mark seen", "seen"), ("Mark fixed", "fixed")], "seen": [("Mark fixed", "fixed"), ("Back to new", "new")],
                   "fixed": [("Reopen", "new")]}[r["status"]]
            cols = st.columns([1.2] * len(nxt) + [1, 4 - len(nxt)])
            for col, (label, status) in zip(cols, nxt):
                if col.button(label, key=f"bug-{r['id']}-{status}", use_container_width=True,
                              type="primary" if status == "fixed" else "secondary"):
                    call("POST", f"/admin/bugs/{r['id']}/status", json={"status": status}); st.rerun()
            if cols[len(nxt)].button("Delete", key=f"bug-{r['id']}-del", use_container_width=True):
                call("DELETE", f"/admin/bugs/{r['id']}", ok="Report deleted"); st.rerun()


def protect_first(user):
    """18 Nov (services/adminguard.py): the administrator account can only set up its protection until it has
    two-step verification or a passkey."""
    from notesynth.ui import account
    page = sidebar(user, [("Protect this account", "protect", ":material/shield_lock:")], "System administrator")
    if page == "settings":
        account.settings_page(user); return
    st.warning("**Protect the administrator account first.** This account can approve lecturers and see everyone's "
               "devices, so a password alone isn't enough. Turn on **two-step verification** (an authenticator app) "
               "or **add a passkey** below. The administrator pages open as soon as one is on.",
               icon=":material/shield_lock:")
    account.profile_page(user)


# ------------------------------------------------------------------ 6 Dec: helpers
def _size(b):
    b = float(b or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if b < 1024 or unit == "TB":
            return f"{b:.0f} {unit}" if unit in ("B", "KB") else f"{b:.1f} {unit}"
        b /= 1024


def _money(x):
    x = float(x or 0)
    return "$0" if not x else "< $0.01" if x < 0.01 else f"${x:,.2f}"


def _ago(iso):
    if not iso:
        return "never"
    from datetime import datetime, timezone
    t = datetime.fromisoformat(iso)
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    m = int((datetime.now(timezone.utc) - t).total_seconds() // 60)
    if m < 60:
        return "just now" if m < 2 else f"{m} min ago"
    if m < 48 * 60:
        return f"{m // 60} h ago"
    return f"{m // (24 * 60)} days ago"


def _open_uni(iid, tab=None):
    from notesynth.ui.common import go
    extra = {f"vt-uni-{iid}": tab} if tab else {}
    go("unis", adm_uni=iid, **extra)


def _open_approve(iid):
    from notesynth.ui.common import go
    go("todo", adm_sub=f"approve:{iid}")


@st.dialog("Email", width="large")
def _email_dialog(log_id):
    e = call("GET", f"/admin/emails/{log_id}")
    if e is None:
        return
    st.markdown(f"### {esc(e['subject'])}")
    st.caption(f"To {e['to']} · {e['university']} · {e['kind_label']} · {_when(e['at'])}")
    if e["status"] == "sent":
        st.markdown(":green-badge[Sent] Brevo accepted it. Whether it reached the inbox is shown only in Brevo.")
    else:
        st.markdown(f":red-badge[Failed] {esc(e['error'])}", unsafe_allow_html=True)
    body = esc(e["body"]).replace("\n", "<br>")
    st.markdown(f"<div class='ns-email'>{body}</div>", unsafe_allow_html=True)
    st.caption("Codes and links are never stored, so nobody (you included) can use them from here.")


def _email_rows(rows, key):
    if not rows:
        st.caption("No emails match.")
        return
    with group(f"mails-{key}"):
        for e in rows:
            tag = ("<span class='ns-tag ok'>Sent</span>" if e["status"] == "sent"
                   else "<span class='ns-tag warn'>Failed</span>")
            _, right = row(f"ml-{key}-{e['id']}", "mail", esc(e["to"]),
                           f"{esc(e['kind_label'])} · {_when(e['at'])}"
                           + (f"<br>{esc(e['error'])}" if e["status"] == "failed" else ""), " " + tag)
            if right.button("View", key=f"mlv-{key}-{e['id']}"):
                _email_dialog(e["id"])


def _email_filters(key, iid):
    from notesynth.services.maillog import KINDS
    a, b, c = st.columns([1.2, 1, 1.4])
    kind = a.selectbox("Kind", [""] + list(KINDS), key=f"mk-{key}", label_visibility="collapsed",
                       format_func=lambda k: "Every kind" if not k else KINDS[k])
    status = b.selectbox("Status", ["", "sent", "failed"], key=f"ms-{key}", label_visibility="collapsed",
                         format_func={"": "Sent and failed", "sent": "Sent", "failed": "Failed"}.get)
    q = c.text_input("Search", key=f"mq-{key}", placeholder="Search an email address", label_visibility="collapsed")
    rows = call("GET", "/admin/emails/list", params={"institution_id": iid, "kind": kind, "status": status, "q": q.strip()})
    _email_rows(rows or [], key)
    st.caption("Every email NoteSynth sends is kept for 90 days, with codes and links hidden.")


# ------------------------------------------------------------------ To do
def lecturer_request_card(r):
    """One waiting lecturer request: details, staff ID, Approve (asks first) / Decline (with a reason)."""
    with card():
        st.markdown(f"**{esc(r['name'])}**<br><span class='ns-cap'>{esc(r['email'])}"
                    + (f" · {esc(r['department'])}" if r["department"] else "") + "</span>", unsafe_allow_html=True)
        bits = [f"Backup email: {esc(r['backup_email'])} (confirmed with a code)" if r.get("backup_email") else "",
                f"Teaches {esc(r['teaches'])}" if r["teaches"] else "", f"Requested {date(r['requested_at'])}"]
        st.markdown(f"<span class='ns-cap'>{' · '.join(b for b in bits if b)}</span>", unsafe_allow_html=True)
        staff_id_view(r)
        k = f"lr-{r['id']}"
        if approve_lecturer_confirm(r, k):
            pass
        elif st.session_state.get(k + "-decline"):
            reason = st.text_input("Reason (optional, kept on record)", key=k + "-reason",
                                   placeholder="e.g. Not on the staff list")
            a, b, _ = st.columns([1, 1, 3])
            if a.button("Decline", type="primary", key=k + "-dyes", use_container_width=True):
                call("POST", f"/lecturer-requests/{r['id']}", json={"approve": False, "reason": reason}, ok="Declined")
                st.session_state.pop(k + "-decline", None); st.rerun()
            if b.button("Cancel", key=k + "-dno", use_container_width=True):
                st.session_state.pop(k + "-decline", None); st.rerun()
        else:
            a, b, _ = st.columns([1, 1, 3])
            with a:
                approve_lecturer_button(r, k)
            if b.button("Decline", key=k + "-no", use_container_width=True):
                st.session_state[k + "-decline"] = True; st.rerun()


def approve_page(iid):
    if st.button("← To do", key="adm-back-approve"):
        st.session_state.pop("adm_sub", None); st.rerun()
    v = call("GET", "/lecturer-requests")
    if v is None:
        return
    unis = call("GET", "/admin/universities") or []
    name = next((u["name"] for u in unis if u["id"] == iid), "")
    st.markdown(f"# {esc(name)}")
    st.caption("Lecturer requests waiting. Approved and declined ones are on the university's page → People.")
    rows = [r for r in v["pending"] if r["university"] == name]
    if not rows:
        st.success("Nothing waiting here any more.", icon=":material/task_alt:")
        return
    for r in rows:
        lecturer_request_card(r)


def domain_request_card(q):
    with card():
        st.markdown(f"**Unknown email domain: `{esc(q['domain'])}`**<br>"
                    f"<span class='ns-cap'>{pl(q['attempts'], 'sign-up attempt')} · last {date(q['last_at'])}</span>",
                    unsafe_allow_html=True)
        k = f"dq-{q['domain']}"
        a, b = st.columns([2, 1])
        name = a.text_input("University name", key=k + "-name", placeholder="e.g. Universiti Malaya")
        parts = q["domain"].split(".")
        guess = ".".join(parts[1:]) if len(parts) > 3 else q["domain"]     # siswa.um.edu.my -> um.edu.my
        dom = b.text_input("Email domain", guess, key=k + "-dom", help="A domain also covers its sub-domains.")
        x, y, _ = st.columns([1.3, 1, 3])
        if x.button("Add university", type="primary", key=k + "-add", use_container_width=True) and name.strip():
            if call("POST", "/admin/universities", json={"name": name, "email_domain": dom}, ok="University added"):
                st.rerun()
        if y.button("Reject", key=k + "-rej", use_container_width=True):
            call("POST", f"/admin/domain-requests/{q['domain']}/reject", ok="Rejected"); st.rerun()


def todo_page(t):
    sub = st.session_state.get("adm_sub") or ""
    if sub.startswith("approve:"):
        approve_page(int(sub.split(":")[1]))
        return
    if sub == "manual":
        if st.button("← To do", key="adm-back-manual"):
            st.session_state.pop("adm_sub", None); st.rerun()
        verification_page()
        return
    st.markdown("# To do")
    if not t["count"]:
        st.success("All clear. Nothing needs you right now.", icon=":material/task_alt:")
    if t.get("storage_alert"):
        a = t["storage_alert"]
        st.warning(f"**Storage is {a['share'] * 100:.0f}% full** - {_size(a['used'])} of {_size(a['total'])}. "
                   "See System → Usage.", icon=":material/warning:")
    if t["approvals"]:
        st.markdown("### Lecturer approvals")
        with group("todo-appr"):
            for g in t["approvals"]:
                c = g["colleagues_can_approve"]
                _, right = row(f"ta-{g['institution_id']}", "shield", esc(g["university"]),
                               (f"{pl(c, 'verified lecturer')} there can also approve" if c
                                else "No verified lecturer there yet · only you can approve"),
                               f" <span class='ns-tag warn'>{g['waiting']} waiting</span>")
                if right.button("Check and approve", key=f"ta-go-{g['institution_id']}", type="primary"):
                    _open_approve(g["institution_id"])
    if t["manual"]:
        st.markdown("### Email verification requests")
        with group("todo-manual"):
            _, right = row("tm", "idcard", "Students whose code never arrived",
                           "They sent their student ID to be confirmed by hand",
                           f" <span class='ns-tag warn'>{t['manual']} waiting</span>")
            if right.button("Check", key="tm-go", type="primary"):
                st.session_state.adm_sub = "manual"; st.rerun()
    if t["domains"]:
        st.markdown("### Unknown email domains")
        for q in t["domains"]:
            domain_request_card(q)
    if t["failed_emails"]:
        st.markdown("### Emails that failed to send")
        with group("todo-mail"):
            for e in t["failed_emails"]:
                box, right = row(f"tf-{e['id']}", "mail", f"{esc(e['kind_label'])} to {esc(e['to'])}",
                                 f"{esc(e['error'])} · {_when(e['at'])} · {esc(e['university'])}", ratio=(2.4, 2))
                cols = right.container(key=f"nsbar-tf-{e['id']}").columns(3 if e["can_resend"] else 2)
                if cols[0].button("View", key=f"tf-v-{e['id']}"):
                    _email_dialog(e["id"])
                if e["can_resend"] and cols[1].button("Send again", key=f"tf-r-{e['id']}", type="primary"):
                    if call("POST", f"/admin/emails/{e['id']}/resend", ok="Sent again"):
                        st.rerun()
                if cols[-1].button("Dismiss", key=f"tf-d-{e['id']}"):
                    call("POST", f"/admin/emails/{e['id']}/dismiss"); st.rerun()
    if t["new_bugs"]:
        st.markdown("### Bug reports")
        with group("todo-bugs"):
            _, right = row("tb", "bug", "New bug reports", "From the bug button on every page",
                           f" <span class='ns-tag warn'>{t['new_bugs']} new</span>")
            if right.button("Open", key="tb-go", type="primary"):
                from notesynth.ui.common import go
                go("sys", **{"vt-sys": "bugs"})


# ------------------------------------------------------------------ Universities
def universities_list():
    st.markdown("# Universities")
    rows = call("GET", "/admin/usage/overview")
    if rows is None:
        return
    unis = rows["by_university"]
    q = st.text_input("Search", key="uni-q", placeholder="Search name, domain or country",
                      label_visibility="collapsed").strip().lower()
    shown = [u for u in unis if not q or q in (u["name"] + " " + " ".join(u["domains"]) + " " + u["country"]).lower()]
    if not shown:
        st.caption("No university matches.")
    with group("unis"):
        for u in shown:
            tags = "" if u["lecturers"] else " <span class='ns-tag warn'>No lecturer yet</span>"
            _, right = row(f"uni-{u['id']}", "uni", esc(u["name"]),
                           f"{' · '.join(esc(d) for d in u['domains'][:3])}" + (f" · {esc(u['country'])}" if u["country"] else "")
                           + f"<br>{pl(u['students'], 'student')} · {pl(u['lecturers'], 'lecturer')} · "
                             f"{pl(u['classes'], 'class')} · {_size(u['storage'])}", tags)
            if right.button("Open", key=f"uni-open-{u['id']}", type="primary"):
                _open_uni(u["id"])
    world = call("GET", "/admin/world-list") or {}
    if world.get("count"):
        st.caption(f"World list: {world['count']:,} universities · Hipo university-domains-list, MIT licence")
    with st.expander("Add a university"):
        n = st.session_state.get("uni-n", 0)
        name = st.text_input("Name", key=f"uni-name-{n}", placeholder="e.g. Sunway University")
        dom = st.text_input("Email domain", key=f"uni-dom-{n}", placeholder="e.g. sunway.edu.my",
                            help="A domain also covers its sub-domains (apu.edu.my covers mail.apu.edu.my).")
        ex = st.text_input("Other email domains (optional)", key=f"uni-ex-{n}", placeholder="e.g. apiit.edu.my",
                           help="Separate with commas.")
        if st.button("Add university", type="primary", key=f"uni-add-{n}") and name.strip() and dom.strip():
            if call("POST", "/admin/universities", json={"name": name, "email_domain": dom, "extra_domains": ex},
                    ok="University added"):
                st.session_state["uni-n"] = n + 1; st.rerun()


def university_page(iid):
    from notesynth.ui.common import here
    a, _, b = st.columns([1.2, 1.4, 1.6], vertical_alignment="bottom")
    if a.button("← Universities", key="uni-back"):
        st.session_state.pop("adm_uni", None); st.rerun()
    v = call("GET", f"/admin/universities/{iid}/detail")
    if v is None:
        return
    unis = sorted(call("GET", "/admin/universities") or [], key=lambda u: u["name"])
    ids = [u["id"] for u in unis]
    if iid in ids and len(ids) > 1:                  # the switcher: another university, same tab
        names = {u["id"]: u["name"] for u in unis}
        pick = b.selectbox("Switch university", ids, index=ids.index(iid), format_func=names.get,
                           key=f"uni-switch-{iid}", label_visibility="collapsed")
        if pick != iid:
            tab = st.session_state.get(f"vt-uni-{iid}") or st.session_state.get(f"_last-vt-uni-{iid}")
            _open_uni(pick, tab)
    here(v["name"])
    st.markdown(f"# {esc(v['name'])}")
    st.caption(" · ".join(x for x in [*v["domains"], v["country"], "World list" if v["source"] == "world" else "Added by admin"] if x))
    tab = view_tabs({"overview": "Overview", "people": f"People ({v['waiting']} waiting)" if v["waiting"] else "People",
                     "classes": "Classes", "emails": "Emails", "settings": "Settings"}, f"uni-{iid}")
    if tab == "overview":
        uni_overview(v)
    elif tab == "people":
        uni_people(v)
        _devices_dialog()
    elif tab == "classes":
        uni_classes(v)
    elif tab == "emails":
        _email_filters(f"u{iid}", iid)
    else:
        uni_settings(v)


def _waiting_banner(v, key):
    if v["waiting"]:
        a, b = st.columns([4, 1.6], vertical_alignment="center")
        a.info(f"**{pl(v['waiting'], 'lecturer request')}** waiting.", icon=":material/shield:")
        if b.button("Check and approve", key=f"wb-{key}-{v['id']}", type="primary", use_container_width=True):
            _open_approve(v["id"])


def uni_overview(v):
    n = v["numbers"]
    _waiting_banner(v, "ov")
    m = st.columns(4)
    m[0].metric("Storage used", _size(n.get("storage", 0)), help="Their notebook photos and files, profile pictures "
                "and ID photos. The shared database is not split by university.")
    m[1].metric("People", n.get("students", 0) + n.get("lecturers", 0))
    m[2].metric("Active (7 days)", n.get("active7", 0))
    m[3].metric("Model spend", _money(n.get("spend")), help=f"${n.get('spend', 0):.4f} on class-notes builds.")
    st.caption(f"{pl(n.get('students', 0), 'student')} · {pl(n.get('lecturers', 0), 'lecturer')} · "
               f"{pl(n.get('classes', 0), 'class')} · {pl(n.get('builds', 0), 'class-notes build')}"
               + (f" ({n['failed_builds']} failed)" if n.get("failed_builds") else ""))


def _devices(uid, key):
    """The Activity page's Devices window (signed in now, earlier devices, failed sign-ins, Sign out)."""
    if _ACTIVITY and st.button("Devices", key=key):
        st.session_state["_act_person"] = uid
        st.rerun()


def _devices_dialog():
    if _ACTIVITY and st.session_state.get("_act_person"):
        from notesynth.ui.activity import _person_dialog
        _person_dialog(st.session_state["_act_person"])


def uni_people(v):
    sub = view_tabs({"lecturers": f"Lecturers ({len(v['lecturers'])})", "students": f"Students ({len(v['students'])})"},
                    f"ppl-{v['id']}")
    if sub == "students":
        q = st.text_input("Search", key=f"stu-q-{v['id']}", placeholder="Search name or email",
                          label_visibility="collapsed").strip().lower()
        rows = [s for s in v["students"] if not q or q in (s["name"] + " " + s["email"]).lower()]
        if not rows:
            st.caption("No students." if not q else "Nobody matches.")
        if len(rows) > 60:
            st.caption(f"Showing 60 of {len(rows)}. Search to find others.")
        with group(f"stu-{v['id']}"):
            for s in rows[:60]:
                tag = "" if s["email_verified"] else " <span class='ns-tag warn'>Email not confirmed</span>"
                _, right = row(f"stu-{s['id']}", "user", esc(s["name"]),
                               f"{esc(s['email'])}<br>{pl(s['classes'], 'class')} · {_size(s['storage'])} · "
                               f"active {_ago(s['last_active'])}", tag)
                with right:
                    _devices(s["id"], f"stu-dev-{s['id']}")
        st.caption("Names, emails and classes only. Never anyone's notes, questions or chats.")
        return
    _waiting_banner(v, "pp")
    if not v["lecturers"]:
        st.caption("No verified lecturers yet.")
    with group(f"lec-{v['id']}"):
        for lec in v["lecturers"]:
            tag = (" <span class='ns-tag warn'>Not activated yet</span>" if lec["not_activated"]
                   else " <span class='ns-tag ok'>Verified</span>")
            box, right = row(f"lec-{lec['id']}", "user", esc(lec["name"]),
                             f"{esc(lec['email'])}" + (f" · {esc(lec['department'])}" if lec["department"] else "")
                             + f"<br>{esc(' · '.join(lec['classes'])) or 'No classes yet'} · active {_ago(lec['last_active'])}"
                             + (f"<br>Approved by {esc(lec['decided_by'])}" if lec["decided_by"] else ""), tag,
                             ratio=(2.4, 2))
            cols = right.container(key=f"nsbar-lec-{lec['id']}").columns(3 if lec["not_activated"] else 2)
            with cols[0]:
                _devices(lec["id"], f"lec-dev-{lec['id']}")
            if lec["not_activated"] and cols[1].button("Resend link", key=f"lec-rs-{lec['id']}"):
                call("POST", f"/lecturer-requests/{lec['id']}/resend-activation", ok="Activation link sent to both emails")
            k = f"lec-wd-{lec['id']}"
            if cols[-1].button("Withdraw access", key=k):
                st.session_state[k + "-ask"] = True
            if st.session_state.get(k + "-ask"):
                with box:
                    st.warning(f"Withdraw lecturer access from {lec['name']}? Their classes stay; they can't manage them.")
                    a, b, _ = st.columns([1.3, 1, 2])
                    if a.button("Yes, withdraw", key=k + "-yes", type="primary"):
                        call("POST", f"/lecturer-requests/{lec['id']}", json={"approve": False, "reason": "Access withdrawn"},
                             ok="Access withdrawn")
                        st.session_state.pop(k + "-ask", None); st.rerun()
                    if b.button("Cancel", key=k + "-no"):
                        st.session_state.pop(k + "-ask", None); st.rerun()
    if v["decisions"]:
        st.markdown("#### Declined or withdrawn")
        with group(f"dec-{v['id']}"):
            for d in v["decisions"]:
                _, right = row(f"dec-{d['id']}", "user", esc(d["name"]),
                               f"{esc(d['email'])} · {esc(d['reason'] or 'No reason given')}"
                               + (f" · by {esc(d['decided_by'])}" if d["decided_by"] else ""))
                if right.button("Reconsider", key=f"dec-rc-{d['id']}", help="Puts the request back under waiting."):
                    call("POST", f"/lecturer-requests/{d['id']}/reopen", ok="Back under waiting"); st.rerun()


def uni_classes(v):
    if not v["classes"]:
        st.caption("No classes yet.")
        return
    st.dataframe([{"Code": c["code"], "Class": c["name"], "Lecturer": c["lecturer"], "Students": c["students"],
                   "Files": _size(c["storage"]), "Status": c["status"]} for c in v["classes"]],
                 hide_index=True, use_container_width=True)
    st.caption("Class-wide figures only.")


def uni_settings(v):
    k = f"uni-edit-{v['id']}"
    nm = st.text_input("Name", v["name"], key=k + "-name")
    dm = st.text_input("Main email domain", v["email_domain"], key=k + "-dom")
    ex = st.text_input("Other email domains", ", ".join(v.get("extra_domains") or []), key=k + "-ex",
                       placeholder="e.g. apiit.edu.my", help="Separate with commas. Leave empty for none.")
    if st.button("Save", key=k + "-save", type="primary"):
        call("PATCH", f"/admin/universities/{v['id']}", json={"name": nm, "email_domain": dm, "extra_domains": ex},
             ok="Saved")


# ------------------------------------------------------------------ System
def usage_tab():
    v = call("GET", "/admin/usage/overview")
    if v is None:
        return
    s = v["storage"]
    disk = s["disk"]
    colours = ["#2f6690", "#5b8fc9", "#8fb3db", "#eb6834", "#c9a227", "#7d8590"]
    total = disk["total"] or 1
    other = max(0, disk["used"] - s["used"])
    bar = "".join(f"<i title='{esc(p['name'])}' style='width:{p['bytes'] / total * 100:.3f}%;background:{c}'></i>"
                  for p, c in zip(s["parts"], colours))
    bar += f"<i title='Other files on the server' style='width:{other / total * 100:.3f}%;background:#c9ccd1'></i>"
    legend = "".join(f"<span><i style='background:{c}'></i>{esc(p['name'])} <b>{_size(p['bytes'])}</b></span>"
                     for p, c in zip(s["parts"], colours) if p["bytes"])
    legend += f"<span><i style='background:#c9ccd1'></i>Other files on the server <b>{_size(other)}</b></span>"
    share = disk["used"] / total
    st.markdown(f"<div class='ns-store'><div class='ns-cap'>Storage used by NoteSynth</div>"
                f"<div class='ns-store-big'>{_size(s['used'])}</div>"
                f"<div class='ns-cap'>Disk: {_size(disk['used'])} used of {_size(disk['total'])} · "
                f"<b>{_size(disk['free'])} free</b> ({share * 100:.0f}% used)</div>"
                f"<div class='ns-meter'>{bar}</div><div class='ns-legend'>{legend}</div></div>", unsafe_allow_html=True)
    m = st.columns(4)
    m[0].metric("Active (7 days)", v["active7"], help="People who used NoteSynth in the last 7 days.")
    m[1].metric("Universities", v["universities"], help=f"{v['with_students']} with students.")
    m[2].metric("Classes", v["classes"])
    m[3].metric("Model spend", _money(v["spend"]), help=f"${v['spend']:.4f}. Class-notes builds, from token counts at "
                "DeepSeek's list price. Ask, photo reading and rewording are not included.")
    if v["history"]:
        st.markdown("#### Storage, last 8 weeks")
        top = max(h["bytes"] for h in v["history"]) or 1
        bars = "".join(f"<div><span>{_size(h['bytes'])}</span><i style='height:{h['bytes'] / top * 100:.1f}%'></i>"
                       f"<span>{h['day'][5:]}</span></div>" for h in v["history"])
        st.markdown(f"<div class='ns-spark'>{bars}</div>", unsafe_allow_html=True)
        if len(v["history"]) < 8:
            st.caption(f"History started {date(v['history'][0]['day'])}: one point is kept per week.")
    st.markdown("#### By university")
    rows = [{"University": u["name"], "Students": u["students"], "Lecturers": u["lecturers"], "Classes": u["classes"],
             "Storage (MB)": round(u["storage"] / 1048576, 1), "Builds": u["builds"], "Ask questions": u["ask"],
             "Active (7 days)": u["active7"], "Spend ($)": u["spend"]} for u in v["by_university"]]
    ev = st.dataframe(rows, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
                      key="usage-table")
    sel = (ev.selection.rows if ev and getattr(ev, "selection", None) else [])
    if sel:
        _open_uni(v["by_university"][sel[0]]["id"])
    st.caption("Click a row to open the university. Sort by clicking a column heading.")


def emails_tab():
    iid = st.session_state.get("adm_mail_u")
    if iid is not None:
        s = call("GET", "/admin/emails") or {"universities": []}
        name = next((u["university"] for u in s["universities"] if u["institution_id"] == (iid or None)), "")
        if st.button("← All universities", key="mail-back"):
            st.session_state.pop("adm_mail_u", None); st.rerun()
        st.markdown(f"#### {esc(name or 'No university')}")
        _email_filters(f"s{iid}", iid)
        return
    s = call("GET", "/admin/emails")
    if s is None:
        return
    st.caption(f"{pl(s['total'], 'email')} in the last {s['keep_days']} days"
               + (f" · {s['failed']} failed" if s["failed"] else ""))
    q = st.text_input("Find", key="mail-uq", placeholder="Find a university", label_visibility="collapsed").strip().lower()
    rows = [u for u in s["universities"] if not q or q in u["university"].lower()]
    if not rows:
        st.caption("No emails yet." if not q else "No university matches.")
    with group("mail-unis"):
        for u in rows:
            tag = f" <span class='ns-tag warn'>{u['failed']} failed</span>" if u["failed"] else ""
            _, right = row(f"mu-{u['institution_id']}", "uni", esc(u["university"]),
                           f"{pl(u['emails'], 'email')} · last {_when(u['last'])}", tag)
            if right.button("Show emails", key=f"mu-go-{u['institution_id']}", type="primary"):
                st.session_state.adm_mail_u = u["institution_id"] or 0; st.rerun()
    st.caption("Universities with no emails are left out. \"Sent\" means Brevo accepted the email; whether it reached "
               "the inbox is shown only in Brevo.")


def system_page(t):
    tabs = {"usage": "Usage", "emails": "Emails"}
    if _ACTIVITY:
        tabs["activity"] = "Activity"
    tabs["bugs"] = f"Bug reports ({t['new_bugs']})" if t["new_bugs"] else "Bug reports"
    st.markdown("# System")
    tab = view_tabs(tabs, "sys")
    if tab == "usage":
        usage_tab()
    elif tab == "emails":
        emails_tab()
    elif tab == "activity":
        from notesynth.ui.activity import activity_page
        activity_page(title=False)
    else:
        bugs_page(title=False)


ADMIN_CSS = """<style>
.stApp .ns-store{background:var(--ns-glass);border:1px solid var(--ns-edge);border-radius:18px;padding:16px 18px;
  box-shadow:var(--ns-shine);margin-bottom:12px}
.stApp .ns-store-big{font-size:2.2rem;font-weight:700;line-height:1.1}
.stApp .ns-meter{height:14px;border-radius:7px;background:rgba(127,127,127,.15);overflow:hidden;display:flex;margin:10px 0 8px}
.stApp .ns-meter i{display:block;height:100%}
.stApp .ns-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:.92rem;color:var(--ns-muted)}
.stApp .ns-legend span{display:inline-flex;align-items:center;gap:6px}.stApp .ns-legend b{color:var(--ns-fg)}
.stApp .ns-legend i{width:10px;height:10px;border-radius:3px;display:inline-block}
.stApp .ns-spark{display:flex;align-items:flex-end;gap:8px;height:110px;padding:8px 4px}
.stApp .ns-spark div{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;height:100%;justify-content:flex-end;
  font-size:.75rem;color:var(--ns-muted)}
.stApp .ns-spark i{display:block;width:100%;max-width:34px;border-radius:5px 5px 2px 2px;background:#2f6690}
.ns-email{background:rgba(127,127,127,.06);border:1px solid rgba(127,127,127,.25);border-radius:12px;padding:14px 16px;
  margin:10px 0;font-family:-apple-system,BlinkMacSystemFont,sans-serif;font-size:14px;line-height:1.55}
</style>"""


# ------------------------------------------------------------------ the admin app
def admin_home(user):
    if user.get("admin_needs_protection"):           # 18 Nov: two-step or a passkey before anything else
        protect_first(user)
        return
    page = st.session_state.get("page")
    if page in OLD_PAGES:                              # an address or bookmark from before 6 Dec
        st.session_state.page, sub = OLD_PAGES[page]
        if sub == "manual":
            st.session_state.adm_sub = "manual"
        elif sub:
            st.session_state["vt-sys"] = sub
    t = call("GET", "/admin/todo") or {"count": 0, "approvals": [], "manual": 0, "domains": [], "failed_emails": [],
                                       "new_bugs": 0, "storage_alert": None}
    items = [(f"To do · {t['count']}" if t["count"] else "To do", "todo", ITEMS[0][2]), ITEMS[1], ITEMS[2]]
    page = sidebar(user, items, "System administrator · all universities")
    st.markdown(ADMIN_CSS, unsafe_allow_html=True)
    if page in ("settings", "profile"):
        from notesynth.ui import account
        (account.settings_page if page == "settings" else account.profile_page)(user)
    elif page == "unis":
        iid = st.session_state.get("adm_uni")
        university_page(iid) if iid else universities_list()
    elif page == "sys":
        system_page(t)
    else:
        todo_page(t)
