"""Data for the patient screens."""
from datetime import date

from booking import _as_time
from db import get_connection

REMINDER = "Reminder:%"

_APPT = (
    "SELECT a.appointment_id, a.appointment_date, a.appointment_time, "
    "a.status, d.full_name, d.avatar, s.name, l.name, p.risk_score, "
    "(SELECT COUNT(*) FROM notifications n "
    " WHERE n.appointment_id = a.appointment_id AND n.message LIKE %s) "
    "FROM appointments a "
    "JOIN doctors d ON d.doctor_id = a.doctor_id "
    "JOIN specialties s ON s.specialty_id = d.specialty_id "
    "LEFT JOIN locations l ON l.location_id = d.location_id "
    "LEFT JOIN predictions p ON p.appointment_id = a.appointment_id "
    "AND p.prediction_id = (SELECT MAX(prediction_id) FROM predictions "
    "WHERE appointment_id = a.appointment_id) ")

_KEYS = ["id", "date", "time", "status", "doctor", "avatar", "department",
         "location", "risk_score", "reminders"]


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def _appointment(row):
    item = dict(zip(_KEYS, row))
    item["time"] = _as_time(item["time"])
    item["risk_score"] = (None if item["risk_score"] is None
                          else float(item["risk_score"]))
    item["location"] = item["location"] or "Location not set"
    return item


def dashboard_counts(patient_id):
    today = date.today()
    row = _rows(
        "SELECT SUM(status IN ('pending', 'confirmed') AND appointment_date >= %s), "
        "SUM(status = 'confirmed' AND appointment_date >= %s), "
        "SUM(status = 'pending' AND appointment_date >= %s), "
        "SUM(status = 'cancelled') FROM appointments WHERE patient_id = %s",
        (today, today, today, patient_id))[0]
    upcoming, confirmed, pending, cancelled = (int(v or 0) for v in row)
    return {"upcoming": upcoming, "confirmed": confirmed,
            "pending": pending, "cancelled": cancelled}


def next_appointment(patient_id):
    rows = _rows(_APPT + "WHERE a.patient_id = %s "
                 "AND a.status IN ('pending', 'confirmed') "
                 "AND a.appointment_date >= %s "
                 "ORDER BY a.appointment_date, a.appointment_time LIMIT 1",
                 (REMINDER, patient_id, date.today()))
    return _appointment(rows[0]) if rows else None


def my_appointments(patient_id):
    rows = _rows(_APPT + "WHERE a.patient_id = %s "
                 "ORDER BY a.appointment_date DESC, a.appointment_time DESC",
                 (REMINDER, patient_id))
    return [_appointment(r) for r in rows]


def request_reschedule(patient_id, appointment_id, note=""):
    """The patient asks staff to move an open appointment."""
    owned = _rows("SELECT appointment_id FROM appointments "
                  "WHERE appointment_id = %s AND patient_id = %s "
                  "AND status IN ('pending', 'confirmed') "
                  "AND appointment_date >= %s",
                  (appointment_id, patient_id, date.today()))
    if not owned:
        return False, "That appointment cannot be rescheduled."
    open_request = _rows("SELECT request_id FROM reschedule_requests "
                         "WHERE appointment_id = %s AND status = 'open'",
                         (appointment_id,))
    if open_request:
        return False, "A reschedule request is already open for this appointment."
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO reschedule_requests (appointment_id, note) "
                "VALUES (%s, %s)", (appointment_id, note.strip()[:300]))
    cur.execute("INSERT INTO notifications (appointment_id, message, "
                "patient_response) VALUES (%s, %s, 'reschedule_requested')",
                (appointment_id, "Patient requested rescheduling."))
    conn.commit()
    cur.close()
    conn.close()
    return True, "Request sent. Hospital staff will contact you with a new time."


def open_reschedule_ids(patient_id):
    rows = _rows("SELECT r.appointment_id FROM reschedule_requests r "
                 "JOIN appointments a ON a.appointment_id = r.appointment_id "
                 "WHERE a.patient_id = %s AND r.status = 'open'", (patient_id,))
    return {r[0] for r in rows}


def get_profile(patient_id):
    row = _rows("SELECT p.full_name, u.email, p.phone, p.date_of_birth, "
                "p.gender, p.city, p.disability, p.needs_companion "
                "FROM patients p JOIN users u ON u.user_id = p.user_id "
                "WHERE p.patient_id = %s", (patient_id,))[0]
    keys = ["full_name", "email", "phone", "date_of_birth", "gender", "city",
            "disability", "needs_companion"]
    profile = dict(zip(keys, row))
    profile["needs_companion"] = bool(profile["needs_companion"])
    return profile


def update_profile(patient_id, full_name, phone, needs_companion):
    if not full_name.strip():
        return False, "Name cannot be empty."
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE patients SET full_name = %s, phone = %s, "
                "needs_companion = %s WHERE patient_id = %s",
                (full_name.strip(), phone.strip(), bool(needs_companion),
                 patient_id))
    conn.commit()
    cur.close()
    conn.close()
    return True, "Profile updated."
