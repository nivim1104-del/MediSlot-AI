"""Upgrades the MediSlot AI database. Safe to run more than once.
It only adds things: nothing is deleted and existing rows are kept."""
from db import get_connection

DEPARTMENTS = [  # (name, description, icon key)
    ("General Medicine", "General health and common illnesses", "stethoscope"),
    ("Cardiology", "Heart specialist", "heart"),
    ("Neurology", "Neurologist", "brain"),
    ("Neurosurgery", "Neurosurgeon", "brain"),
    ("Orthopedics", "Bone and joint specialist", "bone"),
    ("Dermatology", "Skin specialist", "skin"),
    ("Pediatrics", "Child specialist", "child"),
    ("Gynecology", "Women's health", "woman"),
    ("Ophthalmology", "Eye specialist", "eye"),
    ("ENT", "Ear, nose and throat", "ear"),
    ("Oncology", "Cancer specialist", "ribbon"),
    ("Gastroenterology", "Digestive system specialist", "stomach"),
    ("Pulmonology", "Respiratory specialist", "lungs"),
    ("Psychiatry", "Mental health specialist", "mind"),
    ("Urology", "Urinary system specialist", "kidney"),
]
REASONS = ["Heavy Rainfall / Bad Weather", "Personal Problems",
           "Accident or Emergency", "Family Emergency", "Work Commitments",
           "Transportation Issues", "Other"]
AVATARS = ["a1", "a2", "a3", "a4", "a5", "a6"]
DEFAULT_LOCATION = "Main Hospital"

TABLES = [
    """CREATE TABLE IF NOT EXISTS locations (
        location_id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        name_key VARCHAR(100) NOT NULL UNIQUE,
        source ENUM('admin', 'patient') NOT NULL DEFAULT 'admin',
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS cancellation_reasons (
        reason_id INT AUTO_INCREMENT PRIMARY KEY,
        label VARCHAR(100) NOT NULL UNIQUE
    )""",
    """CREATE TABLE IF NOT EXISTS cancellations (
        cancellation_id INT AUTO_INCREMENT PRIMARY KEY,
        appointment_id INT NOT NULL,
        reason_id INT NOT NULL,
        note VARCHAR(300),
        cancelled_by ENUM('patient', 'admin') NOT NULL,
        cancelled_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id),
        FOREIGN KEY (reason_id) REFERENCES cancellation_reasons(reason_id)
    )""",
    """CREATE TABLE IF NOT EXISTS reschedule_requests (
        request_id INT AUTO_INCREMENT PRIMARY KEY,
        appointment_id INT NOT NULL,
        note VARCHAR(300),
        status ENUM('open', 'done', 'dismissed') NOT NULL DEFAULT 'open',
        requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id)
    )""",
    """CREATE TABLE IF NOT EXISTS slot_offers (
        offer_id INT AUTO_INCREMENT PRIMARY KEY,
        waiting_id INT NOT NULL,
        doctor_id INT NOT NULL,
        slot_date DATE NOT NULL,
        slot_time TIME NOT NULL,
        status ENUM('offered', 'accepted', 'declined', 'expired')
            NOT NULL DEFAULT 'offered',
        offered_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        expires_at DATETIME NOT NULL,
        FOREIGN KEY (waiting_id) REFERENCES waiting_list(waiting_id),
        FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id)
    )""",
]

