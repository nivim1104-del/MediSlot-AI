from datetime import date, timedelta
from html import escape

import streamlit as st

from booking import (available_slots, book_appointment, change_status,
                     get_doctors, get_patient_id, get_specialties)
from config import risk_category
from patient_data import (dashboard_counts, get_profile, my_appointments,
                          next_appointment, open_reschedule_ids,
                          request_reschedule, update_profile)
from patient_dashboard import page_home as page_home_new
from reminder_response import cancel_form, show_reminder_prompts
from reminders import patient_notifications
from theme import (avatar_uri, badge, banner_html, brand_html, chip_html, html,
                   icon, note_html, stat_grid_html, title_html)
from waiting import join_waiting_list, leave_waiting, my_waiting

PAGES = [("Home", ":material/home:"), ("Book Appointment", ":material/event:"),
         ("My Appointments", ":material/list_alt:"),
         ("Notifications", ":material/notifications:"), ("Profile", ":material/person:")]
TONES = {"low": "green", "medium": "amber", "high": "red"}


def go(page):
    st.session_state["page"] = page
    st.rerun()


def flash_message(ok, text):
    st.session_state["flash"] = (ok, text)
    st.rerun()


def outlook_html(risk):
    """Attendance outlook from the model's no-show estimate."""
    if risk is None:
        return ('<div class="ms-risk"><div class="ms-muted">Attendance outlook</div>'
                '<div class="big">-</div><div class="ms-muted">Not available yet</div></div>')
    category = risk_category(risk)
    return ('<div class="ms-risk"><div class="ms-muted">Attendance outlook</div>'
            f'<div class="big">{round((1 - risk) * 100)}%</div>'
            f'{badge(category.title() + " risk", TONES[category])}</div>')


def when_html(a):
    return ('<div class="ms-meta">'
            f'<span>{icon("calendar", 17)} {a["date"].strftime("%A, %b %d, %Y")}</span>'
            f'<span>{icon("clock", 17)} {a["time"].strftime("%H:%M")}</span>'
            f'<span>{icon("pin", 17)} {escape(a["location"])}</span></div>')


def reminder_badge(a):
    return badge("Reminder sent", "teal") if a["reminders"] else badge("No reminder yet", "navy")


def sidebar(profile):
    page = st.session_state.get("page", "Home")
    with st.sidebar:
        html(brand_html("Patient Portal"))
        html(chip_html(profile["full_name"], "Patient"))
        for name, ic in PAGES:
            if st.button(name, key=f"nav_{name}", icon=ic, use_container_width=True,
                         type="primary" if page == name else "secondary"):
                go(name)
    return page


# ---------------- pages ----------------
def page_home(patient_id, profile):
    counts = dashboard_counts(patient_id)
    first = profile["full_name"].split()[0]
    html(banner_html(f"Welcome, {first}!",
                     "Book, manage and confirm your appointments easily."))
    html(stat_grid_html([
        ("Upcoming", counts["upcoming"], "calendar", "blue"),
        ("Confirmed", counts["confirmed"], "check", "green"),
        ("Pending", counts["pending"], "clock", "amber"),
        ("Cancelled", counts["cancelled"], "x", "red")]))

    html('<div class="ms-section">Your next appointment</div>')
    nxt = next_appointment(patient_id)
    if not nxt:
        html('<div class="ms-card"><div class="ms-h3">No upcoming appointments</div>'
             '<div class="ms-muted">Book a visit and it will appear here.</div></div>')
        if st.button("Book new appointment", type="primary"):
            go("Book Appointment")
        return
    html(f'<div class="ms-card ms-next"><div class="ms-next-main">'
         f'<img src="{avatar_uri(nxt["avatar"] or "a1")}"/><div>'
         f'<div class="ms-h3">{escape(nxt["doctor"])}</div>'
         f'<div class="ms-muted">{escape(nxt["department"])}</div>'
         f'{when_html(nxt)}{badge(nxt["status"])} {reminder_badge(nxt)}</div></div>'
         f'{outlook_html(nxt["risk_score"])}</div>')
    if nxt["reminders"]:
        html(note_html("<b>Reminder sent.</b> Please confirm or cancel your appointment.", "ok", "check"))
    else:
        html(note_html("You will get a reminder before your appointment.", "info", "bell"))
    html('<div class="ms-muted" style="margin:-.4rem 0 1rem 0">The attendance outlook is an estimate '
         'from past appointment patterns. It does not change your booking.</div>')

    html('<div class="ms-section">Quick actions</div>')
    a, b, c, d = st.columns(4)
    if a.button("Book new appointment", type="primary", use_container_width=True):
        go("Book Appointment")
    if b.button("Confirm appointment", use_container_width=True,
                disabled=nxt["status"] != "pending"):
        ok = change_status(nxt["id"], patient_id, "confirmed")
        flash_message(ok, "Appointment confirmed." if ok else "Could not confirm it.")
    if c.button("Cancel appointment", use_container_width=True):
        go("My Appointments")
    if d.button("Reschedule appointment", use_container_width=True):
        flash_message(*request_reschedule(patient_id, nxt["id"]))


