from flask import Flask, render_template, request, redirect, session
from flask_mysqldb import MySQL

app = Flask(__name__)
app.secret_key = "healthtrack_secret"

# Database
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = '9389590091'
app.config['MYSQL_DB'] = 'health_track'

mysql = MySQL(app)

# Home
@app.route('/')
def home():
    return render_template('index.html')

# Register
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO users(name,email,password,role) VALUES(%s,%s,%s,%s)",
            (name,email,password,role)
        )
        mysql.connection.commit()
        cur.close()

        return redirect('/login')

    return render_template('register.html')

# Login
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s AND password=%s",
                    (email, password))
        user = cur.fetchone()
        cur.close()

        if user:
            session['user_id'] = user[0]
            session['name'] = user[1].strip()
            session['role'] = user[4]

            if session['role'] == 'doctor':
                return redirect('/doctor_dashboard')
            else:
                return redirect('/dashboard')
        else:
            return "Invalid Email or Password"

    return render_template('login.html')

@app.route('/add_health', methods=['GET', 'POST'])
def add_health():

    if 'user_id' not in session:
        return redirect('/login')

    if request.method == 'POST':

        heart = request.form['heart_rate']
        bp = request.form['blood_pressure']
        sugar = request.form['sugar_level']
        temp = request.form['temperature']
        oxygen = request.form['oxygen_level']

        cur = mysql.connection.cursor()

        cur.execute("""
            INSERT INTO health_data
            (user_id, heart_rate, blood_pressure, sugar_level, temperature, oxygen_level)
            VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            session['user_id'],
            heart,
            bp,
            sugar,
            temp,
            oxygen
        ))

        mysql.connection.commit()
        cur.close()

        return redirect('/dashboard')

    return render_template('add_health.html')
# Health History
@app.route('/health_history')
def health_history():

    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        SELECT health_id,
               heart_rate,
               blood_pressure,
               sugar_level,
               temperature,
               oxygen_level,
               record_date
        FROM health_data
        WHERE user_id=%s
        ORDER BY record_date DESC
    """, (session['user_id'],))

    records = cur.fetchall()

    cur.close()

    return render_template(
        'health_history.html',
        records=records,
        name=session['name']
    )

@app.route('/upload_record', methods=['GET', 'POST'])
def upload_record():
    if request.method == 'POST':
        file = request.files['report']   # ✅ FIXED NAME
        description = request.form['description']

        if file:
            file.save("static/uploads/" + file.filename)

        return redirect('/dashboard')

    return render_template('upload_record.html')

@app.route('/medicines', methods=['GET', 'POST'])
def medicines():

    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    if request.method == 'POST':

        name = request.form['medicine_name']
        dosage = request.form['dosage']
        reminder_time = request.form['reminder_time']
        frequency = request.form['frequency']
        start_date = request.form['start_date']
        end_date = request.form['end_date']

        cur.execute("""
            INSERT INTO medicines
            (user_id, medicine_name, dosage, reminder_time,
             frequency, start_date, end_date, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'Active')
        """,
        (
            session['user_id'],
            name,
            dosage,
            reminder_time,
            frequency,
            start_date,
            end_date
        ))

        mysql.connection.commit()
        cur.close()

        return redirect('/medicines')

    cur.execute("""
        SELECT medicine_id,
               medicine_name,
               dosage,
               reminder_time,
               frequency,
               start_date,
               end_date,
               status
        FROM medicines
        WHERE user_id=%s
        ORDER BY reminder_time
    """, (session['user_id'],))

    medicines_list = cur.fetchall()

    cur.close()

    return render_template(
        'medicines.html',
        medicines=medicines_list,
        name=session['name']
    )
@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit_health(id):
    cur = mysql.connection.cursor()

    if request.method == 'POST':
        heart = request.form['heart_rate']
        bp = request.form['blood_pressure']
        sugar = request.form['sugar_level']
        temp = request.form['temperature']
        oxygen = request.form['oxygen_level']

        cur.execute("""
            UPDATE health_data
            SET heart_rate=%s, blood_pressure=%s, 
                    sugar_level=%s, 
                    temperature=%s, 
                    oxygen_level=%s
            WHERE health_id=%s
        """, (heart, bp, sugar, temp, oxygen, id))

        mysql.connection.commit()
        return redirect('/dashboard')

    # GET
    cur.execute("SELECT * FROM health_data WHERE health_id=%s", (id,))
    record = cur.fetchone()

    return render_template('edit_health.html', record=record)

