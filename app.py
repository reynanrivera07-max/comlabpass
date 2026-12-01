from flask import Flask, render_template, request, redirect, url_for, session, flash
import database

app = Flask(__name__)
app.secret_key = 'secret123'

def reassign_alphabetical_pc_numbers():
    """Sorts all registered users alphabetically by name and updates their pc_number sequentially."""
    conn = database.get_db()
    cursor = conn.cursor(dictionary=True, buffered=True)
    cursor.execute("SELECT user_id FROM users ORDER BY name ASC")
    users = cursor.fetchall()
    
    for index, user in enumerate(users, start=1):
        cursor.execute("UPDATE users SET pc_number = %s WHERE user_id = %s", (index, user['user_id']))
    
    conn.commit()
    cursor.close()
    conn.close()

# ---------------------------------------------------------------------------
# Public Booking Page (Home)
# ---------------------------------------------------------------------------
@app.route('/')
def index():
    session.pop('admin_logged_in', None)
    database.init_db()

    conn = database.get_db()
    cursor = conn.cursor(dictionary=True, buffered=True)
    cursor.execute("SELECT * FROM lab_slots ORDER BY slot_id DESC")
    slots = cursor.fetchall()
    cursor.execute("SELECT * FROM users ORDER BY name ASC")
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('book.html', slots=slots, users=users)

# ---------------------------------------------------------------------------
# Book Lab Slot
# ---------------------------------------------------------------------------
@app.route('/book', methods=['POST'])
def book_slot():
    slot_id = request.form.get('slot_id')
    conn = database.get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute(
        "UPDATE lab_slots SET booked_count = booked_count + 1 WHERE slot_id = %s AND booked_count < capacity",
        (slot_id,)
    )
    conn.commit()
    if cursor.rowcount > 0:
        flash("Lab session booked successfully!", "success")
    else:
        flash("This session is already full!", "danger")
    cursor.close()
    conn.close()
    return redirect(url_for('index'))

# ---------------------------------------------------------------------------
# RFID Check-In Terminal
# ---------------------------------------------------------------------------
@app.route('/checkin', methods=['GET', 'POST'])
def checkin():
    if request.method == 'POST':
        rfid_id = request.form.get('rfid_id', '').strip()
        if not rfid_id:
            flash("Please scan or enter an RFID card.", "warning")
            return redirect(url_for('checkin'))

        conn = database.get_db()
        cursor = conn.cursor(dictionary=True, buffered=True)
        cursor.execute("SELECT name, pc_number FROM users WHERE rfid_id = %s", (rfid_id,))
        user = cursor.fetchone()
        
        if not user:
            flash(f"RFID card ({rfid_id}) is not registered! Please register with the administrator.", "danger")
        else:
            cursor.execute(
                "SELECT checkin_id FROM checkins WHERE rfid_id = %s AND DATE(checkin_time) = CURDATE()",
                (rfid_id,)
            )
            existing = cursor.fetchone()
            if existing:
                flash(f"{user['name']} has ALREADY checked in today! (Only 1 check-in allowed per RFID).", "warning")
            else:
                cursor.execute("INSERT INTO checkins (rfid_id) VALUES (%s)", (rfid_id,))
                conn.commit()
                pc_text = f" You are PC #{user['pc_number']}" if user.get('pc_number') else ""
                flash(f"Welcome, {user['name']}! You have successfully checked-in.{pc_text}", "success")
                
        cursor.close()
        conn.close()
        return redirect(url_for('checkin'))
        
    return render_template('checkin.html')