# (table, column, definition). Foreign keys are added with the column.
COLUMNS = [
    ("specialties", "description", "VARCHAR(150) NULL"),
    ("specialties", "icon", "VARCHAR(30) NULL"),
    ("specialties", "is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
    ("doctors", "qualification", "VARCHAR(100) NULL"),
    ("doctors", "avatar", "VARCHAR(20) NULL"),
    ("doctors", "location_id",
     "INT NULL, ADD CONSTRAINT fk_doctors_location "
     "FOREIGN KEY (location_id) REFERENCES locations(location_id)"),
    ("waiting_list", "doctor_id",
     "INT NULL, ADD CONSTRAINT fk_waiting_doctor "
     "FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id)"),
    ("waiting_list", "location_id",
     "INT NULL, ADD CONSTRAINT fk_waiting_location "
     "FOREIGN KEY (location_id) REFERENCES locations(location_id)"),
    ("waiting_list", "auto_book", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("predictions", "risk_category", "VARCHAR(10) NULL"),
    ("predictions", "note", "VARCHAR(255) NULL"),
]
INDEXES = [
    ("appointments", "idx_appt_patient_date", "patient_id, appointment_date"),
    ("appointments", "idx_appt_date", "appointment_date"),
    ("doctors", "idx_doctor_place", "location_id, specialty_id"),
]


def normalise(name):
    """'  Chennai   ' and 'chennai' become the same key."""
    return " ".join(name.split()).lower()


def one(cur, sql, params=()):
    cur.execute(sql, params)
    return cur.fetchone()[0]


def has_column(cur, table, column):
    return one(cur, "SELECT COUNT(*) FROM information_schema.columns "
                    "WHERE table_schema = DATABASE() AND table_name = %s "
                    "AND column_name = %s", (table, column)) > 0


def has_index(cur, table, index):
    return one(cur, "SELECT COUNT(*) FROM information_schema.statistics "
                    "WHERE table_schema = DATABASE() AND table_name = %s "
                    "AND index_name = %s", (table, index)) > 0


def migrate(conn):
    cur = conn.cursor()
    done = []

    for sql in TABLES:
        cur.execute(sql)
    for table, column, definition in COLUMNS:
        if not has_column(cur, table, column):
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
            done.append(f"added {table}.{column}")
    for table, index, columns in INDEXES:
        if not has_index(cur, table, index):
            cur.execute(f"CREATE INDEX {index} ON {table} ({columns})")
            done.append(f"added index {index}")

    # Wider status lists. Existing values are kept.
    cur.execute("ALTER TABLE notifications MODIFY delivery_status "
                "ENUM('simulated', 'sent', 'delivered', 'failed') "
                "DEFAULT 'simulated'")
    cur.execute("ALTER TABLE notifications MODIFY patient_response "
                "ENUM('none', 'confirmed', 'cancelled', "
                "'reschedule_requested') DEFAULT 'none'")

    # Cancellation reasons
    for label in REASONS:
        cur.execute("INSERT IGNORE INTO cancellation_reasons (label) "
                    "VALUES (%s)", (label,))

    # Default location, and a place for every city patients already entered
    cur.execute("INSERT IGNORE INTO locations (name, name_key, source) "
                "VALUES (%s, %s, 'admin')",
                (DEFAULT_LOCATION, normalise(DEFAULT_LOCATION)))
    default_id = one(cur, "SELECT location_id FROM locations "
                          "WHERE name_key = %s", (normalise(DEFAULT_LOCATION),))
    cur.execute("SELECT DISTINCT city FROM patients WHERE city IS NOT NULL")
    for (city,) in cur.fetchall():
        if city and city.strip():
            cur.execute("INSERT IGNORE INTO locations (name, name_key, "
                        "source) VALUES (%s, %s, 'patient')",
                        (" ".join(city.split()), normalise(city)))

    # Existing doctors belong to the default hospital and get an avatar
    cur.execute("UPDATE doctors SET location_id = %s "
                "WHERE location_id IS NULL", (default_id,))
    cur.execute("SELECT doctor_id FROM doctors WHERE avatar IS NULL "
                "ORDER BY doctor_id")
    for number, (doctor_id,) in enumerate(cur.fetchall()):
        cur.execute("UPDATE doctors SET avatar = %s WHERE doctor_id = %s",
                    (AVATARS[number % len(AVATARS)], doctor_id))

    # The 15 departments, each with one demo doctor and a weekday schedule
    total = one(cur, "SELECT COUNT(*) FROM doctors")
    for name, description, icon in DEPARTMENTS:
        cur.execute("INSERT IGNORE INTO specialties (name, description, icon) "
                    "VALUES (%s, %s, %s)", (name, description, icon))
        if cur.rowcount == 0:
            cur.execute("UPDATE specialties SET description = %s, icon = %s "
                        "WHERE name = %s AND description IS NULL",
                        (description, icon, name))
            continue
        total += 1
        cur.execute("INSERT INTO doctors (full_name, specialty_id, "
                    "location_id, avatar, qualification) VALUES "
                    "(%s, %s, %s, %s, %s)",
                    (f"Demo Doctor {total}", cur.lastrowid, default_id,
                     AVATARS[total % len(AVATARS)], f"MD, {name}"))
        doctor_id = cur.lastrowid
        for weekday in range(5):
            cur.execute("INSERT INTO doctor_schedules (doctor_id, weekday, "
                        "start_time, end_time) VALUES (%s, %s, '09:00', "
                        "'17:00')", (doctor_id, weekday))
        done.append(f"added department {name}")

    conn.commit()
    cur.close()
    return done


if __name__ == "__main__":
    connection = get_connection()
    changes = migrate(connection)
    connection.close()
    print("\n".join(changes) if changes else "Already up to date.")