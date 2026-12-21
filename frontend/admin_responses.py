"""Admin view of how patients answered their reminders."""
from html import escape

import streamlit as st

from responses import response_overview
from theme import badge, html, stat_grid_html, title_html

_fragment = getattr(st, "fragment", None)


def auto_refresh(fn):
    """Re-read the database every 15 seconds, so new replies appear by themselves."""
    return _fragment(run_every="15s")(fn) if _fragment else fn


@auto_refresh
def _content():
    df = response_overview()
    reminded = df[(df["reminders"] > 0) | df["response"].notna()]
    count = lambda label: int((reminded["state"] == label).sum())
    html(stat_grid_html([
        ("Confirmed \u2013 will attend", count("Confirmed"), "check", "green"),
        ("Cancelled \u2013 with reason", count("Cancelled"), "x", "red"),
        ("Pending response", count("Pending Response"), "clock", "amber"),
        ("Reminders sent", int((df["reminders"] > 0).sum()), "bell", "blue")]))

    c1, c2 = st.columns([2, 2])
    show = c1.selectbox("Show", ["All responses", "Confirmed", "Cancelled", "Pending Response"])
    everything = c2.checkbox("Include appointments with no reminder yet")
    view = df if everything else reminded
    if show != "All responses":
        view = view[view["state"] == show]
    st.caption("This page refreshes itself every few seconds. A patient who has not answered "
               "stays at Pending Response, and nothing is cancelled automatically.")
    if view.empty:
        st.info("No appointments match.")
        return

    table = view.assign(
        reason=view["reason"].fillna("").where(view["state"] == "Cancelled", ""),
        responded=view["responded_at"].map(lambda t: "" if t is None or str(t) == "NaT" else str(t)[:19]))
    table.loc[(table["state"] == "Cancelled") & (table["reason"] == ""), "reason"] = "No reason recorded"
    st.dataframe(table.rename(columns={
        "patient": "Patient", "patient_id": "Patient ID", "appointment_id": "Appointment ID",
        "department": "Department", "doctor": "Doctor", "date": "Date", "time": "Time",
        "state": "Reminder response", "reason": "Cancellation reason",
        "responded": "Response date and time"})[[
            "Patient", "Patient ID", "Appointment ID", "Department", "Doctor", "Date",
            "Reminder response", "Cancellation reason", "Response date and time"]],
        hide_index=True, use_container_width=True)

    cancelled = table[table["state"] == "Cancelled"]
    if not cancelled.empty:
        html('<div class="ms-section">Why patients cannot attend</div>')
        for r in cancelled.head(10).to_dict("records"):
            html(f'<div class="ms-card"><div class="ms-row"><div class="ms-grow">'
                 f'<div class="ms-h3">Patient: {escape(r["patient"])}</div>'
                 f'<div class="ms-muted">Appointment #{r["appointment_id"]} \u00b7 {escape(r["department"])} \u00b7 '
                 f'{escape(r["doctor"])} \u00b7 {r["date"]} {r["time"]}</div>'
                 f'<div style="margin:.5rem 0">{badge("Cancelled", "red")}</div>'
                 f'<div><b>Reason:</b> {escape(r["reason"])}</div>'
                 f'<div class="ms-muted">Responded: {escape(r["responded"] or "-")}</div>'
                 f'</div></div></div>')


def page_responses():
    html(title_html("Patient responses",
                    "Who confirmed, who cancelled and why, and who has not answered yet."))
    _content()


@auto_refresh
def latest_responses_panel(limit=5):
    """Card for the admin dashboard: the newest patient replies and their reasons."""
    df = response_overview()
    done = df[df["response"].notna()].sort_values("responded_at", ascending=False).head(limit)
    waiting = int((df[(df["reminders"] > 0) & df["response"].isna()]["state"] == "Pending Response").sum())
    with st.container(border=True):
        html('<div class="ms-panel-title">Patient responses</div>')
        if done.empty:
            st.caption("No patient has replied to a reminder yet.")
        for r in done.to_dict("records"):
            cancelled = r["response"] == "cancelled"
            reason = escape(r["reason"] or "No reason recorded") if cancelled else "Will attend"
            html(f'<div class="ms-side-item"><div><div class="nm">{escape(r["patient"])}</div>'
                 f'<div class="sub">{r["date"]} {r["time"]} \u00b7 {escape(r["department"])}</div>'
                 f'<div class="sub"><b>{"Reason" if cancelled else "Reply"}:</b> {reason}</div>'
                 f'<div class="sub">{escape(str(r["responded_at"])[:16])}</div></div>'
                 f'<div class="end">{badge("Cancelled" if cancelled else "Confirmed", "red" if cancelled else "green")}</div></div>')
        if waiting:
            st.caption(f"{waiting} appointment(s) still waiting for a reply.")
        if st.button("Open all responses", use_container_width=True, key="open_responses"):
            st.session_state["admin_page"] = "Responses"
            st.rerun()
