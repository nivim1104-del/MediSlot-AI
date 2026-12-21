"""Patient replies to appointment reminders, kept in the database."""
from datetime import date

import pandas as pd

from booking import _as_time
from db import get_connection

REMINDER = "Reminder:%"
MAX_REASON = 500


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        cur.close()
        conn.close()


def pending_prompts(patient_id):
    """Appointments that got a reminder and are still waiting for the patient's answer."""
    rows = _rows(
        "SELECT a.appointment_id, a.appointment_date, a.appointment_time, "
        "d.full_name, s.name FROM appointments a "
        "JOIN doctors d ON d.doctor_id = a.doctor_id "
        "JOIN specialties s ON s.specialty_id = d.specialty_id "
        "WHERE a.patient_id = %s AND a.status IN ('pending', 'confirmed') "
        "AND a.appointment_date >= %s "
        "AND EXISTS (SELECT 1 FROM notifications n "
        "            WHERE n.appointment_id = a.appointment_id AND n.message LIKE %s) "
        "AND NOT EXISTS (SELECT 1 FROM appointment_responses r "
        "                WHERE r.appointment_id = a.appointment_id) "
        "ORDER BY a.appointment_date, a.appointment_time",
        (patient_id, date.today(), REMINDER))
    return [{"id": r[0], "date": r[1], "time": _as_time(r[2]),
             "doctor": r[3], "department": r[4]} for r in rows]


def respond(patient_id, appointment_id, response, reason=None):
    """Save the patient's answer and update the appointment in one transaction."""
    if response not in ("confirmed", "cancelled"):
        return False, "Unknown response."
    reason = " ".join((reason or "").split())
    if response == "cancelled":
        if len(reason) < 3:
            return False, "Please tell us why you cannot attend."
        if len(reason) > MAX_REASON:
            return False, f"Please keep your reason under {MAX_REASON} characters."
    else:
        reason = None
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT response FROM appointment_responses "
                    "WHERE appointment_id = %s ORDER BY response_id DESC LIMIT 1",
                    (appointment_id,))
        last = cur.fetchone()
        if last and last[0] == response:
            return False, "You have already sent this response."
        cur.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s "
            "AND patient_id = %s AND status IN ('pending', 'confirmed') "
            "AND appointment_date >= %s",
            (response, appointment_id, patient_id, date.today()))
        if cur.rowcount != 1:
            # MySQL reports 0 changed rows when the status is already the same
            cur.execute("SELECT status FROM appointments WHERE appointment_id = %s "
                        "AND patient_id = %s AND appointment_date >= %s",
                        (appointment_id, patient_id, date.today()))
            row = cur.fetchone()
            if row is None or response != "confirmed" or row[0] != "confirmed":
                conn.rollback()
                return False, "This appointment can no longer be answered."
        cur.execute(
            "INSERT INTO appointment_responses "
            "(appointment_id, patient_id, response, reason) VALUES (%s, %s, %s, %s)",
            (appointment_id, patient_id, response, reason))
        conn.commit()
    except Exception:
        conn.rollback()
        return False, "Could not save your response. Please try again."
    finally:
        cur.close()
        conn.close()
    if response == "confirmed":
        return True, "Thank you. Your attendance is confirmed."
    return True, "Your appointment has been cancelled. Thank you for letting us know."


COLUMNS = ["appointment_id", "patient_id", "patient", "department", "doctor", "date",
           "time", "status", "reminders", "response", "reason", "responded_at"]


def response_overview():
    """One row per appointment with its reminder response, for the admin."""
    rows = _rows(
        "SELECT a.appointment_id, pt.patient_id, pt.full_name, s.name, d.full_name, "
        "a.appointment_date, a.appointment_time, a.status, "
        "(SELECT COUNT(*) FROM notifications n "
        " WHERE n.appointment_id = a.appointment_id AND n.message LIKE %s), "
        "r.response, r.reason, r.responded_at "
        "FROM appointments a "
        "JOIN patients pt ON pt.patient_id = a.patient_id "
        "JOIN doctors d ON d.doctor_id = a.doctor_id "
        "JOIN specialties s ON s.specialty_id = d.specialty_id "
        "LEFT JOIN appointment_responses r ON r.appointment_id = a.appointment_id "
        "AND r.response_id = (SELECT MAX(response_id) FROM appointment_responses "
        "WHERE appointment_id = a.appointment_id) "
        "ORDER BY a.appointment_date DESC, a.appointment_time DESC", (REMINDER,))
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["time"] = df["time"].map(lambda t: _as_time(t).strftime("%H:%M"))
    df["state"] = [state(s, r) for s, r in zip(df["status"], df["response"])]
    return df


def state(status, response):
    if status == "cancelled":
        return "Cancelled"
    if status == "confirmed" or response == "confirmed":
        return "Confirmed"
    if status == "attended":
        return "Attended"
    if status == "no_show":
        return "Did not attend"
    return "Pending Response"
