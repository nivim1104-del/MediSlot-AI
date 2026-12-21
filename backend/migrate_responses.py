import sys
sys.path.insert(0, "backend")
from db import get_connection

SQL = """CREATE TABLE IF NOT EXISTS appointment_responses (
    response_id INT AUTO_INCREMENT PRIMARY KEY,
    appointment_id INT NOT NULL,
    patient_id INT NOT NULL,
    response ENUM('confirmed', 'cancelled') NOT NULL,
    reason VARCHAR(500) NULL,
    responded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_response_appt (appointment_id),
    FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id),
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
)"""
conn = get_connection()
cur = conn.cursor()
cur.execute(SQL)
conn.commit()
cur.close()
conn.close()
print("appointment_responses table is ready.")