# Dashboard (PATIENT)
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    # Health data
    cur.execute("SELECT * FROM health_data WHERE user_id=%s", (session['user_id'],))
    records = cur.fetchall()

    processed_records = []
    sugar_values = []
    dates = []

    for row in records:
        try: sugar = int(row[4])
        except: sugar = 0

        try: bp = int(row[3].split('/')[0])
        except: bp = 0

        try: oxygen = int(row[6])
        except: oxygen = 0

        status = "Normal"
        if sugar > 140:
            status = "High Sugar ⚠"
        elif bp > 140:
            status = "High BP ⚠"
        elif oxygen < 95:
            status = "Low Oxygen ⚠"

        processed_records.append((row, status))
        sugar_values.append(sugar)
        dates.append(str(row[7]))

    # ✅ FIXED APPOINTMENTS QUERY
    cur.execute("""
        SELECT appointment_id, doctor_name, appointment_date, appointment_time, status 
        FROM appointments 
        WHERE TRIM(LOWER(patient_name)) = TRIM(LOWER(%s))
        ORDER BY appointment_id DESC
    """, (session['name'],))

    appointments = cur.fetchall()
    

    cur.close()

    return render_template(
        "dashboard.html",
        records=processed_records,
        appointments=appointments,
        sugar_values=sugar_values,
        dates=dates,
        name=session['name']
    )

# Book Appointment
@app.route('/appointment', methods=['GET','POST'])
def appointment():
    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("SELECT name FROM users WHERE LOWER(role)='doctor'")
    doctors = [d[0].strip() for d in cur.fetchall()]

    if request.method == 'POST':
        name = session['name']
        doctor = request.form['doctor_name'].strip()
        date = request.form['appointment_date']
        time = request.form['appointment_time']

        cur.execute("""
            INSERT INTO appointments 
            (patient_name, doctor_name, appointment_date, appointment_time, status)
            VALUES (%s,%s,%s,%s,'Pending')
        """, (name, doctor, date, time))

        mysql.connection.commit()
        cur.close()

        return redirect('/dashboard')

    return render_template('appointment.html', doctors=doctors)

# Doctor Dashboard
@app.route('/doctor_dashboard')
def doctor_dashboard():
    if 'user_id' not in session:
        return redirect('/login')

    if session.get('role') != 'doctor':
        return "Access Denied ❌"

    cur = mysql.connection.cursor()

    # ✅ SHOW ONLY OWN PATIENTS
    cur.execute("""
        SELECT * FROM appointments
        WHERE TRIM(LOWER(doctor_name)) = TRIM(LOWER(%s))
        ORDER BY appointment_id DESC
    """, (session['name'],))

    data = cur.fetchall()

    cur.close()

    return render_template('doctor_dashboard.html',
                           appointments=data,
                           new_count=0)

# Approve
@app.route('/approve/<int:id>')
def approve(id):
    if session.get('role') != 'doctor':
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        UPDATE appointments 
        SET status='Approved' 
        WHERE appointment_id=%s 
        AND TRIM(LOWER(doctor_name)) = TRIM(LOWER(%s))
    """, (id, session['name']))

    mysql.connection.commit()
    cur.close()

    return redirect('/doctor_dashboard')

# Reject
@app.route('/reject/<int:id>')
def reject(id):
    if session.get('role') != 'doctor':
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        UPDATE appointments 
        SET status='Rejected' 
        WHERE appointment_id=%s 
        AND TRIM(LOWER(doctor_name)) = TRIM(LOWER(%s))
    """, (id, session['name']))

    mysql.connection.commit()
    cur.close()

    return redirect('/doctor_dashboard')

# ✅ DELETE AFTER SEEN
@app.route('/delete_appointment/<int:id>')
def delete_appointment(id):
    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    cur.execute("""
        DELETE FROM appointments
        WHERE appointment_id=%s
        AND TRIM(LOWER(patient_name)) = TRIM(LOWER(%s))
    """, (id, session['name']))

    mysql.connection.commit()
    cur.close()

    return redirect('/dashboard')
@app.route('/health_goals', methods=['GET', 'POST'])
def health_goals():

    if 'user_id' not in session:
        return redirect('/login')

    cur = mysql.connection.cursor()

    if request.method == 'POST':

        goal_name = request.form['goal_name']
        target = request.form['target']
        unit = request.form['unit']
        start_date = request.form['start_date']
        end_date = request.form['end_date']

        cur.execute("""
            INSERT INTO health_goals
            (user_id, goal_name, target, progress, unit,
             start_date, end_date, status)
            VALUES (%s, %s, %s, 0, %s, %s, %s, 'In Progress')
        """,
        (
            session['user_id'],
            goal_name,
            target,
            unit,
            start_date,
            end_date
        ))

        mysql.connection.commit()

    cur.execute("""
        SELECT goal_id,
               goal_name,
               target,
               progress,
               unit,
               start_date,
               end_date,
               status
        FROM health_goals
        WHERE user_id=%s
        ORDER BY end_date
    """, (session['user_id'],))

    goals = cur.fetchall()

    cur.close()

    return render_template(
        'health_goals.html',
        goals=goals,
        name=session['name']
    )

# Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    app.run(debug=True)