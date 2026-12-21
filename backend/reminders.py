from datetime import date, timedelta

import pandas as pd

from booking import _as_time
from db import get_connection

REMINDER = "Reminder:"


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def upcoming_reminders(days=3):
    """Open appointments in the next few days, flagged ones first."""
    rows = _rows(
        "SELECT a.appointment_id, a.appointment_date, a.appointment_time, "
        "pt.full_name, d.full_name, a.status, p.risk_score, p.flagged, "
        "(SELECT COUNT(*) FROM notifications n "
        " WHERE n.appointment_id = a.appointment_id AND n.message LIKE %s) "
        "FROM appointments a "
        "JOIN patients pt ON pt.patient_id = a.patient_id "
        "JOIN doctors d ON d.doctor_id = a.doctor_id "
        "LEFT JOIN predictions p ON p.appointment_id = a.appointment_id "
        "AND p.prediction_id = (SELECT MAX(prediction_id) FROM predictions "
        "WHERE appointment_id = a.appointment_id) "
        "WHERE a.appointment_date BETWEEN %s AND %s "
        "AND a.status IN ('pending', 'confirmed') "
        "ORDER BY p.flagged DESC, a.appointment_date, a.appointment_time",
        (REMINDER + "%", date.today(), date.today() + timedelta(days=days)))
    df = pd.DataFrame(rows, columns=[
        "id", "date", "time", "patient", "doctor", "status", "risk_score",
        "flagged", "reminders_sent"])
    df["time"] = df["time"].map(lambda t: _as_time(t).strftime("%H:%M"))
    df["risk_score"] = pd.to_numeric(df["risk_score"])
    return df


def send_reminder(user, appointment_id):
    """Simulated reminder, saved in the notifications table."""
    if user.get("role") != "admin":
        return False, "Admins only."
    rows = _rows(
        "SELECT a.appointment_date, a.appointment_time, d.full_name, "
        "(SELECT COUNT(*) FROM notifications n "
        " WHERE n.appointment_id = a.appointment_id AND n.message LIKE %s) "
        "FROM appointments a JOIN doctors d ON d.doctor_id = a.doctor_id "
        "WHERE a.appointment_id = %s AND a.appointment_date >= %s "
        "AND a.status IN ('pending', 'confirmed')",
        (REMINDER + "%", appointment_id, date.today()))
    if not rows:
        return False, "That appointment is not open any more."
    day, time_, doctor, already = rows[0]
    if already:
        return False, "A reminder was already sent for this appointment."
    message = (f"{REMINDER} you have an appointment with {doctor} on {day} "
               f"at {_as_time(time_).strftime('%H:%M')}. "
               f"Please confirm or cancel it in MediSlot AI.")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO notifications (appointment_id, message) "
                "VALUES (%s, %s)", (appointment_id, message))
    conn.commit()
    cur.close()
    conn.close()
    return True, "Reminder saved (simulated, no SMS sent)."


def send_flagged(user, days=3):
    """Send reminders for all flagged appointments that have none yet."""
    table = upcoming_reminders(days)
    todo = table[(table["flagged"] == 1) & (table["reminders_sent"] == 0)]
    sent = sum(send_reminder(user, int(i))[0] for i in todo["id"])
    return sent


def patient_notifications(patient_id):
    return _rows(
        "SELECT n.created_at, n.message FROM notifications n "
        "JOIN appointments a ON a.appointment_id = n.appointment_id "
        "WHERE a.patient_id = %s AND n.message NOT LIKE %s "
        "ORDER BY n.created_at DESC, n.notification_id DESC LIMIT 20",
        (patient_id, "Patient %"))