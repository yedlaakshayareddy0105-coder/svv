from flask import Flask, render_template, request, redirect, session, url_for, abort
import sqlite3
from datetime import datetime,date 

app = Flask(__name__)
app.secret_key = "secretkey"
app.config['MAX_CONTENT_LENGTH'] = 4 * 1024 * 1024   # 4MB limit
# ---------- DATABASE CONNECTION ----------
def get_db():
    return sqlite3.connect("database.db")


# ---------- ADMIN PROTECTION FUNCTION ----------
def admin_only():
    if session.get("role") != "admin":
        abort(403)

# ---------- CREATE USERS TABLE ----------
conn = get_db()
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    email TEXT UNIQUE,
    password TEXT,
    role TEXT DEFAULT 'user'
)
""")
cursor.execute("""
INSERT OR IGNORE INTO users (name, email, password, role)
VALUES ('Admin', 'admin@gmail.com', 'admin123', 'admin')
""")
conn.commit()
conn.close()


# ---------- CREATE DOCTORS TABLE ----------
conn = get_db()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    specialization TEXT
)
""")

cursor.execute("SELECT COUNT(*) FROM doctors")
count = cursor.fetchone()[0]

if count == 0:
    doctors_list = [
        ("Dr. Ravi", "Cardiologist"),
        ("Dr. Priya", "Dermatologist"),
        ("Dr. Arun", "Orthopedic"),
        ("Dr. Meena", "Pediatrician"),
        ("Dr. Kiran", "Neurologist"),
        ("Dr. Sneha", "Gynecologist"),
        ("Dr. Raj", "ENT Specialist"),
        ("Dr. Anil", "General"),
        ("Dr. Divya", "Psychiatrist"),
        ("Dr. Mohan", "Dentist")
    ]
    cursor.executemany("INSERT INTO doctors (name, specialization) VALUES (?, ?)", doctors_list)

conn.commit()
conn.close()


# ---------- CREATE APPOINTMENTS TABLE ----------
conn = get_db()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_email TEXT,
    doctor_name TEXT,
    date TEXT,
    time TEXT
)
""")

conn.commit()
conn.close()


# ---------- CREATE PROFILE TABLE ----------
conn = get_db()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE,
    name TEXT,
    dob TEXT,
    gender TEXT,
    phone TEXT,
    address TEXT,
    blood_group TEXT,
    allergies TEXT,
    medications TEXT,
    emergency_name TEXT,
    emergency_phone TEXT
)
""")

conn.commit()
conn.close()


# ---------- CREATE MEDICAL RECORDS TABLE ----------
conn = get_db()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS medical_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_email TEXT,
    title TEXT,
    file TEXT,
    date TEXT
)
""")

conn.commit()
conn.close()


# ---------- CREATE SLOTS TABLE ----------
conn = get_db()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_name TEXT,
    date TEXT,
    time TEXT
)
""")

conn.commit()
conn.close()


# ---------- LOGIN ----------
@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        mode = request.form["mode"]

        conn = get_db()
        cursor = conn.cursor()

        # 🔴 ADMIN LOGIN
        if mode == "admin":
            cursor.execute("""
            SELECT * FROM users WHERE email=? AND password=? AND role='admin'
            """, (email, password))

            admin = cursor.fetchone()

            if admin:
                session["user"] = admin[2]
                session["name"] = admin[1]
                session["role"] = "admin"
                conn.close()
                return redirect("/admin_dashboard")
            else:
                error = "Invalid admin credentials!"

        # 🔵 USER LOGIN
        else:
            cursor.execute("""
            SELECT * FROM users WHERE email=? AND password=? AND role='user'
            """, (email, password))

            user = cursor.fetchone()

            if user:
                session["user"] = user[2]
                session["name"] = user[1]
                session["role"] = "user"
                conn.close()
                return redirect(url_for("dashboard"))
            else:
                error = "Invalid email or password!"

        conn.close()

    return render_template("login.html", error=error)

# ---------- REGISTER ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    error = None

    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()
        cursor = conn.cursor()

        try:
            cursor.execute("""
            INSERT INTO users (name, email, password, role)
            VALUES (?, ?, ?, ?)
            """, (name, email, password, "user"))

            conn.commit()
            conn.close()

            return redirect("/login")

        except:
            error = "Email already exists!"
            conn.close()

    return render_template("register.html", error=error)


# ---------- DASHBOARD ----------
@app.route("/dashboard")
def dashboard():
    if session.get("role") == "admin":
        return redirect("/admin_dashboard")

    if "user" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM profile WHERE email=?", (session["user"],))
    profile = cursor.fetchone()

    conn.close()

    profile_complete = True if profile else False

    return render_template("dashboard.html",
                           user=session["name"],
                           profile_complete=profile_complete)


# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------- BOOK ----------
@app.route("/book")
def book():
    if session.get("role") == "admin":
        return redirect("/admin_dashboard")

    if "user" not in session:
        return redirect(url_for("login"))

    conn = get_db()
    cursor = conn.cursor()

    # ✅ PROFILE CHECK
    cursor.execute("SELECT * FROM profile WHERE email=?", (session["user"],))
    profile = cursor.fetchone()

    if not profile:
        conn.close()
        return redirect(url_for("dashboard"))

    msg = request.args.get("msg")

    # ✅ GET SLOTS (ADMIN CREATED)
    cursor.execute("SELECT * FROM slots")
    slots = cursor.fetchall()

    # ✅ GET DOCTORS (MAIN FIX)
    cursor.execute("SELECT * FROM doctors")
    doctors = cursor.fetchall()

    # ✅ GET BOOKED
    cursor.execute("SELECT doctor_name, date, time FROM appointments")
    booked = cursor.fetchall()

    conn.close()

    return render_template(
        "book.html",
        slots=slots,
        doctors=doctors,
        booked=booked,
        msg=msg
    )

