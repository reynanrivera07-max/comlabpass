import mysql.connector

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'lu_labbook_db'
}

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def init_db():
    conn = get_db()
    cursor = conn.cursor(buffered=True)

    # Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            student_id VARCHAR(20) UNIQUE,
            rfid_id VARCHAR(50) UNIQUE,
            name VARCHAR(100),
            pc_number INT
        )
    """)

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN student_id VARCHAR(20) UNIQUE")
    except mysql.connector.Error:
        pass

    try:
        cursor.execute("ALTER TABLE users ADD COLUMN pc_number INT")
    except mysql.connector.Error:
        pass

    # Admins Table (Uses Email for Authentication & 2FA)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            admin_id INT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(100) UNIQUE,
            password VARCHAR(50)
        )
    """)

    try:
        cursor.execute("ALTER TABLE admins ADD COLUMN email VARCHAR(100) UNIQUE")
    except mysql.connector.Error:
        pass

    # Lab Slots Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lab_slots (
            slot_id INT AUTO_INCREMENT PRIMARY KEY,
            session_date VARCHAR(20),
            start_time VARCHAR(20),
            end_time VARCHAR(20),
            capacity INT,
            booked_count INT
        )
    """)

    # Checkins Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS checkins (
            checkin_id INT AUTO_INCREMENT PRIMARY KEY,
            rfid_id VARCHAR(50),
            checkin_time DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # (Update email below to your Brevo recipient email)
    cursor.execute("SELECT * FROM admins")
    if not cursor.fetchall():
        cursor.execute("INSERT INTO admins (email, password) VALUES ('your_email@gmail.com', 'admin123')")

    cursor.execute("SELECT * FROM lab_slots")
    if not cursor.fetchall():
        cursor.execute("INSERT INTO lab_slots (session_date, start_time, end_time, capacity, booked_count) VALUES ('2026-11-09', '08:00:00', '12:00:00', 10, 2)")
        cursor.execute("INSERT INTO lab_slots (session_date, start_time, end_time, capacity, booked_count) VALUES ('2026-11-10', '08:00:00', '12:00:00', 10, 0)")
        cursor.execute("INSERT INTO lab_slots (session_date, start_time, end_time, capacity, booked_count) VALUES ('2026-11-10', '13:00:00', '17:00:00', 10, 0)")

    conn.commit()
    cursor.close()
    conn.close()