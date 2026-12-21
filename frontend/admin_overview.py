"""Admin dashboard laid out like a modern hospital SaaS overview."""
from datetime import date, timedelta
from html import escape

import pandas as pd
import plotly.express as px
import streamlit as st

from admin_data import summary, upcoming_open
from admin_responses import latest_responses_panel
from overview_data import (cancellation_reasons, doctor_panel, hospital_counts,
                           registrations, waiting_by_department)
from theme import (RISK_COLORS, STATUS_COLORS, avatar_uri, badge, html, icon,
                   style_fig)

CSS = """<style>
.ms-head { display:flex; align-items:center; justify-content:space-between; gap:1rem; flex-wrap:wrap; margin-bottom:.4rem; }
.ms-bell { position:relative; display:inline-flex; width:44px; height:44px; border-radius:14px; background:#fff;
  border:1px solid #E1EAF7; align-items:center; justify-content:center; color:#0B2A5B; }
.ms-bell b { position:absolute; top:-6px; right:-6px; background:#DC2626; color:#fff; border-radius:999px;
  font-size:.7rem; min-width:20px; height:20px; display:flex; align-items:center; justify-content:center; padding:0 4px; }
.ms-kpis { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:1rem; margin:.6rem 0 1.1rem 0; }
@media (max-width:1000px){ .ms-kpis { grid-template-columns:repeat(2,minmax(0,1fr)); } }
.ms-kpi { background:#fff; border:1px solid #E1EAF7; border-radius:18px; padding:.95rem 1.1rem; position:relative;
  box-shadow:0 2px 10px rgba(11,42,91,.05); transition:box-shadow .2s, transform .2s; overflow:hidden; }
.ms-kpi:hover { box-shadow:0 10px 26px rgba(11,42,91,.12); transform:translateY(-2px); }
.ms-kpi .top { display:flex; align-items:center; gap:.5rem; color:#5B6B85; font-size:.85rem; font-weight:600; }
.ms-kpi .dot { width:30px; height:30px; border-radius:10px; display:flex; align-items:center; justify-content:center; flex:none; }
.ms-kpi .val { font-size:2rem; font-weight:800; color:#0B2A5B; line-height:1.1; margin:.35rem 0 .1rem 0; }
.ms-kpi .note { font-size:.78rem; color:#7A8AA5; }
.ms-kpi svg.spark { position:absolute; right:.8rem; bottom:.7rem; width:96px; height:34px; }
.ms-side-item { display:flex; align-items:center; gap:.7rem; padding:.55rem 0; border-bottom:1px solid #EEF3FB; }
.ms-side-item:last-child { border-bottom:none; }
.ms-side-item img { width:42px; height:42px; border-radius:50%; flex:none; }
.ms-side-item .nm { font-weight:700; color:#0B2A5B; font-size:.92rem; line-height:1.2; }
.ms-side-item .sub { color:#5B6B85; font-size:.78rem; }
.ms-side-item .end { margin-left:auto; text-align:right; font-size:.8rem; white-space:nowrap; }
.ms-panel-title { font-weight:800; color:#0B2A5B; font-size:1.02rem; margin:.1rem 0 .4rem 0; }
</style>"""

TONE = {"blue": ("#E4EEFD", "#1F5FD6"), "green": ("#DDF5E8", "#16A34A"),
        "amber": ("#FEF1D6", "#D98A06"), "red": ("#FDE3E3", "#DC2626"),
        "teal": ("#D7F4F0", "#0E9488"), "navy": ("#E2E8F3", "#0B2A5B")}


