from datetime import date

import pandas as pd

from db import get_connection


def _rows(sql, params=()):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def get_stats():
    count = lambda sql, p=(): _rows(sql, p)[0][0]
    return {
        "patients": count("SELECT COUNT(*) FROM patients"),
        "appointments": count("SELECT COUNT(*) FROM appointments"),
        "attended": count("SELECT COUNT(*) FROM appointments "
                          "WHERE status = 'attended'"),
        "missed": count("SELECT COUNT(*) FROM appointments "
                        "WHERE status = 'no_show'"),
        "cancelled": count("SELECT COUNT(*) FROM appointments "
                           "WHERE status = 'cancelled'"),
        "upcoming": count("SELECT COUNT(*) FROM appointments "
                          "WHERE appointment_date >= %s "
                          "AND status IN ('pending', 'confirmed')",
                          (date.today(),)),
        "flagged": count(
            "SELECT COUNT(*) FROM appointments a "
            "JOIN predictions p ON p.appointment_id = a.appointment_id "
            "AND p.prediction_id = (SELECT MAX(prediction_id) FROM predictions "
            "WHERE appointment_id = a.appointment_id) "
            "WHERE a.appointment_date >= %s "
            "AND a.status IN ('pending', 'confirmed') AND p.flagged = 1",
            (date.today(),)),
    }


def appointments_table():
    """Every appointment with the patient, doctor and latest risk score."""
    rows = _rows(
        "SELECT a.appointment_id, a.appointment_date, a.appointment_time, "
        "pt.full_name, d.full_name, s.name, a.status, p.risk_score, p.flagged "
        "FROM appointments a "
        "JOIN patients pt ON pt.patient_id = a.patient_id "
        "JOIN doctors d ON d.doctor_id = a.doctor_id "
        "JOIN specialties s ON s.specialty_id = d.specialty_id "
        "LEFT JOIN predictions p ON p.appointment_id = a.appointment_id "
        "AND p.prediction_id = (SELECT MAX(prediction_id) FROM predictions "
        "WHERE appointment_id = a.appointment_id) "
        "ORDER BY a.appointment_date, a.appointment_time")
    df = pd.DataFrame(rows, columns=[
        "id", "date", "time", "patient", "doctor", "specialty", "status",
        "risk_score", "flagged"])
    df["time"] = df["time"].astype(str).str[-8:-3]
    df["risk_score"] = pd.to_numeric(df["risk_score"])
    return df


def patients_table():
    rows = _rows(
        "SELECT pt.patient_id, pt.full_name, u.email, pt.phone, pt.city, "
        "COUNT(a.appointment_id) FROM patients pt "
        "JOIN users u ON u.user_id = pt.user_id "
        "LEFT JOIN appointments a ON a.patient_id = pt.patient_id "
        "GROUP BY pt.patient_id, pt.full_name, u.email, pt.phone, pt.city "
        "ORDER BY pt.full_name")
    return pd.DataFrame(rows, columns=["id", "name", "email", "phone",
                                       "city", "appointments"])


def doctors_table():
    rows = _rows("SELECT d.doctor_id, d.full_name, s.name, d.is_active "
                 "FROM doctors d JOIN specialties s "
                 "ON s.specialty_id = d.specialty_id ORDER BY s.name")
    return pd.DataFrame(rows, columns=["id", "doctor", "specialty", "active"])


def mark_outcome(user, appointment_id, outcome):
    """Admins record whether an open appointment was attended or missed."""
    if user.get("role") != "admin":
        return False
    if outcome not in ("attended", "no_show"):
        return False
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE appointments SET status = %s "
                "WHERE appointment_id = %s AND appointment_date <= %s "
                "AND status IN ('pending', 'confirmed')",
                (outcome, appointment_id, date.today()))
    changed = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()
    return changed == 1