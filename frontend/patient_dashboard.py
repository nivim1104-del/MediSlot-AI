"""Patient dashboard home, laid out like a modern patient portal."""
from datetime import date
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from booking import change_status
from config import risk_category
from patient_data import (dashboard_counts, my_appointments, next_appointment,
                          open_reschedule_ids, request_reschedule)
from reminders import patient_notifications
from reminder_response import show_reminder_prompts
from theme import (STATUS_COLORS, avatar_uri, badge, html, icon, style_fig)

CSS = """<style>
.ph-kpis { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:1rem; margin:.6rem 0 1.1rem 0; }
@media (max-width:1000px){ .ph-kpis { grid-template-columns:repeat(2,minmax(0,1fr)); } }
.ph-kpi { background:#fff; border:1px solid #E1EAF7; border-radius:18px; padding:.95rem 1.1rem; display:flex; justify-content:space-between; gap:.6rem; align-items:center; box-shadow:0 2px 10px rgba(11,42,91,.05); }
.ph-kpi .lab { color:#5B6B85; font-size:.82rem; font-weight:600; }
.ph-kpi .val { color:#0B2A5B; font-size:1.7rem; font-weight:800; line-height:1.15; }
.ph-kpi .sub { color:#7A8AA5; font-size:.78rem; }
.ph-kpi .ic { width:44px; height:44px; border-radius:13px; display:flex; align-items:center; justify-content:center; flex:none; }
.ph-appt { display:flex; align-items:center; gap:.9rem; padding:.7rem .2rem; border-bottom:1px solid #EEF3FB; flex-wrap:wrap; }
.ph-appt img { width:52px; height:52px; border-radius:50%; flex:none; }
.ph-appt .grow { flex:1 1 200px; min-width:0; }
.ph-appt .nm { font-weight:700; color:#0B2A5B; }
.ph-appt .sub { color:#5B6B85; font-size:.85rem; }
.ph-title { font-weight:800; color:#0B2A5B; font-size:1.05rem; margin:.1rem 0 .5rem 0; }
</style>"""
TONES = {"low": "green", "medium": "amber", "high": "red"}
BG = {"blue": ("#E4EEFD", "#1F5FD6"), "green": ("#DDF5E8", "#16A34A"),
      "amber": ("#FEF1D6", "#D98A06"), "teal": ("#D7F4F0", "#0E9488")}


def go(page):
    st.session_state["page"] = page
    st.rerun()


def flash_message(ok, text):
    st.session_state["flash"] = (ok, text)
    st.rerun()


def kpis(items):
    cells = []
    for label, value, sub, ic, tone in items:
        bg, fg = BG[tone]
        cells.append(f'<div class="ph-kpi"><div><div class="lab">{escape(label)}</div>'
                     f'<div class="val">{value}</div><div class="sub">{escape(sub)}</div></div>'
                     f'<div class="ic" style="background:{bg};color:{fg}">{icon(ic, 22)}</div></div>')
    return f'<div class="ph-kpis">{"".join(cells)}</div>'