def spark(values, color):
    values = [float(v) for v in values]
    if len(values) < 2 or max(values) == min(values):
        return ""
    lo, hi = min(values), max(values)
    pts = " ".join(f"{i * 96 / (len(values) - 1):.1f},{32 - (v - lo) / (hi - lo) * 28:.1f}"
                   for i, v in enumerate(values))
    return (f'<svg class="spark" viewBox="0 0 96 34" fill="none"><polyline points="{pts}" '
            f'stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def kpi_grid(items):
    """items: (label, value, icon name, tone, note, series or None)"""
    cells = []
    for label, value, ic, tone, note, series in items:
        bg, fg = TONE[tone]
        cells.append(
            f'<div class="ms-kpi"><div class="top"><span class="dot" style="background:{bg};color:{fg}">'
            f'{icon(ic, 18)}</span>{escape(label)}</div><div class="val">{value}</div>'
            f'<div class="note">{escape(note)}</div>{spark(series, fg) if series else ""}</div>')
    return f'<div class="ms-kpis">{"".join(cells)}</div>'


def go(page):
    st.session_state["admin_page"] = page
    st.rerun()


def daily_series(df, days=14, statuses=None):
    end = date.today()
    index = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]
    view = df if statuses is None else df[df["status"].isin(statuses)]
    counts = view.groupby("date").size()
    return [int(counts.get(d, 0)) for d in index]


def apply_filters(df):
    with st.expander("Filters: date range, department, doctor, status"):
        a, b = st.columns(2)
        low = min(df["date"]) if not df.empty else date.today()
        high = max(df["date"]) if not df.empty else date.today()
        picked = a.date_input("Date range", value=(low, high))
        start, end = (picked[0], picked[-1]) if isinstance(picked, (tuple, list)) and picked else (low, high)
        dept = b.multiselect("Department", sorted(df["department"].unique()))
        c, d = st.columns(2)
        doctor = c.multiselect("Doctor", sorted(df["doctor"].unique()))
        status = d.multiselect("Appointment status",
                               ["pending", "confirmed", "attended", "no_show", "cancelled"])
    out = df[(df["date"] >= start) & (df["date"] <= end)]
    if dept:
        out = out[out["department"].isin(dept)]
    if doctor:
        out = out[out["doctor"].isin(doctor)]
    if status:
        out = out[out["status"].isin(status)]
    return out


def chart_card(fig, empty_text=None, height=290):
    with st.container(border=True):
        if fig is None:
            st.info(empty_text)
        else:
            st.plotly_chart(style_fig(fig, height), use_container_width=True)


