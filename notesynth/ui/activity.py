"""
Activity (16 Nov 2026) - the system administrator's Activity page, and the small "still here" reports that make
guest activity and "online now" possible. Backend and removal steps: notesynth/services/activity.py.
"""
import html as _html

import httpx
import streamlit as st

from notesynth.config import API_URL

from notesynth.services.activity import ENABLED  # noqa: E402


# ------------------------------------------------------------------ "still here" (everyone)
def _guest_page() -> str:
    s = st.session_state
    if s.get("pending_join"):
        return "Join link"
    if s.get("mfa_ticket"):
        return "Two-step verification"
    view = s.get("auth_view")
    if view in ("signin", "signup"):
        if s.get("vt-auth", view) != "signup":
            return "Sign in"
        return "Lecturer access request" if s.get("vt-who") == "lecturer" else "Create account"
    if view == "activate":
        return "Activate account"
    return {"forgot": "Forgot password", "reset": "Choose a new password", "checkemail": "Check your email"}.get(
        view, "Home page")


@st.fragment(run_every=60)
def _heartbeat():
    """Runs with the page and then once a minute on its own (it redraws nothing). Signed out: reports the page this
    visitor is on. Signed in: touches the sign-in, so "last active" stays current while someone reads."""
    from notesynth.ui.common import client_headers
    try:
        if st.session_state.get("token"):
            httpx.get(API_URL + "/me", timeout=5,
                      headers={"Authorization": f"Bearer {st.session_state.token}", **client_headers()})
        else:
            httpx.post(API_URL + "/activity/guest-ping", json={"page": _guest_page()}, headers=client_headers(),
                       timeout=5)
    except Exception:
        pass


def heartbeat():
    if ENABLED:
        _heartbeat()


# ------------------------------------------------------------------ the administrator's page
def _e(s):
    return _html.escape(str(s or ""))


