from datetime import date, timedelta
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from admin import doctors_table, mark_outcome, patients_table
from admin_data import appointments_full, summary, upcoming_open
from admin_overview import page_overview
from reminders import send_flagged, send_reminder, upcoming_reminders
from theme import (RISK_COLORS, STATUS_COLORS, badge, brand_html, chip_html,
                   html, icon, note_html, stat_grid_html, style_fig, title_html)
from waiting import (approve_reassignment, candidates, freed_slots,
                     waiting_table)

OPEN = ["pending", "confirmed"]
PAGES = [("Dashboard", ":material/dashboard:"),
         ("Appointments", ":material/calendar_month:"),
         ("AI Predictions", ":material/psychology:"),
         ("Reminders", ":material/notifications:"),
         ("Waiting List", ":material/hourglass_top:"),
         ("Patients", ":material/groups:"),
         ("Doctors", ":material/stethoscope:")]
CONFIG = {
    "Attendance %": st.column_config.ProgressColumn(
        "Attendance %", min_value=0, max_value=100, format="%.0f%%"),
    "No-show %": st.column_config.NumberColumn("No-show %", format="%.1f%%"),
}
RISK_TONE = {"low": "green", "medium": "amber", "high": "red"}


def go(page):
    st.session_state["admin_page"] = page
    st.rerun()


def flash_message(ok, text):
    st.session_state["flash"] = (ok, text)
    st.rerun()


def pct(value):
    return "-" if value is None else f"{value:.1f}%"


def prediction_view(df):
    """Readable table: attendance and no-show percentages side by side."""
    return pd.DataFrame({
        "ID": df["id"], "Date": df["date"], "Time": df["time"],
        "Patient": df["patient"], "Doctor": df["doctor"],
        "Department": df["department"], "Location": df["location"],
        "Attendance %": df["attendance_pct"], "No-show %": df["noshow_pct"],
        "Risk": df["category"].map(lambda c: c.title() if isinstance(c, str) else "-"),
        "Prediction": df["prediction"], "Confirmation": df["confirmation"],
        "Status": df["status"].str.replace("_", " ").str.title()})