def page_book(patient_id):
    html(title_html("Book an appointment", "Choose a specialty, a doctor and a time."))
    specialties = get_specialties()
    if not specialties:
        st.warning("No specialties are available yet.")
        return
    with st.container(border=True):
        specialty = st.selectbox("Specialty", specialties, format_func=lambda s: s[1])
        doctors = get_doctors(specialty[0])
        doctor = st.selectbox("Doctor", doctors, format_func=lambda d: d[1])
        day = st.date_input("Date", value=date.today() + timedelta(days=1),
                            min_value=date.today(),
                            max_value=date.today() + timedelta(days=60))
        slots = available_slots(doctor[0], day) if doctor else []
        if not slots:
            st.warning("No free times on this day. Try another date, or join the waiting list below.")
        else:
            slot = st.selectbox("Time", slots, format_func=lambda t: t.strftime("%H:%M"))
            if st.button("Book appointment", type="primary"):
                flash_message(*book_appointment(patient_id, doctor[0], day, slot))

    with st.expander("No suitable time? Join the waiting list"):
        st.write("If a slot opens because someone cancels, hospital staff may offer it to you.")
        with st.form("waiting"):
            wanted = st.selectbox("Specialty", specialties,
                                  format_func=lambda s: s[1], key="wl_spec")
            any_date = st.checkbox("Any date works", value=True)
            wanted_day = st.date_input("Preferred date", value=date.today() + timedelta(days=7),
                                       min_value=date.today())
            if st.form_submit_button("Join waiting list") and wanted:
                flash_message(*join_waiting_list(
                    patient_id, wanted[0], None if any_date else wanted_day))
        for waiting_id, name, preferred in my_waiting(patient_id):
            left, right = st.columns([3, 1])
            left.write(f"**{name}** \u00b7 {preferred or 'any date'}")
            if right.button("Leave", key=f"leave{waiting_id}"):
                ok = leave_waiting(waiting_id, patient_id)
                flash_message(ok, "Removed from the waiting list." if ok else "Could not remove it.")


def page_appointments(patient_id):
    html(title_html("My appointments", "Confirm, cancel or ask to reschedule."))
    rows = my_appointments(patient_id)
    if not rows:
        html('<div class="ms-card"><div class="ms-h3">No appointments yet</div>'
             '<div class="ms-muted">Use Book Appointment to make your first booking.</div></div>')
        return
    requested = open_reschedule_ids(patient_id)
    for a in rows:
        extra = badge("Reschedule requested", "blue") if a["id"] in requested else ""
        html(f'<div class="ms-card"><div class="ms-row"><img src="{avatar_uri(a["avatar"] or "a1")}"/>'
             f'<div class="ms-grow"><div class="ms-h3">{escape(a["doctor"])}</div>'
             f'<div class="ms-muted">{escape(a["department"])} \u00b7 Appointment #{a["id"]}</div>'
             f'{when_html(a)}</div><div>{badge(a["status"])} {reminder_badge(a)} {extra}</div></div></div>')
        if a["status"] in ("pending", "confirmed") and a["date"] >= date.today():
            c1, c2, c3 = st.columns(3)
            if a["status"] == "pending" and c1.button("Confirm", key=f"confirm{a['id']}", type="primary"):
                ok = change_status(a["id"], patient_id, "confirmed")
                flash_message(ok, "Appointment confirmed." if ok else "Could not confirm it.")
            if c2.button("Request reschedule", key=f"resch{a['id']}",
                         disabled=a["id"] in requested):
                flash_message(*request_reschedule(patient_id, a["id"]))
            if c3.button("Cancel", key=f"cancel{a['id']}"):
                st.session_state[f"cancelling_{a['id']}"] = True
                st.rerun()
            if st.session_state.get(f"cancelling_{a['id']}"):
                cancel_form(patient_id, a["id"])


def page_notifications(patient_id):
    html(title_html("Notifications", "Reminders and updates about your appointments."))
    show_reminder_prompts(patient_id)
    notes = patient_notifications(patient_id)
    if not notes:
        html('<div class="ms-card"><div class="ms-muted">No notifications yet.</div></div>')
    for created, message in notes:
        html(f'<div class="ms-card"><div class="ms-row">'
             f'<div class="ms-stat" style="border:none;box-shadow:none;padding:0"><div class="ico tone-blue">{icon("bell", 22)}</div></div>'
             f'<div class="ms-grow"><div>{escape(message)}</div>'
             f'<div class="ms-muted">{escape(str(created)[:16])}</div></div></div></div>')


def page_profile(patient_id):
    html(title_html("My profile", "Your details are used to book appointments."))
    p = get_profile(patient_id)
    html(f'<div class="ms-card"><div class="ms-meta" style="font-size:1rem">'
         f'<span>{icon("user", 18)} {escape(p["email"])}</span>'
         f'<span>Born {p["date_of_birth"]}</span><span>Gender: {escape(str(p["gender"] or "-"))}</span>'
         f'<span>{icon("pin", 18)} {escape(str(p["city"] or "-"))}</span></div></div>')
    with st.form("profile"):
        name = st.text_input("Full name", value=p["full_name"])
        phone = st.text_input("Phone", value=p["phone"] or "")
        companion = st.checkbox("I need a companion", value=p["needs_companion"])
        if st.form_submit_button("Save changes", type="primary"):
            flash_message(*update_profile(patient_id, name, phone, companion))


def show_patient(user):
    patient_id = get_patient_id(user["user_id"])
    if patient_id is None:
        st.error("No patient profile found for this account.")
        return
    profile = get_profile(patient_id)
    page = sidebar(profile)

    flash = st.session_state.pop("flash", None)
    if flash:
        (st.success if flash[0] else st.error)(flash[1])

    if page == "Book Appointment":
        page_book(patient_id)
    elif page == "My Appointments":
        page_appointments(patient_id)
    elif page == "Notifications":
        page_notifications(patient_id)
    elif page == "Profile":
        page_profile(patient_id)
    else:
        page_home_new(patient_id, profile)