@app.route("/book_slot", methods=["POST"])
def book_slot():
    if "user" not in session:
        return redirect("/login")

    doctor = request.form["doctor"]
    date_ = request.form["date"]
    time = request.form["time"]

    conn = get_db()
    cursor = conn.cursor()

    # CHECK ALREADY BOOKED
    cursor.execute("""
    SELECT * FROM appointments
    WHERE doctor_name=? AND date=? AND time=?
    """, (doctor, date_, time))

    if cursor.fetchone():
        conn.close()
        return redirect("/book?msg=booked")

    # INSERT
    cursor.execute("""
    INSERT INTO appointments (user_email, doctor_name, date, time)
    VALUES (?, ?, ?, ?)
    """, (session["user"], doctor, date_, time))

    conn.commit()
    conn.close()

    return redirect("/book?msg=success")

@app.route("/my_appointments")
def my_appointments():
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM appointments WHERE user_email=?", (session["user"],))
    appointments = cursor.fetchall()

    conn.close()

    current_date = str(date.today())   # ✅ ADD THIS

    return render_template(
        "my_appointments.html",
        appointments=appointments,
        current_date=current_date   # ✅ PASS TO HTML
    )

# ---------- CANCEL APPOINTMENT ----------
@app.route("/cancel/<int:id>", methods=["POST"])
def cancel(id):
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM appointments WHERE id=?", (id,))

    conn.commit()
    conn.close()

    return redirect("/my_appointments")

# ---------- RESCHEDULE ----------
@app.route("/reschedule/<int:id>")
def reschedule(id):
    if "user" not in session:
        return redirect("/login")

    return redirect("/book")

@app.route("/profile")
def profile():
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM profile WHERE email=?", (session["user"],))
    data = cursor.fetchone()

    conn.close()

    return render_template("profile.html", data=data)

@app.route("/save_profile", methods=["POST"])
def save_profile():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT OR REPLACE INTO profile
    (email, name, dob, gender, phone, address, blood_group, allergies, medications, emergency_name, emergency_phone)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session["user"],
        request.form["name"],
        request.form["dob"],
        request.form["gender"],
        request.form["phone"],
        request.form["address"],
        request.form["blood"],
        request.form["allergies"],
        request.form["meds"],
        request.form["e_name"],
        request.form["e_phone"]
    ))

    conn.commit()
    conn.close()

    return redirect("/dashboard")

@app.route("/medical_records")
def medical_records():
    if "user" not in session:
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM profile WHERE email=?", (session["user"],))
    profile = cursor.fetchone()

    cursor.execute("SELECT * FROM appointments WHERE user_email=?", (session["user"],))
    appointments = cursor.fetchall()

    cursor.execute("SELECT * FROM medical_records WHERE user_email=?", (session["user"],))
    records = cursor.fetchall()

    conn.close()

    current_date = datetime.now()

    return render_template(
        "medical_records.html",
        profile=profile,
        appointments=appointments,
        records=records,
        current_date=current_date
    )


# ---------- ADMIN DASHBOARD ----------
@app.route("/admin_dashboard")
def admin_dashboard():
    admin_only()
    
    conn = get_db()          # ✅ use your function
    cursor = conn.cursor()
    # ✅ GET ALL SLOTS
    cursor.execute("SELECT * FROM slots")
    slots = cursor.fetchall()

    # ✅ GET BOOKED APPOINTMENTS (doctor, date, time, user)
    cursor.execute("SELECT doctor_name, date, time, user_email FROM appointments")
    booked = cursor.fetchall()
    conn.close()

    # ✅ CURRENT DATE (for completed status)
    current_date = str(date.today())

    return render_template("admin_dashboard.html",
                           slots=slots,
                           booked=booked,
                           current_date=current_date)

# ---------- ADD SLOT ----------
@app.route("/add_slot", methods=["POST"])
def add_slot():
    admin_only()
    
    doctor = request.form["doctor"]
    date = request.form["date"]
    time = request.form["time"]

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO slots (doctor_name, date, time)
    VALUES (?, ?, ?)
    """, (doctor, date, time))

    conn.commit()
    conn.close()

    return redirect("/admin_dashboard")


# ---------- DELETE SLOT ----------
@app.route("/delete_slot/<int:id>")
def delete_slot(id):
    admin_only()
    
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM slots WHERE id=?", (id,))

    conn.commit()
    conn.close()

    return redirect("/admin_dashboard")


# ---------- VIEW ALL APPOINTMENTS ----------
@app.route("/all_appointments")
def all_appointments():
    admin_only()
    
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT user_email, doctor_name, date, time 
    FROM appointments
    """)

    data = cursor.fetchall()
    conn.close()

    return render_template("all_appointments.html", data=data)

@app.route("/edit_slot/<int:id>", methods=["GET", "POST"])
def edit_slot(id):
    admin_only()
   
    conn = get_db()
    cursor = conn.cursor()

    if request.method == "POST":
        doctor = request.form["doctor"]
        date = request.form["date"]
        time = request.form["time"]

        cursor.execute("""
        UPDATE slots
        SET doctor_name=?, date=?, time=?
        WHERE id=?
        """, (doctor, date, time, id))

        conn.commit()
        conn.close()

        return redirect("/admin_dashboard")

    cursor.execute("SELECT * FROM slots WHERE id=?", (id,))
    slot = cursor.fetchone()
    conn.close()

    return render_template("edit_slot.html", slot=slot)
# ---------- RUN ----------
if __name__ == "__main__":
    app.run(debug=True)