def page_overview(df):
    counts = hospital_counts()
    today = date.today()
    up = upcoming_open(df)
    sm = summary(df)
    awaiting = df[(df["status"] == "pending") & (df["reminders"] > 0) & (df["date"] >= today)]

    # ----- header: welcome, search, notifications -----
    head, search_col, bell_col = st.columns([4, 3, 0.7])
    head.markdown(
        '<div class="ms-title">Welcome back, Admin</div>'
        f'<div class="ms-muted">{today.strftime("%A, %d %B %Y")}</div>', unsafe_allow_html=True)
    query = search_col.text_input("Search", placeholder="Search patients or doctors",
                                  label_visibility="collapsed")
    pending = len(awaiting) + counts["reschedule"]
    bell_col.markdown(f'<div class="ms-bell">{icon("bell", 22)}'
                      f'{f"<b>{pending}</b>" if pending else ""}</div>', unsafe_allow_html=True)
    html(CSS)

    df = apply_filters(df)
    counts_by = df["status"].value_counts()
    n = lambda key: int(counts_by.get(key, 0))
    todays = int(((df["date"] == today) & (df["status"] != "cancelled")).sum())

    html(kpi_grid([
        ("Registered patients", counts["patients"], "user", "blue", "All patients", None),
        ("Doctors", counts["doctors"], "shield", "teal", "Managed by admin", None),
        ("Departments", counts["departments"], "pin", "navy", "Active departments", None),
        ("Total appointments", len(df), "calendar", "blue", "In the selected range", daily_series(df)),
        ("Today's appointments", todays, "clock", "teal", today.strftime("%d %b"), None),
        ("Upcoming", len(upcoming_open(df)), "calendar", "green", "Open and in the future", None),
        ("Attended", n("attended"), "check", "green", "Recorded by staff", daily_series(df, statuses=["attended"])),
        ("Cancelled", n("cancelled"), "x", "navy", "By patient or staff", daily_series(df, statuses=["cancelled"])),
        ("Missed", n("no_show"), "x", "red", "Actual no-shows", daily_series(df, statuses=["no_show"])),
        ("Waiting list", counts["waiting"], "clock", "amber", "Patients waiting", None),
        ("Pending responses", len(awaiting), "bell", "amber", "Reminder sent, no reply", None),
        ("High-risk upcoming", sm["high"], "chart", "red", "Worth an extra reminder", None)]))

    main, side = st.columns([3.1, 1.25])

    with main:
        a, b = st.columns([3, 2])
        with a:
            if df.empty:
                chart_card(None, "No appointments in this range.")
            else:
                monthly = (df.assign(month=df["date"].map(lambda d: d.strftime("%Y-%m")))
                           .groupby("month").size().reset_index(name="appointments"))
                fig = px.area(monthly, x="month", y="appointments", markers=True,
                              title="Monthly appointment trend")
                fig.update_traces(line_color="#1F5FD6", fillcolor="rgba(31,95,214,.15)")
                fig.update_xaxes(type="category")
                chart_card(fig)
        with b:
            if sm["scored"]:
                risk = pd.DataFrame({"risk": ["Low", "Medium", "High"],
                                     "appointments": [sm["low"], sm["medium"], sm["high"]]})
                fig = px.pie(risk, names="risk", values="appointments", hole=0.62, color="risk",
                             color_discrete_map=RISK_COLORS, title="Risk distribution (upcoming)")
                chart_card(fig)
            else:
                chart_card(None, "Risk distribution appears once upcoming appointments are scored.")

        a, b = st.columns([3, 2])
        with a:
            recent = df[(df["date"] >= today - timedelta(days=13)) & (df["date"] <= today + timedelta(days=13))]
            if recent.empty:
                chart_card(None, "No appointments in the last or next two weeks.")
            else:
                by_day = recent.groupby(["date", "status"]).size().reset_index(name="appointments")
                fig = px.bar(by_day, x="date", y="appointments", color="status",
                             color_discrete_map=STATUS_COLORS, title="Daily appointments (±2 weeks)")
                chart_card(fig)
        with b:
            if df.empty:
                chart_card(None, "No department data yet.")
            else:
                dept = df.groupby("department").size().sort_values().reset_index(name="appointments")
                fig = px.bar(dept.tail(10), x="appointments", y="department", orientation="h",
                             title="Department-wise appointments")
                fig.update_traces(marker_color="#1F5FD6")
                chart_card(fig)

        a, b = st.columns([2, 3])
        done = df[df["status"].isin(["attended", "no_show"])]
        with a:
            if done.empty:
                chart_card(None, "Attended vs missed appears once staff record outcomes.")
            else:
                outcome = done["status"].value_counts().reset_index()
                outcome.columns = ["status", "appointments"]
                fig = px.pie(outcome, names="status", values="appointments", hole=0.62,
                             color="status", color_discrete_map=STATUS_COLORS,
                             title="Attendance vs no-show")
                chart_card(fig)
        with b:
            judged = done.dropna(subset=["risk_score"])
            if judged.empty:
                chart_card(None, "Actual vs predicted no-shows appears once outcomes are recorded "
                                 "for appointments that have a prediction.")
            else:
                line = judged.groupby("date").agg(
                    actual=("status", lambda s: int((s == "no_show").sum())),
                    predicted=("risk_score", "sum")).reset_index()
                line = line.melt("date", var_name="series", value_name="no_shows")
                line["series"] = line["series"].map({"actual": "Actual no-shows",
                                                     "predicted": "Predicted no-shows"})
                fig = px.line(line, x="date", y="no_shows", color="series", markers=True,
                              color_discrete_map={"Actual no-shows": "#1F5FD6",
                                                  "Predicted no-shows": "#F59E0B"},
                              title="Actual vs predicted no-shows")
                chart_card(fig)

        a, b, c = st.columns(3)
        with a:
            reasons = cancellation_reasons()
            if reasons.empty:
                chart_card(None, "No cancellation reasons recorded yet.", 250)
            else:
                fig = px.bar(reasons, x="cancellations", y="reason", orientation="h",
                             title="Cancellation reasons")
                fig.update_traces(marker_color="#12B5A6")
                fig.update_yaxes(automargin=True, title=None)
                chart_card(fig, height=250)
        with b:
            wait = waiting_by_department()
            if wait.empty:
                chart_card(None, "Nobody is on the waiting list.", 250)
            else:
                fig = px.bar(wait, x="patients", y="department", orientation="h",
                             title="Waiting list by department")
                fig.update_traces(marker_color="#F59E0B")
                chart_card(fig, height=250)
        with c:
            reg = registrations()
            if reg.empty:
                chart_card(None, "Registration dates are not stored yet, so there is no trend to show.", 250)
            else:
                fig = px.bar(reg, x="month", y="patients", title="Patient registrations")
                fig.update_xaxes(type="category")
                fig.update_traces(marker_color="#1F5FD6")
                chart_card(fig, height=250)

    with side:
        with st.container(border=True):
            html('<div class="ms-panel-title">Doctors</div>')
            doctors = doctor_panel()
            if not doctors:
                st.caption("No doctors yet.")
            for d in doctors:
                tone = "green" if d["today"] else "navy"
                label = f'{d["today"]} today' if d["today"] else "Free today"
                html(f'<div class="ms-side-item"><img src="{avatar_uri(d["avatar"])}"/>'
                     f'<div><div class="nm">{escape(d["name"])}</div>'
                     f'<div class="sub">{escape(d["department"])}</div></div>'
                     f'<div class="end">{badge(label, tone)}</div></div>')
            if st.button("Manage doctors", use_container_width=True):
                go("Doctors")

        with st.container(border=True):
            html('<div class="ms-panel-title">Needs follow-up</div>')
            high = up[up["category"] == "high"].sort_values("noshow_pct", ascending=False).head(5)
            if high.empty:
                st.caption("No high-risk upcoming appointments.")
            for r in high.to_dict("records"):
                html(f'<div class="ms-side-item"><div><div class="nm">{escape(r["patient"])}</div>'
                     f'<div class="sub">{r["date"]:%d %b} · {escape(r["department"])}</div></div>'
                     f'<div class="end"><b>{r["attendance_pct"]:.0f}%</b><div class="sub">attend</div></div></div>')
            if st.button("Open AI predictions", use_container_width=True, type="primary"):
                go("AI Predictions")

        with st.container(border=True):
            html('<div class="ms-panel-title">Awaiting reply</div>')
            if awaiting.empty:
                st.caption("Every reminded patient has replied.")
            for r in awaiting.head(5).to_dict("records"):
                html(f'<div class="ms-side-item"><div><div class="nm">{escape(r["patient"])}</div>'
                     f'<div class="sub">{r["date"]:%d %b} {r["time"]}</div></div>'
                     f'<div class="end">{badge("No response", "amber")}</div></div>')
            if counts["reschedule"]:
                st.caption(f'{counts["reschedule"]} open reschedule request(s).')
            if st.button("Send reminders", use_container_width=True):
                go("Reminders")

        latest_responses_panel()

    html('<div class="ms-section">Appointments</div>')
    table = up[up["id"].isin(df["id"])]
    if query.strip():
        needle = query.strip().lower()
        table = table[table["patient"].str.lower().str.contains(needle, regex=False)
                      | table["doctor"].str.lower().str.contains(needle, regex=False)]
    view = pd.DataFrame({
        "ID": table["id"], "Patient": table["patient"], "Doctor": table["doctor"],
        "Department": table["department"], "Date": table["date"], "Time": table["time"],
        "Attendance %": table["attendance_pct"], "No-show %": table["noshow_pct"],
        "Risk": table["category"].map(lambda c: c.title() if isinstance(c, str) else "-"),
        "Confirmation": table["confirmation"]})
    st.dataframe(view, hide_index=True, use_container_width=True, column_config={
        "Attendance %": st.column_config.ProgressColumn("Attendance %", min_value=0, max_value=100, format="%.0f%%"),
        "No-show %": st.column_config.NumberColumn("No-show %", format="%.1f%%")})
    st.caption(f"{len(view)} upcoming appointment(s). Click a column heading to sort. "
               "Attendance % is the model's estimate, not a confirmation.")