def show_table(df, key, size=12, columns=None):
    """Sortable table with simple paging."""
    view = prediction_view(df)
    if columns:
        view = view[columns]
    pages = max(1, -(-len(view) // size))
    page = 1
    if pages > 1:
        page = int(st.number_input("Page", 1, pages, 1, key=f"page_{key}"))
    st.dataframe(view.iloc[(page - 1) * size: page * size], hide_index=True,
                 use_container_width=True, column_config=CONFIG)
    st.caption(f"{len(view)} appointments · page {page} of {pages}. "
               "Click a column heading to sort.")


def sidebar(user):
    page = st.session_state.get("admin_page", "Dashboard")
    with st.sidebar:
        html(brand_html("Hospital Admin"))
        html(chip_html(user["email"], "Administrator"))
        for name, ic in PAGES:
            if st.button(name, key=f"anav_{name}", icon=ic,
                         use_container_width=True,
                         type="primary" if page == name else "secondary"):
                go(name)
    return page


# ---------------- Dashboard ----------------
def page_dashboard(df):
    sm = summary(df)
    counts = df["status"].value_counts()
    n = lambda key: int(counts.get(key, 0))
    html(title_html("Dashboard", "Appointments, attendance and predictions at a glance."))
    html(stat_grid_html([
        ("Total appointments", len(df), "calendar", "blue"),
        ("Attended", n("attended"), "check", "green"),
        ("Missed (no-show)", n("no_show"), "x", "red"),
        ("Confirmed", n("confirmed"), "shield", "teal"),
        ("Pending confirmation", n("pending"), "clock", "amber"),
        ("Cancelled", n("cancelled"), "x", "navy"),
        ("Expected attendance (upcoming)", pct(sm["attend_rate"]), "user", "green"),
        ("Predicted no-show risk (upcoming)", pct(sm["noshow_rate"]), "chart", "amber")]))

    if df.empty:
        html('<div class="ms-card"><div class="ms-muted">No appointments yet. '
             'Charts appear after the first booking.</div></div>')
        return

    left, right = st.columns([3, 2])
    with left.container(border=True):
        by_day = df.groupby(["date", "status"]).size().reset_index(name="appointments")
        fig = px.bar(by_day, x="date", y="appointments", color="status",
                     color_discrete_map=STATUS_COLORS, title="Appointments by day")
        st.plotly_chart(style_fig(fig), use_container_width=True)
    with right.container(border=True):
        if sm["scored"]:
            risk = pd.DataFrame({"risk": ["Low", "Medium", "High"],
                                 "appointments": [sm["low"], sm["medium"], sm["high"]]})
            fig = px.pie(risk, names="risk", values="appointments", hole=0.62,
                         color="risk", color_discrete_map=RISK_COLORS,
                         title="No-show risk (upcoming)")
            st.plotly_chart(style_fig(fig), use_container_width=True)
        else:
            st.info("No upcoming appointments with a prediction.")

    left, right = st.columns([3, 2])
    with left.container(border=True):
        dept = (df.groupby("department").size().sort_values()
                .reset_index(name="appointments"))
        fig = px.bar(dept, x="appointments", y="department", orientation="h",
                     title="Appointments by department")
        fig.update_traces(marker_color="#1F5FD6")
        st.plotly_chart(style_fig(fig), use_container_width=True)
    with right.container(border=True):
        done = df[df["status"].isin(["attended", "no_show"])]
        if done.empty:
            st.info("Attended vs missed appears once outcomes are recorded.")
        else:
            outcome = done["status"].value_counts().reset_index()
            outcome.columns = ["status", "appointments"]
            fig = px.pie(outcome, names="status", values="appointments", hole=0.62,
                         color="status", color_discrete_map=STATUS_COLORS,
                         title="Attended vs missed")
            st.plotly_chart(style_fig(fig), use_container_width=True)

    html('<div class="ms-section">Upcoming appointments</div>')
    up = upcoming_open(df)
    if up.empty:
        st.info("No upcoming open appointments.")
    else:
        show_table(up, "dash", size=8, columns=[
            "ID", "Patient", "Doctor", "Department", "Date", "Time",
            "Attendance %", "Risk", "Confirmation"])

    html('<div class="ms-section">Quick actions</div>')
    a, b, c, d = st.columns(4)
    if a.button("View appointments", use_container_width=True):
        go("Appointments")
    if b.button("View AI predictions", use_container_width=True, type="primary"):
        go("AI Predictions")
    if c.button("Send reminders", use_container_width=True):
        go("Reminders")
    if d.button("Manage waiting list", use_container_width=True):
        go("Waiting List")


# ---------------- Appointments ----------------
def page_appointments(user, df):
    html(title_html("Appointments", "Search, filter and record outcomes."))
    c1, c2, c3 = st.columns([2, 2, 2])
    search = c1.text_input("Search patient or doctor")
    statuses = c2.multiselect("Status", ["pending", "confirmed", "attended",
                                         "no_show", "cancelled"], default=OPEN)
    dept = c3.multiselect("Department", sorted(df["department"].unique()))
    view = df[df["status"].isin(statuses)]
    if dept:
        view = view[view["department"].isin(dept)]
    if search.strip():
        needle = search.strip().lower()
        view = view[view["patient"].str.lower().str.contains(needle, regex=False)
                    | view["doctor"].str.lower().str.contains(needle, regex=False)]
    if st.checkbox("Only appointments that need follow-up (high risk)"):
        view = view[view["category"] == "high"]
    show_table(view.sort_values(["date", "time"]), "appts")

    html('<div class="ms-section">Record outcome</div>')
    due = df[df["status"].isin(OPEN) & (df["date"] <= date.today())]
    if due.empty:
        st.info("No open appointments are due for an outcome yet.")
        return
    choice = st.selectbox(
        "Appointment", due.to_dict("records"),
        format_func=lambda r: f"#{r['id']} · {r['date']} {r['time']} · "
                              f"{r['patient']} · {r['doctor']}")
    a, b, _ = st.columns([1, 1, 2])
    for column, label, outcome in ((a, "Mark attended", "attended"),
                                   (b, "Mark no-show", "no_show")):
        if column.button(label, key=outcome, use_container_width=True):
            ok = mark_outcome(user, int(choice["id"]), outcome)
            flash_message(ok, "Outcome saved." if ok else "Could not save it.")


# ---------------- AI Predictions ----------------
def prediction_card(r):
    """Patient-level card: what the model estimates, and what the patient did."""
    reminder = badge("Reminder sent", "teal") if r["reminders"] else badge("Reminder not sent", "navy")
    if r["risk_score"] is None or pd.isna(r["risk_score"]):
        numbers = ('<div class="ms-risk"><div class="ms-muted">Attendance probability</div>'
                   '<div class="big">-</div><div class="ms-muted">No prediction stored</div></div>')
    else:
        tone = RISK_TONE[r["category"]]
        numbers = (
            f'<div class="ms-risk"><div class="ms-muted">Attendance probability</div>'
            f'<div class="big">{r["attendance_pct"]:.0f}%</div></div>'
            f'<div class="ms-risk"><div class="ms-muted">No-show probability</div>'
            f'<div class="big">{r["noshow_pct"]:.0f}%</div>'
            f'{badge(r["category"].title() + " risk", tone)}</div>')
    return (
        f'<div class="ms-card"><div class="ms-row"><div class="ms-grow">'
        f'<div class="ms-h3">{escape(r["patient"])}</div>'
        f'<div class="ms-muted">{escape(r["department"])} · {escape(r["doctor"])} · '
        f'Appointment #{r["id"]}</div>'
        f'<div class="ms-meta"><span>{icon("calendar", 17)} {r["date"]:%A, %b %d, %Y}</span>'
        f'<span>{icon("clock", 17)} {r["time"]}</span>'
        f'<span>{icon("pin", 17)} {escape(r["location"])}</span></div>'
        f'<div>{reminder} {badge(r["confirmation"], "blue")} '
        f'{badge(r["prediction"], "navy")}</div></div>{numbers}</div></div>')


def page_predictions(user, df):
    html(title_html("AI predictions",
                    "How likely each patient is to attend, estimated from past appointment patterns."))
    sm = summary(df)
    if sm["scored"]:
        html(stat_grid_html([
            ("Expected to attend", pct(sm["attend_rate"]), "check", "green"),
            ("Expected no-shows", f'{sm["expected_miss"]:.1f} of {sm["scored"]}', "x", "red"),
            ("Low risk", sm["low"], "shield", "green"),
            ("Medium risk", sm["medium"], "clock", "amber"),
            ("High risk (follow up)", sm["high"], "bell", "red"),
            ("No reply to reminder", sm["no_response"], "bell", "navy"),
            ("Patients who confirmed", sm["confirmed"], "check", "teal"),
            ("Open upcoming appointments", sm["upcoming"], "calendar", "blue")]))
        html(note_html(
            f"<b>How to read this.</b> Across {sm['scored']} upcoming appointments the model expects about "
            f"{sm['attend_rate']:.0f}% of patients to attend, so roughly {sm['expected_attend']:.1f} attendees and "
            f"{sm['expected_miss']:.1f} no-shows. Those are statistical expectations, not a list of named "
            "patients. A High-risk label means the appointment is worth an extra reminder or a call. "
            "It never cancels a booking, and a missing reply to a reminder does not count as a no-show.",
            "info", "chart"))
    else:
        st.info("No upcoming appointment has a prediction yet. Predictions are saved when a booking is made.")

    html('<div class="ms-section">Filter predictions</div>')
    c1, c2, c3 = st.columns(3)
    scope = c1.selectbox("Show", ["Upcoming open appointments", "All appointments"])
    risk = c2.multiselect("Risk", ["Low", "Medium", "High"])
    conf = c3.multiselect("Confirmation", sorted(df["confirmation"].unique()))
    d1, d2, d3 = st.columns(3)
    dept = d1.multiselect("Department", sorted(df["department"].unique()))
    doctor = d2.multiselect("Doctor", sorted(df["doctor"].unique()))
    search = d3.text_input("Search patient")

    view = upcoming_open(df) if scope.startswith("Upcoming") else df
    if risk:
        view = view[view["category"].isin([r.lower() for r in risk])]
    if conf:
        view = view[view["confirmation"].isin(conf)]
    if dept:
        view = view[view["department"].isin(dept)]
    if doctor:
        view = view[view["doctor"].isin(doctor)]
    if search.strip():
        view = view[view["patient"].str.lower().str.contains(search.strip().lower(), regex=False)]
    view = view.sort_values(["noshow_pct", "date"], ascending=[False, True], na_position="last")

    show_table(view, "pred", size=10)

    html('<div class="ms-section">Patient prediction card</div>')
    if view.empty:
        st.info("No appointments match these filters.")
        return
    choice = st.selectbox(
        "Appointment", view.to_dict("records"),
        format_func=lambda r: f"#{r['id']} · {r['date']} {r['time']} · {r['patient']}")
    html(prediction_card(choice))
    if choice["status"] in OPEN and choice["date"] >= date.today() and not choice["reminders"]:
        if st.button("Send reminder to this patient", type="primary"):
            flash_message(*send_reminder(user, int(choice["id"])))


# ---------------- Reminders ----------------
def page_reminders(user):
    html(title_html("Reminders", "Remind patients before their appointment. Reminders are simulated for now."))
    days = st.slider("Show appointments in the next (days)", 1, 7, 3)
    due = upcoming_reminders(days)
    if due.empty:
        st.info("No open appointments in this period.")
        return
    shown = due.assign(
        risk=(due["risk_score"] * 100).round(1).astype(str) + "%",
        flagged=due["flagged"].map({1: "yes", 0: "no"}).fillna("-"),
        reminder=due["reminders_sent"].map(lambda n: "sent" if n else "not sent"))
    shown["risk"] = shown["risk"].replace("nan%", "-")
    st.dataframe(shown[["id", "date", "time", "patient", "doctor", "status",
                        "risk", "flagged", "reminder"]],
                 hide_index=True, use_container_width=True)
    if st.button("Send reminders to all flagged appointments", type="primary"):
        flash_message(True, f"{send_flagged(user, days)} reminder(s) saved (simulated).")
    pending = due[due["reminders_sent"] == 0]
    if not pending.empty:
        one = st.selectbox("Or remind one patient", pending.to_dict("records"),
                           format_func=lambda r: f"#{r['id']} · {r['date']} {r['time']} · {r['patient']}")
        if st.button("Send reminder"):
            flash_message(*send_reminder(user, int(one["id"])))
    st.caption("Reminders are saved in the database. A real SMS or WhatsApp service can be connected later.")


# ---------------- Waiting list ----------------
def page_waiting(user):
    html(title_html("Waiting list", "Offer cancelled slots to patients who are waiting."))
    wait_df = waiting_table()
    html('<div class="ms-section">Patients waiting</div>')
    if wait_df.empty:
        st.info("Nobody is waiting.")
    else:
        st.dataframe(wait_df, hide_index=True, use_container_width=True)
    html('<div class="ms-section">Slots freed by cancellations</div>')
    slots = freed_slots()
    if not slots:
        st.info("No cancelled slots are free right now.")
    else:
        slot = st.selectbox(
            "Freed slot", slots,
            format_func=lambda s: f"{s['date']} {s['time'].strftime('%H:%M')}"
                                  f" · {s['doctor']} ({s['specialty']})")
        options = candidates(slot)
        if not options:
            st.info("No waiting-list patient matches this slot.")
        else:
            pick = st.selectbox("Suggested patients (first come, first served)", options,
                                format_func=lambda c: f"{c['patient']} · joined {str(c['joined'])[:10]}")
            if st.button("Approve and book this patient", type="primary"):
                flash_message(*approve_reassignment(user, pick["waiting_id"], slot))
    st.caption("A slot is only offered after a real cancellation, and only staff approval books it. "
               "A high risk score never releases a slot.")


def show_admin(user):
    if user["role"] != "admin":
        st.error("Admins only.")
        return
    page = sidebar(user)
    flash = st.session_state.pop("flash", None)
    if flash:
        (st.success if flash[0] else st.error)(flash[1])

    df = appointments_full()
    if page == "Appointments":
        page_appointments(user, df)
    elif page == "AI Predictions":
        page_predictions(user, df)
    elif page == "Reminders":
        page_reminders(user)
    elif page == "Waiting List":
        page_waiting(user)
    elif page == "Patients":
        html(title_html("Patients"))
        st.dataframe(patients_table(), hide_index=True, use_container_width=True)
    elif page == "Doctors":
        html(title_html("Doctors"))
        st.dataframe(doctors_table(), hide_index=True, use_container_width=True)
    else:
        page_overview(df)