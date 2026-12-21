import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

from mysql.connector import errors

from db import get_connection
from features import build_features

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "ml"))
MODEL_VERSION = "rf-calibrated-v1"


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def _as_time(value):
    """MySQL TIME columns arrive as timedelta; turn them into time."""
    if isinstance(value, timedelta):
        return (datetime.min + value).time()
    return value


def get_patient_id(user_id):
    rows = _rows("SELECT patient_id FROM patients WHERE user_id = %s",
                 (user_id,))
    return rows[0][0] if rows else None


def get_specialties():
    return _rows("SELECT specialty_id, name FROM specialties ORDER BY name")


def get_doctors(specialty_id):
    return _rows("SELECT doctor_id, full_name FROM doctors "
                 "WHERE specialty_id = %s AND is_active = TRUE "
                 "ORDER BY full_name", (specialty_id,))


def generate_slots(schedules, booked, day, now):
    """schedules: (start, end, minutes) rows. booked: times already taken."""
    taken = {_as_time(t) for t in booked}
    slots = []
    for start, end, minutes in schedules:
        current = datetime.combine(day, _as_time(start))
        finish = datetime.combine(day, _as_time(end))
        while current + timedelta(minutes=minutes) <= finish:
            if current > now and current.time() not in taken:
                slots.append(current.time())
            current += timedelta(minutes=minutes)
    return sorted(slots)


def available_slots(doctor_id, day):
    schedules = _rows("SELECT start_time, end_time, slot_minutes "
                      "FROM doctor_schedules "
                      "WHERE doctor_id = %s AND weekday = %s",
                      (doctor_id, day.weekday()))
    booked = [r[0] for r in _rows(
        "SELECT appointment_time FROM appointments "
        "WHERE doctor_id = %s AND appointment_date = %s "
        "AND status <> 'cancelled'", (doctor_id, day))]
    return generate_slots(schedules, booked, day, datetime.now())


def _score_and_save(conn, appointment_id, patient_id, doctor_id, day, slot):
    """Estimate no-show risk and store it. Never changes the booking."""
    from predict import predict_no_show  # loads the saved model

    cur = conn.cursor()
    cur.execute("SELECT date_of_birth, gender, city, disability, "
                "needs_companion FROM patients WHERE patient_id = %s",
                (patient_id,))
    dob, gender, city, disability, companion = cur.fetchone()
    cur.execute("SELECT s.name FROM doctors d JOIN specialties s "
                "ON s.specialty_id = d.specialty_id WHERE d.doctor_id = %s",
                (doctor_id,))
    specialty = cur.fetchone()[0]
    patient = {"date_of_birth": dob, "gender": gender, "city": city,
               "disability": disability, "needs_companion": bool(companion)}
    result = predict_no_show(
        build_features(patient, specialty, day, slot, date.today()))
    cur.execute("INSERT INTO predictions (appointment_id, risk_score, "
                "flagged, model_version) VALUES (%s, %s, %s, %s)",
                (appointment_id, result["risk_score"], result["flagged"],
                 MODEL_VERSION))
    conn.commit()
    cur.close()


def book_appointment(patient_id, doctor_id, day, slot):
    if slot not in available_slots(doctor_id, day):
        return False, "That time is no longer available. Please pick another."
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO appointments (patient_id, doctor_id, "
                    "appointment_date, appointment_time) "
                    "VALUES (%s, %s, %s, %s)",
                    (patient_id, doctor_id, day, slot))
        appointment_id = cur.lastrowid
        cur.execute("INSERT INTO notifications (appointment_id, message) "
                    "VALUES (%s, %s)",
                    (appointment_id, f"Appointment booked for {day} at "
                                     f"{slot.strftime('%H:%M')}. Please confirm."))
        conn.commit()
    except errors.IntegrityError:
        conn.rollback()
        return False, "Someone just booked that time. Please pick another."
    finally:
        cur.close()
    try:
        _score_and_save(conn, appointment_id, patient_id, doctor_id, day, slot)
    except Exception as error:  # the booking stays valid without a score
        print("Prediction skipped:", error)
    finally:
        conn.close()
    return True, f"Booked for {day} at {slot.strftime('%H:%M')}."


def list_appointments(patient_id):
    rows = _rows(
        "SELECT a.appointment_id, a.appointment_date, a.appointment_time, "
        "a.status, d.full_name, s.name FROM appointments a "
        "JOIN doctors d ON d.doctor_id = a.doctor_id "
        "JOIN specialties s ON s.specialty_id = d.specialty_id "
        "WHERE a.patient_id = %s "
        "ORDER BY a.appointment_date DESC, a.appointment_time DESC",
        (patient_id,))
    return [(i, d, _as_time(t), st, doc, sp) for i, d, t, st, doc, sp in rows]


def change_status(appointment_id, patient_id, new_status):
    """Patients may confirm a pending booking or cancel an open one."""
    allowed = {"confirmed": "('pending')",
               "cancelled": "('pending', 'confirmed')"}[new_status]
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"UPDATE appointments SET status = %s "
                f"WHERE appointment_id = %s AND patient_id = %s "
                f"AND status IN {allowed}",
                (new_status, appointment_id, patient_id))
    changed = cur.rowcount
    if changed:
        cur.execute("INSERT INTO notifications (appointment_id, message, "
                    "patient_response) VALUES (%s, %s, %s)",
                    (appointment_id, f"Patient {new_status} the appointment.",
                     new_status))
    conn.commit()
    cur.close()
    conn.close()
    return changed == 1