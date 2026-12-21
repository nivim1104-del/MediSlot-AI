import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "backend"))
sys.path.append(str(ROOT / "frontend"))

from admin_portal import show_admin
from auth import login, register_patient
from patient_portal import show_patient
from theme import banner_html, brand_html, chip_html, html, inject_css, title_html

st.set_page_config(page_title="MediSlot AI", page_icon="🏥", layout="wide")
inject_css()


@st.cache_data
def choices(column):
    """Use the dataset's own values so they match what the model learned."""
    data = pd.read_csv(ROOT / "Dataset" / "cleaned_dataset.csv")
    return sorted(data[column].dropna().astype(str).unique())


if "user" in st.session_state:
    user = st.session_state["user"]
    if user["role"] == "patient":
        show_patient(user)
    else:
        show_admin(user)
    with st.sidebar:
        st.write("")
        if st.button("Log out", icon=":material/logout:", use_container_width=True):
            st.session_state.clear()
            st.rerun()
    st.stop()

# ---------------- signed-out page ----------------
_, centre, _ = st.columns([1, 2.2, 1])
with centre:
    html(brand_html("Smart Hospital Appointment Management and Prediction System", dark=True))
    html(banner_html("Care that keeps its appointments",
                     "Book visits, get reminders and stay on top of your health."))
    login_tab, register_tab = st.tabs(["Log in", "Register"])

    with login_tab:
        with st.form("login"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary"):
                found = login(email, password)
                if found:
                    st.session_state["user"] = found
                    st.rerun()
                st.error("Wrong email or password.")

    with register_tab:
        with st.form("register"):
            full_name = st.text_input("Full name")
            new_email = st.text_input("Email address")
            new_password = st.text_input("Create password (8+ characters)", type="password")
            phone = st.text_input("Phone")
            dob = st.date_input("Date of birth", value=date(2000, 1, 1),
                                min_value=date(1900, 1, 1), max_value=date.today())
            gender = st.selectbox("Gender", choices("gender"))
            city = st.selectbox("City", choices("city"))
            disability = st.selectbox("Disability", choices("disability"))
            companion = st.checkbox("I need a companion")
            if st.form_submit_button("Register", type="primary"):
                if not full_name.strip() or "@" not in new_email:
                    st.error("Enter your name and a valid email.")
                elif len(new_password) < 8:
                    st.error("Password must have at least 8 characters.")
                else:
                    ok, message = register_patient(new_email, new_password, {
                        "full_name": full_name.strip(), "phone": phone.strip(),
                        "date_of_birth": dob, "gender": gender, "city": city,
                        "disability": disability, "needs_companion": companion})
                    (st.success if ok else st.error)(message)
                    