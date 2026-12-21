from datetime import date

import pandas as pd

from booking import _as_time, book_appointment
from db import get_connection


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def _run(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    changed = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()
    return changed


def join_waiting_list(patient_id, specialty_id, preferred_date=None):
    already = _rows("SELECT waiting_id FROM waiting_list WHERE patient_id = %s "
                    "AND specialty_id = %s AND status = 'waiting'",
                    (patient_id, specialty_id))
    if already:
        return False, "You are already on the waiting list for this specialty."
    _run("INSERT INTO waiting_list (patient_id, specialty_id, preferred_date) "
         "VALUES (%s, %s, %s)", (patient_id, specialty_id, preferred_date))
    return True, "You are on the waiting list. We will contact you if a time opens."


def my_waiting(patient_id):
    return _rows("SELECT w.waiting_id, s.name, w.preferred_date "
                 "FROM waiting_list w JOIN specialties s "
                 "ON s.specialty_id = w.specialty_id "
                 "WHERE w.patient_id = %s AND w.status = 'waiting' "
                 "ORDER BY w.created_at", (patient_id,))


def leave_waiting(waiting_id, patient_id):
    return _run("UPDATE waiting_list SET status = 'removed' "
                "WHERE waiting_id = %s AND patient_id = %s "
                "AND status = 'waiting'", (waiting_id, patient_id)) == 1


def waiting_table():
    rows = _rows("SELECT w.waiting_id, pt.full_name, s.name, w.preferred_date, "
                 "w.created_at FROM waiting_list w "
                 "JOIN patients pt ON pt.patient_id = w.patient_id "
                 "JOIN specialties s ON s.specialty_id = w.specialty_id "
                 "WHERE w.status = 'waiting' ORDER BY w.created_at")
    return pd.DataFrame(rows, columns=["id", "patient", "specialty",
                                       "preferred date", "joined"])


def freed_slots():
    """Slots released by a real cancellation that nobody has re-booked."""
    rows = _rows(
        "SELECT a.doctor_id, d.full_name, d.specialty_id, s.name, "
        "a.appointment_date, a.appointment_time FROM appointments a "
        "JOIN doctors d ON d.doctor_id = a.doctor_id "
        "JOIN specialties s ON s.specialty_id = d.specialty_id "
        "WHERE a.status = 'cancelled' AND a.appointment_date >= %s "
        "AND NOT EXISTS (SELECT 1 FROM appointments b "
        "WHERE b.doctor_id = a.doctor_id "
        "AND b.appointment_date = a.appointment_date "
        "AND b.appointment_time = a.appointment_time "
        "AND b.status <> 'cancelled') "
        "ORDER BY a.appointment_date, a.appointment_time", (date.today(),))
    slots = [{"doctor_id": r[0], "doctor": r[1], "specialty_id": r[2],
              "specialty": r[3], "date": r[4], "time": _as_time(r[5])}
             for r in rows]
    unique = {(s["doctor_id"], s["date"], s["time"]): s for s in slots}
    return list(unique.values())


def candidates(slot):
    """Waiting patients for the slot's specialty, first come first served.
    A patient who prefers another date, or is already booked at that time,
    is left out."""
    rows = _rows(
        "SELECT w.waiting_id, pt.full_name, w.preferred_date, w.created_at "
        "FROM waiting_list w JOIN patients pt ON pt.patient_id = w.patient_id "
        "WHERE w.specialty_id = %s AND w.status = 'waiting' "
        "AND (w.preferred_date IS NULL OR w.preferred_date = %s) "
        "AND NOT EXISTS (SELECT 1 FROM appointments b "
        "WHERE b.patient_id = w.patient_id AND b.appointment_date = %s "
        "AND b.appointment_time = %s AND b.status <> 'cancelled') "
        "ORDER BY w.created_at",
        (slot["specialty_id"], slot["date"], slot["date"], slot["time"]))
    return [{"waiting_id": r[0], "patient": r[1], "preferred": r[2],
             "joined": r[3]} for r in rows]


def approve_reassignment(user, waiting_id, slot):
    """Staff approve giving a freed slot to a waiting-list patient."""
    if user.get("role") != "admin":
        return False, "Admins only."
    rows = _rows("SELECT patient_id FROM waiting_list "
                 "WHERE waiting_id = %s AND status = 'waiting'", (waiting_id,))
    if not rows:
        return False, "That patient is no longer waiting."
    ok, message = book_appointment(rows[0][0], slot["doctor_id"],
                                   slot["date"], slot["time"])
    if ok:
        _run("UPDATE waiting_list SET status = 'booked' "
             "WHERE waiting_id = %s", (waiting_id,))
    return ok, message