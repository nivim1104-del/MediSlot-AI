"""Appointment and prediction data for the admin screens."""
from datetime import date

import pandas as pd

from booking import _as_time
from config import risk_category
from db import get_connection

OPEN = ("pending", "confirmed")
REMINDER = "Reminder:%"

SQL = (
    "SELECT a.appointment_id, a.appointment_date, a.appointment_time, "
    "pt.full_name, d.full_name, s.name, l.name, a.status, p.risk_score, "
    "(SELECT COUNT(*) FROM notifications n "
    " WHERE n.appointment_id = a.appointment_id AND n.message LIKE %s) "
    "FROM appointments a "
    "JOIN patients pt ON pt.patient_id = a.patient_id "
    "JOIN doctors d ON d.doctor_id = a.doctor_id "
    "JOIN specialties s ON s.specialty_id = d.specialty_id "
    "LEFT JOIN locations l ON l.location_id = d.location_id "
    "LEFT JOIN predictions p ON p.appointment_id = a.appointment_id "
    "AND p.prediction_id = (SELECT MAX(prediction_id) FROM predictions "
    "WHERE appointment_id = a.appointment_id) "
    "ORDER BY a.appointment_date, a.appointment_time")

COLUMNS = ["id", "date", "time", "patient", "doctor", "department", "location",
           "status", "risk_score", "reminders"]


def confirmation_label(status, reminders):
    """What the patient has done, kept separate from the model's estimate."""
    if status == "confirmed":
        return "Patient confirmed"
    if status == "cancelled":
        return "Patient cancelled"
    if status == "attended":
        return "Attended"
    if status == "no_show":
        return "Did not attend"
    return "No response" if reminders else "Reminder not sent"


def appointments_full():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(SQL, (REMINDER,))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["time"] = df["time"].map(lambda t: _as_time(t).strftime("%H:%M"))
    df["location"] = df["location"].fillna("Location not set")
    df["risk_score"] = pd.to_numeric(df["risk_score"])
    scored = df["risk_score"].notna()
    df["attendance_pct"] = ((1 - df["risk_score"]) * 100).round(1)
    df["noshow_pct"] = (df["risk_score"] * 100).round(1)
    df["category"] = [risk_category(s) if ok else None
                      for s, ok in zip(df["risk_score"], scored)]
    df["prediction"] = df["category"].map(
        {"low": "Likely to attend", "medium": "Likely to attend",
         "high": "Needs follow-up"}).fillna("No prediction")
    df["confirmation"] = [confirmation_label(s, r)
                          for s, r in zip(df["status"], df["reminders"])]
    return df


def upcoming_open(df):
    """Open appointments from today on: the ones that still need a prediction."""
    today = date.today()
    return df[df["status"].isin(OPEN) & (df["date"] >= today)]


def summary(df):
    """Headline numbers for the open, upcoming appointments that have a score."""
    up = upcoming_open(df)
    scored = up.dropna(subset=["risk_score"])
    n = len(scored)
    counts = scored["category"].value_counts()
    return {
        "upcoming": len(up),
        "scored": n,
        "expected_attend": float((1 - scored["risk_score"]).sum()),
        "expected_miss": float(scored["risk_score"].sum()),
        "attend_rate": float((1 - scored["risk_score"]).mean() * 100) if n else None,
        "noshow_rate": float(scored["risk_score"].mean() * 100) if n else None,
        "low": int(counts.get("low", 0)),
        "medium": int(counts.get("medium", 0)),
        "high": int(counts.get("high", 0)),
        "no_response": int((up["confirmation"] == "No response").sum()),
        "confirmed": int((up["status"] == "confirmed").sum()),
    }