# ---------------------------------------------------------------------------
# Admin Authentication (Direct Login)
# ---------------------------------------------------------------------------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        user_input = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        conn = database.get_db()
        cursor = conn.cursor(dictionary=True, buffered=True)
        cursor.execute(
            "SELECT * FROM admins WHERE (email = %s OR account = %s) AND password = %s",
            (user_input, user_input, password)
        )
        admin = cursor.fetchone()
        cursor.close()
        conn.close()

        if admin:
            session['admin_logged_in'] = True
            session['admin_email'] = admin.get('email') if admin.get('email') else admin.get('account')
            flash("Login successful! Welcome to the Admin Dashboard.", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid email address or password.", "danger")

    return render_template('admin_login.html')

# ---------------------------------------------------------------------------
# Admin Dashboard
# ---------------------------------------------------------------------------
@app.route('/admin')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    conn = database.get_db()
    cursor = conn.cursor(dictionary=True, buffered=True)
    
    cursor.execute("""
        SELECT c.checkin_id, c.rfid_id, c.checkin_time, 
               COALESCE(u.name, 'Unregistered Card') AS name,
               COALESCE(u.pc_number, 'N/A') AS pc_number
        FROM checkins c
        LEFT JOIN users u ON c.rfid_id = u.rfid_id
        ORDER BY c.checkin_time DESC
    """)
    logs = cursor.fetchall()

    cursor.execute("SELECT * FROM users ORDER BY name ASC")
    registered_users = cursor.fetchall()

    cursor.execute("SELECT * FROM lab_slots ORDER BY slot_id DESC")
    slots = cursor.fetchall()

    cursor.close()
    conn.close()
    return render_template('admin.html', slots=slots, logs=logs, registered_users=registered_users)

# ---------------------------------------------------------------------------
# Admin Slot Actions
# ---------------------------------------------------------------------------
@app.route('/admin/add_slot', methods=['POST'])
def add_slot():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    session_data = {
        'session_date': request.form.get('session_date'),
        'start_time': request.form.get('start_time'),
        'end_time': request.form.get('end_time'),
        'capacity': request.form.get('capacity'),
    }
    conn = database.get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute(
        "INSERT INTO lab_slots (session_date, start_time, end_time, capacity, booked_count) VALUES (%s, %s, %s, %s, 0)",
        (session_data['session_date'], session_data['start_time'], session_data['end_time'], session_data['capacity'])
    )
    conn.commit()
    cursor.close()
    conn.close()
    flash("New lab slot added.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/update_slot/<int:slot_id>', methods=['POST'])
def update_slot(slot_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    conn = database.get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute(
        """
        UPDATE lab_slots SET session_date = %s, start_time = %s, end_time = %s, capacity = %s
        WHERE slot_id = %s
        """,
        (
            request.form.get('session_date'),
            request.form.get('start_time'),
            request.form.get('end_time'),
            request.form.get('capacity'),
            slot_id,
        ),
    )
    conn.commit()
    cursor.close()
    conn.close()
    flash("Lab slot updated.", "success")
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete_slot/<int:slot_id>', methods=['POST'])
def delete_slot(slot_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
    conn = database.get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("DELETE FROM lab_slots WHERE slot_id = %s", (slot_id,))
    conn.commit()
    cursor.close()
    conn.close()
    flash("Lab slot removed.", "success")
    return redirect(url_for('admin_dashboard'))

# ---------------------------------------------------------------------------
# RFID Registration & PC Assignment
# ---------------------------------------------------------------------------
@app.route('/admin/register_rfid', methods=['POST'])
def register_rfid():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    student_id = request.form.get('student_id', '').strip()
    name = request.form.get('name', '').strip()
    rfid_id = request.form.get('rfid_id', '').strip()

    if not student_id or not name or not rfid_id:
        flash("Student ID, Student Name, and RFID Tag ID are all required.", "warning")
        return redirect(url_for('admin_dashboard'))

    conn = database.get_db()
    cursor = conn.cursor(dictionary=True, buffered=True)

    cursor.execute("SELECT name FROM users WHERE rfid_id = %s OR student_id = %s", (rfid_id, student_id))
    existing = cursor.fetchone()

    if existing:
        flash(f"RFID ID or Student ID is ALREADY registered to '{existing['name']}'.", "warning")
        cursor.close()
        conn.close()
    else:
        try:
            cursor.execute("INSERT INTO users (student_id, name, rfid_id) VALUES (%s, %s, %s)", (student_id, name, rfid_id))
            conn.commit()

            reassign_alphabetical_pc_numbers()

            cursor.execute("SELECT pc_number FROM users WHERE rfid_id = %s", (rfid_id,))
            new_user = cursor.fetchone()
            pc_num = new_user['pc_number'] if new_user else 'N/A'
            cursor.close()
            conn.close()

            flash(f"Successfully registered {name} ({student_id}) to PC #{pc_num}!", "success")
        except Exception as e:
            cursor.close()
            conn.close()
            flash(f"Error registering card: {str(e)}", "danger")

    return redirect(url_for('admin_dashboard'))

# ---------------------------------------------------------------------------
# Delete User & Re-index PCs
# ---------------------------------------------------------------------------
@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    conn = database.get_db()
    cursor = conn.cursor(buffered=True)
    cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
    conn.commit()
    cursor.close()
    conn.close()

    reassign_alphabetical_pc_numbers()
    flash("Student card removed successfully.", "success")
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)