def _ago(iso, word="active"):
    from datetime import datetime, timezone
    if not iso:
        return ""
    t = datetime.fromisoformat(iso)
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    m = int((datetime.now(timezone.utc) - t).total_seconds() // 60)
    if m < 2:
        return f"{word} now" if word else "just now"
    if m < 60:
        return f"{word} {m} min ago".strip()
    if m < 48 * 60:
        return f"{word} {m // 60} h ago".strip()
    return f"{word} {m // (24 * 60)} days ago".strip()


def _where(r):
    bits = [f"IP {_e(r['ip'])}" if r.get("ip") else "IP unknown"]
    if r.get("first_ip") and r.get("first_ip") != r.get("ip"):
        bits[0] += f" (signed in from {_e(r['first_ip'])})"
    if r.get("place"):
        bits.append(_e(r["place"]))
    if r.get("time_zone"):
        bits.append(_e(r["time_zone"]))
    return " · ".join(bits)


ICON = {"Phone": "phone", "Tablet": "tablet", "Computer": "laptop", "Program": "terminal"}
ROLE = {"student": "Student", "lecturer": "Lecturer", "admin": "Admin"}


def _match(r, q, role, dtype):
    if role and ROLE.get(r.get("role"), "Guest" if "label" in r else "") != role:
        return False
    if dtype and r.get("device_type") != dtype:
        return False
    if q:
        hay = " ".join(str(v) for v in r.values() if isinstance(v, str)).lower()
        return q in hay
    return True


def _person_button(r, key):
    if st.button("Devices", key=key):
        st.session_state["_act_person"] = r["user_id"]
        st.rerun()


def _forget_person():
    st.session_state.pop("_act_person", None)


@st.dialog("Devices", width="large", on_dismiss=_forget_person)
def _person_dialog(user_id):
    from notesynth.ui.common import call, confirm_delete, row_html
    p = call("GET", f"/admin/activity/users/{user_id}")
    if p is None:
        return
    u = p["user"]
    st.markdown(f"### {_e(u['name'])}")
    st.caption(f"{u['email']} · {ROLE.get(u['role'], u['role'])}")
    st.markdown("#### Signed in now")
    if not p["signed_in"]:
        st.caption("None.")
    for r in p["signed_in"]:
        a, b = st.columns([4, 1.3], vertical_alignment="center")
        a.markdown(row_html(ICON.get(r["device_type"], "devices"), f"{_e(r['device'])} · {_e(r['device_type'])}",
                            f"{_where(r)}<br>Signed in {_ago(r['signed_in'], '')} with "
                            f"{_e(r['method'].lower())} · {_ago(r['last_active'])}"), unsafe_allow_html=True)
        with b:
            confirm_delete(f"act-so-{r['id']}", lambda i=r["id"]: call(
                "POST", f"/admin/activity/sessions/{i}/sign-out", ok="Signed out - that device has to sign in again"),
                label="Sign out", question="Sign this device out?", yes="Yes, sign out", kind="primary")
    st.markdown("#### Earlier devices")
    if not p["earlier"]:
        st.caption("None in the last 90 days.")
    for r in p["earlier"]:
        st.markdown(row_html(ICON.get(r["device_type"], "devices"), f"{_e(r['device'])} · {_e(r['device_type'])}",
                             f"{_where(r)}<br>Signed in {_ago(r['signed_in'], '')} · ended {_ago(r['ended'], '')}"
                             f" - {_e((r['how'] or '').lower())}"), unsafe_allow_html=True)
    st.markdown("#### Failed sign-ins")
    if not p["failed"]:
        st.caption("None in the last 30 days.")
    for f in p["failed"]:
        times = f" · {f['count']} times" if f["count"] > 1 else ""
        st.markdown(row_html("alert", f"{_e(f['what'])}{times}",
                             f"{_e(f['device'])} · {_e(f['device_type'])}<br>{_where(f)}<br>{_ago(f['last'], '')}"),
                    unsafe_allow_html=True)
    if st.button("Close", key="act-close"):
        st.session_state.pop("_act_person", None)
        st.rerun()


def activity_page(title=True):
    from notesynth.ui.common import call, group, row, view_tabs
    if title:
        st.markdown("# Activity")
    v = call("GET", "/admin/activity")
    if v is None:
        return
    c = v["counts"]
    cols = st.columns(4)
    cols[0].metric("Users online", c["users_online"])
    cols[1].metric("Guests online", c["guests_online"])
    cols[2].metric("Sign-ins (7 days)", c["signins_7d"])
    cols[3].metric("Failed sign-ins (24 h)", c["failed_24h"])
    for a in v["alerts"]:
        st.error(f"**Possible password guessing:** {a['tries']} failed sign-ins on {a['accounts']} accounts from "
                 f"{a['ip']}" + (f" ({a['place']})" if a["place"] else "") + " in the last hour.",
                 icon=":material/warning:")

    tab = view_tabs({"users": f"Active users ({len(v['active'])})", "guests": f"Guest activity ({len(v['guests'])})",
                     "past": "Past activity"}, "act")
    f1, f2, f3 = st.columns([2.2, 1, 1])
    q = f1.text_input("Search", placeholder="Search name, email, IP, place or device", key="act-q",
                      label_visibility="collapsed").strip().lower()
    role = "" if tab == "guests" else f2.selectbox("Who", ["Everyone", "Student", "Lecturer", "Admin"], key="act-role",
                                                  label_visibility="collapsed")
    role = "" if role == "Everyone" else role
    dtype = f3.selectbox("Device", ["Any device", "Phone", "Tablet", "Computer"], key="act-type",
                         label_visibility="collapsed")
    dtype = "" if dtype == "Any device" else dtype

    if tab == "users":
        rows = [r for r in v["active"] if _match(r, q, role, dtype)]
        if not rows:
            st.caption("Nobody is signed in and active right now.")
        with group("act-users"):
            for r in rows:
                _, right = row(f"act-u-{r['id']}", ICON.get(r["device_type"], "devices"),
                               f"{_e(r['name'])} · {ROLE.get(r['role'], r['role'])}",
                               f"{_e(r['email'])}<br>{_e(r['device'])} · {_e(r['device_type'])} · {_e(r['method'])}<br>"
                               f"{_where(r)}<br>Signed in {_ago(r['signed_in'], '')} · {_ago(r['last_active'])}")
                with right:
                    _person_button(r, f"act-ub-{r['id']}")
    elif tab == "guests":
        rows = [r for r in v["guests"] if _match(r, q, "", dtype)]
        if not rows:
            st.caption("No guests right now.")
        with group("act-guests"):
            for r in rows:
                st.markdown(row_html_(ICON.get(r["device_type"], "devices"), f"{_e(r['label'])} · {_e(r['page'])}",
                                      f"{_e(r['path'])}<br>{_e(r['device'])} · {_e(r['device_type'])}<br>{_where(r)}<br>"
                                      f"Arrived {_ago(r['arrived'], '')} · {_ago(r['last_active'])}"),
                            unsafe_allow_html=True)
    else:
        kind = st.segmented_control("Show", ["All", "Sign-ins", "Failed sign-ins", "Guest visits"], default="All",
                                    key="act-kind", label_visibility="collapsed") or "All"
        items = []
        if kind in ("All", "Sign-ins"):
            items += [("s", r["last_active"], r) for r in v["past"]["signins"] if _match(r, q, role, dtype)]
        if kind in ("All", "Failed sign-ins"):
            items += [("f", r["last"], r) for r in v["past"]["failed"] if _match(r, q, role, dtype)]
        if kind in ("All", "Guest visits") and not role:
            items += [("g", r["last_active"], r) for r in v["past"]["guests"] if _match(r, q, "", dtype)]
        items.sort(key=lambda x: x[1] or "", reverse=True)
        if not items:
            st.caption("Nothing here.")
        if len(items) > 150:
            st.caption(f"Showing the newest 150 of {len(items)}. Search to find older ones.")
        with group("act-past"):
            for n, (k, _, r) in enumerate(items[:150]):
                if k == "s":
                    ended = (f" · ended {_ago(r['ended'], '')} - {_e((r['how'] or '').lower())}" if r["ended"]
                             else " · still signed in")
                    _, right = row(f"act-p-{n}", ICON.get(r["device_type"], "devices"),
                                   f"{_e(r['name'])} · {ROLE.get(r['role'], r['role'])}",
                                   f"Sign-in · {_e(r['device'])} · {_e(r['device_type'])} · {_e(r['method'])}<br>"
                                   f"{_where(r)}<br>Signed in {_ago(r['signed_in'], '')} · {_ago(r['last_active'])}{ended}")
                    with right:
                        _person_button(r, f"act-pb-{n}")
                elif k == "f":
                    times = f" · {r['count']} times" if r["count"] > 1 else ""
                    _, right = row(f"act-p-{n}", "alert", f"{_e(r['name'])} · {_e(r['what'])}{times}",
                                   f"Failed sign-in · {_e(r['device'])} · {_e(r['device_type'])}<br>{_where(r)}<br>"
                                   f"{_ago(r['last'], '')}")
                    with right:
                        _person_button(r, f"act-pb-{n}")
                else:
                    became = r["became"]
                    who = (f" · became <b>{_e(became['name'])}</b>" + (" (new account)" if became["new_account"] else "")
                           if became else "")
                    st.markdown(row_html_(ICON.get(r["device_type"], "devices"), f"{_e(r['label'])}{who}",
                                          f"Guest visit · {_e(r['path'])}<br>{_e(r['device'])} · {_e(r['device_type'])}"
                                          f"<br>{_where(r)}<br>Arrived {_ago(r['arrived'], '')} · {_ago(r['last_active'])}"),
                                unsafe_allow_html=True)
    if st.session_state.get("_act_person"):
        _person_dialog(st.session_state["_act_person"])


def row_html_(icon, title, caption):
    from notesynth.ui.common import row_html
    return row_html(icon, title, caption)
