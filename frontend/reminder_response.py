"""The reminder card a patient sees: confirm, or cancel with a written reason."""
from html import escape

import streamlit as st

from responses import pending_prompts, respond
from theme import html, icon

MESSAGE = "Your hospital appointment is approaching. Please confirm whether you will attend."


def _done(ok, text):
    st.session_state["flash"] = (ok, text)
    st.rerun()


def show_reminder_prompts(patient_id):
    for a in pending_prompts(patient_id):
        key = f"cancelling_{a['id']}"
        html(f'<div class="ms-card" style="border-left:6px solid #F59E0B">'
             f'<div class="ms-row"><div class="ms-stat" style="border:none;box-shadow:none;padding:0">'
             f'<div class="ico tone-amber">{icon("bell", 22)}</div></div>'
             f'<div class="ms-grow"><div class="ms-h3">{escape(MESSAGE)}</div>'
             f'<div class="ms-muted">{escape(a["department"])} \u00b7 {escape(a["doctor"])} \u00b7 '
             f'{a["date"]:%A, %b %d, %Y} at {a["time"]:%H:%M}</div></div></div></div>')
        if st.session_state.get(key):
            with st.form(f"cancel_form_{a['id']}"):
                reason = st.text_area(
                    "Please tell us why you cannot attend your appointment.",
                    max_chars=500,
                    placeholder="For example: I am not feeling well today. / I have some urgent work. / "
                                "I have a personal emergency. / I cannot travel today.")
                submit, back = st.columns(2)
                if submit.form_submit_button("Submit", type="primary"):
                    ok, text = respond(patient_id, a["id"], "cancelled", reason)
                    if ok:
                        st.session_state.pop(key, None)
                        _done(ok, text)
                    st.error(text)
                if back.form_submit_button("Go back"):
                    st.session_state.pop(key, None)
                    st.rerun()
        else:
            c1, c2 = st.columns(2)
            if c1.button("Confirm \u2013 I will attend", key=f"yes_{a['id']}", type="primary",
                         use_container_width=True):
                _done(*respond(patient_id, a["id"], "confirmed"))
            if c2.button("Cancel \u2013 I cannot attend", key=f"no_{a['id']}",
                         use_container_width=True):
                st.session_state[key] = True
                st.rerun()


def cancel_form(patient_id, appointment_id):
    """Ask for a written reason, then cancel. Used by every Cancel button."""
    key = f"cancelling_{appointment_id}"
    with st.form(f"cancel_form_{appointment_id}_manual"):
        reason = st.text_area(
            "Please tell us why you cannot attend your appointment.",
            max_chars=500,
            placeholder="For example: I am not feeling well today. / I have some urgent work. / "
                        "I have a personal emergency. / I cannot travel today.")
        submit, back = st.columns(2)
        if submit.form_submit_button("Submit", type="primary"):
            ok, text = respond(patient_id, appointment_id, "cancelled", reason)
            if ok:
                st.session_state.pop(key, None)
                _done(ok, text)
            st.error(text)
        if back.form_submit_button("Go back"):
            st.session_state.pop(key, None)
            st.rerun()