def page_home(patient_id, profile):
    html(CSS)
    first = profile["full_name"].split()[0]
    left, right = st.columns([4, 1.3])
    left.markdown(f'<div class="ms-title">Welcome back, {escape(first)}!</div>'
                  f'<div class="ms-muted">Here is your appointment overview.</div>',
                  unsafe_allow_html=True)
    if right.button("Book appointment", type="primary", icon=":material/add:", use_container_width=True):
        go("Book Appointment")

    counts = dashboard_counts(patient_id)
    nxt = next_appointment(patient_id)
    notes = patient_notifications(patient_id)
    html(kpis([
        ("Next appointment", nxt["date"].strftime("%b %d") if nxt else "None",
         f'{nxt["doctor"]} · {nxt["time"]:%H:%M}' if nxt else "Nothing booked", "calendar", "blue"),
        ("Upcoming", counts["upcoming"], "Confirmed or pending", "clock", "teal"),
        ("Awaiting confirmation", counts["pending"], "Please confirm" if counts["pending"] else "All confirmed",
         "check", "amber"),
        ("Notifications", len(notes), "Reminders and updates", "bell", "green")]))

    rows = my_appointments(patient_id)
    requested = open_reschedule_ids(patient_id)
    upcoming = [a for a in rows if a["status"] in ("pending", "confirmed") and a["date"] >= date.today()]
    upcoming.sort(key=lambda a: (a["date"], a["time"]))

    main, side = st.columns([3, 1.5])
    with main:
        with st.container(border=True):
            html('<div class="ph-title">Upcoming appointments</div>')
            if not upcoming:
                st.caption("No upcoming appointments. Use Book appointment to make one.")
            for a in upcoming[:3]:
                html(f'<div class="ph-appt"><img src="{avatar_uri(a["avatar"] or "a1")}"/>'
                     f'<div class="grow"><div class="nm">{escape(a["doctor"])}</div>'
                     f'<div class="sub">{escape(a["department"])} · {a["date"]:%a, %b %d} at {a["time"]:%H:%M}'
                     f' · {escape(a["location"])}</div></div><div>{badge(a["status"])}'
                     f'{" " + badge("Reschedule requested", "blue") if a["id"] in requested else ""}</div></div>')
                c1, c2, c3 = st.columns(3)
                if a["status"] == "pending" and c1.button("Confirm", key=f"hc{a['id']}", type="primary"):
                    ok = change_status(a["id"], patient_id, "confirmed")
                    flash_message(ok, "Appointment confirmed." if ok else "Could not confirm it.")
                if c2.button("Reschedule", key=f"hr{a['id']}", disabled=a["id"] in requested):
                    flash_message(*request_reschedule(patient_id, a["id"]))
                if c3.button("Cancel", key=f"hx{a['id']}"):
                    go("My Appointments")
            if len(upcoming) > 3 and st.button("View all appointments"):
                go("My Appointments")

        with st.container(border=True):
            past = pd.DataFrame(rows)
            if past.empty:
                st.caption("Your appointment history chart appears after your first booking.")
            else:
                past["month"] = past["date"].map(lambda d: d.strftime("%Y-%m"))
                grouped = past.groupby(["month", "status"]).size().reset_index(name="appointments")
                fig = px.bar(grouped.sort_values("month"), x="month", y="appointments", color="status",
                             color_discrete_map=STATUS_COLORS, title="My appointments by month")
                st.plotly_chart(style_fig(fig, 260), use_container_width=True)

    with side:
        with st.container(border=True):
            html('<div class="ph-title">Quick actions</div>')
            if st.button("Book new appointment", use_container_width=True, type="primary",
                         icon=":material/event:", key="qa_book"):
                go("Book Appointment")
            if st.button("My appointments", use_container_width=True, icon=":material/list_alt:", key="qa_my"):
                go("My Appointments")
            if st.button("Notifications", use_container_width=True, icon=":material/notifications:", key="qa_n"):
                go("Notifications")
            if st.button("My profile", use_container_width=True, icon=":material/person:", key="qa_p"):
                go("Profile")

        with st.container(border=True):
            html('<div class="ph-title">Attendance outlook</div>')
            if nxt and nxt["risk_score"] is not None:
                cat = risk_category(nxt["risk_score"])
                html(f'<div class="ms-risk" style="min-width:0"><div class="ms-muted">Next appointment</div>'
                     f'<div class="big">{round((1 - nxt["risk_score"]) * 100)}%</div>'
                     f'{badge(cat.title() + " risk", TONES[cat])}</div>')
                st.caption("An estimate from past appointment patterns. It never changes your booking.")
            else:
                st.caption("Shown once you have an upcoming appointment.")

        with st.container(border=True):
            html('<div class="ph-title">Recent notifications</div>')
            if not notes:
                st.caption("No notifications yet.")
            for created, message in notes[:3]:
                html(f'<div class="ph-appt"><div class="grow"><div class="sub">{escape(str(created)[:16])}</div>'
                     f'<div>{escape(message)}</div></div></div>')