import os
import re
import json
import sqlite3
from datetime import date
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, jsonify, session
from werkzeug.utils import secure_filename
import google.generativeai as genai

app = Flask(__name__)

# Required for Flask Sessions to work securely
app.secret_key = os.getenv("FLASK_SECRET_KEY", "super_secret_fallback_key")

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)

# 🚀 Gemini Model Initialization
model = genai.GenerativeModel("gemini-3.5-flash")

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ─── FILE SIZE LIMIT CONFIGURATION (MAX 500MB / 0.5 GB) ───
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "database2.db")  # Unified single database file

# ─── ALLOWED FILE EXTENSIONS ───
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg', 'gif', 'zip'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def init_db_auto():
    """Database tables checked/created automatically on server start"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # quiz_results table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quiz_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reg_no TEXT,
            quiz_id INTEGER,
            score INTEGER,
            total INTEGER,
            submission_date TEXT
        );
    """)
    
    # results table (For Admin/Staff View)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT,
            roll_number TEXT,
            quiz_name TEXT,
            marks INTEGER
        );
    """)
    
    # staff/teachers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            username TEXT,
            password TEXT,
            email TEXT
        );
    """)

    # students table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reg_no TEXT,
            name TEXT,
            password TEXT
        );
    """)

    # assignments table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            description TEXT,
            deadline TEXT
        );
    """)

    # submissions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reg_no TEXT,
            assignment_title TEXT,
            submission_text TEXT
        );
    """)

    # quizzes table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS quizzes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT,
            num_questions INTEGER,
            deadline TEXT,
            questions_content TEXT
        );
    """)

    # notifications table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_type TEXT,
            message TEXT,
            is_read INTEGER DEFAULT 0
        );
    """)

    conn.commit()
    conn.close()
    print("🎯 [DATABASE] All tables verified/created successfully in dynamic path!")


# ─── CORE ROUTING ───

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

@app.route("/mark_read/<int:notif_id>")
def mark_read(notif_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
    conn.commit()
    conn.close()
    return "OK"

# ─── UNIFIED LOGIN SYSTEM (ONE FORM FOR ALL) ───
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # 1. Admin Authentication Check
        if username == "admin" and password == "admin123":
            session.clear()
            session['admin'] = True
            session["user_type"] = "admin"
            session["username"] = "Admin"
            return redirect('/add_staff')

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # 2. Teacher/Staff Authentication Check
        cursor.execute("SELECT * FROM teachers WHERE username=? AND password=?", (username, password))
        teacher = cursor.fetchone()
        if teacher:
            session.clear()
            session["user_type"] = "teacher"
            session["username"] = username
            conn.close()
            return redirect('/teacher_dashboard')

        # 3. Student Authentication Check
        cursor.execute("SELECT * FROM students WHERE reg_no=? AND password=?", (username, password))
        student = cursor.fetchone()
        if student:
            session.clear()
            session["user_type"] = "student"
            session["reg_no"] = student[1]
            session["student_name"] = student[2]
            conn.close()
            return redirect('/student_dashboard')

        conn.close()
        return "Invalid Username or Password ❌"

    return render_template('login.html')


# ─── ADMIN / STAFF MANAGE ROUTING ───

@app.route('/view_staff')
def view_staff():
    if not session.get('admin'):
        return redirect('/login')

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    staff = conn.execute("SELECT * FROM teachers").fetchall() # Synced table to 'teachers'
    conn.close()

    return render_template('view.html', staff=staff)

@app.route('/view_results')
def view_results():
    if session.get('user_type') not in ['admin', 'teacher']:
        return redirect('/login')

    conn = sqlite3.connect(DB_PATH)
    results = conn.execute("SELECT student_name, roll_number, quiz_name, marks FROM results").fetchall()
    conn.close()

    return render_template('view_results.html', results=results)

@app.route('/add_staff', methods=['GET', 'POST'])
def add_staff():
    if not session.get('admin'):
        return redirect('/login')

    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO teachers (name, username, email, password) VALUES (?, ?, ?, ?)", (name, name, email, password))
        conn.commit()
        conn.close()

        return """
        <script>
            alert('Staff Added Successfully!');
            window.location.href='/view_staff';
        </script>
        """
    return render_template('add_staff.html')


# ─── NOTIFICATIONS ROUTING ───
@app.route("/alter_teachers")
def alter_teachers():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    try:
        # 🚀 This alters the table structure safely
        cursor.execute("ALTER TABLE teachers ADD COLUMN password TEXT;")
        conn.commit()
        message = "<h2>Table 'teachers' altered successfully! 'password' column added. ✅</h2>"
    except sqlite3.OperationalError as e:
        # Catches the error if the column already exists
        message = f"<h2>Notice: {str(e)}</h2>"
    finally:
        conn.close()
        
    return f"{message}<a href='/'>Go Home</a>"

@app.route("/notifications")
def notifications():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT message FROM notifications WHERE user_type='student' AND is_read=0")
    data = cursor.fetchall()
    conn.close()
    return render_template("notifications.html", notifications=data)

@app.route("/get_notifications/<user_type>")
def get_notifications(user_type):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, message, is_read FROM notifications WHERE user_type = ? ORDER BY id DESC", (user_type,))
    data = cursor.fetchall()
    conn.close()

    notifications_list = [{"id": n[0], "message": n[1], "is_read": n[2]} for n in data]
    return jsonify(notifications_list)


# ─── TEACHER ROUTING ───

@app.route("/teacher_dashboard")
def teacher_dashboard():
    if session.get("user_type") != "teacher":
        return redirect('/login')

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    total_students = cursor.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    total_assignments = cursor.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]
    total_submissions = cursor.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
    conn.close()

    return render_template(
        "teacher_dash.html",
        total_students=total_students,
        total_assignments=total_assignments,
        total_submissions=total_submissions
    )

@app.route("/upload_assignment", methods=["POST"])
def upload_assignment():
    if session.get("user_type") != "teacher": return redirect('/login')
    title = request.form["title"]
    description = request.form["description"]
    deadline = request.form["deadline"]

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO assignments (title, description, deadline) VALUES (?, ?, ?)", (title, description, deadline))
    conn.commit()
    conn.close()
    return redirect("/teacher_dashboard")

@app.route("/generate_quiz", methods=["POST"])
def generate_quiz():
    if session.get("user_type") != "teacher": return redirect('/login')
    topic = request.form["topic"]
    num_questions = request.form["num_questions"]
    deadline = request.form.get("deadline")

    quiz_prompt = f"""Create exactly {num_questions} multiple-choice questions about {topic}.
Format exactly like this:
Question 1: What is Python?
A) Programming Language
B) Database
C) Browser
D) Operating System
Correct Answer: A

Rules:
1. Do NOT use markdown symbols like #, ##, ###, **, *, or ---.
2. Provide exactly 4 options (A, B, C, D) for each question.
3. Absolutely do not add any introduction, notes, titles, or explanations."""
    try:
        response = model.generate_content(quiz_prompt)
        generated_quiz_content = response.text
    except Exception as e:
        generated_quiz_content = f"Error generating quiz: {str(e)}"

    return render_template(
        "ai_quiz_result.html",
        topic=topic,
        num_questions=num_questions,
        deadline=deadline,
        result=generated_quiz_content,
    )

@app.route("/save_and_assign_quiz", methods=["POST"])
def save_and_assign_quiz():
    if session.get("user_type") != "teacher": return redirect('/login')
    topic = request.form["topic"]
    num_questions = request.form["num_questions"]
    deadline = request.form["deadline"]
    questions_content = request.form.get("questions_content", "")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO quizzes (topic, num_questions, deadline, questions_content) VALUES (?, ?, ?, ?)", 
                   (topic, num_questions, deadline, questions_content))
    conn.commit()
    conn.close()

    return "<h2>Quiz Saved Successfully ✅</h2><a href='/teacher_dashboard'>Back to Dashboard</a>"

@app.route("/generate_assignment", methods=["POST"])
def generate_assignment():
    if session.get("user_type") != "teacher": return redirect('/login')
    topic = request.form["topic"]
    prompt = f"Generate 5 assignment questions for the topic:\n{topic}\n\nGive only the questions in numbered format."
    response = model.generate_content(prompt)

    return render_template("ai_assignment.html", title=topic, result=response.text)

@app.route("/save_ai_assignment", methods=["POST"])
def save_ai_assignment():
    if session.get("user_type") != "teacher": return redirect('/login')
    title = request.form["title"]
    description = request.form["description"]

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO assignments (title, description) VALUES (?, ?)", (title, description))
    conn.commit()
    conn.close()
    return redirect("/teacher_dashboard")

@app.route("/view_students")
def view_students():
    if session.get("user_type") != "teacher": return redirect('/login')
    conn = sqlite3.connect(DB_PATH)
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()
    return render_template("view_students.html", students=students)

@app.route("/add_student", methods=["GET", "POST"])
def add_student():
    if session.get("user_type") != "teacher": return redirect('/login')
    if request.method == "POST":
        reg_no = request.form["reg_no"]
        name = request.form["name"]
        password = request.form["password"]

        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO students (reg_no, name, password) VALUES (?, ?, ?)", (reg_no, name, password))
        conn.commit()
        conn.close()
        return "<h2>Student Added Successfully ✅</h2><a href='/teacher_dashboard'>Back to Dashboard</a>"

    return render_template("add_student.html")

@app.route("/view_submissions")
def view_submissions():
    if session.get("user_type") != "teacher": return redirect('/login')
    conn = sqlite3.connect(DB_PATH)
    submissions = conn.execute("SELECT * FROM submissions").fetchall()
    conn.close()
    return render_template("view_submissions.html", submissions=submissions)

@app.route("/view_quizzes")
def view_quizzes():
    if session.get("user_type") != "teacher": return redirect('/login')
    conn = sqlite3.connect(DB_PATH)
    quizzes = conn.execute("SELECT id, topic, num_questions, deadline FROM quizzes").fetchall()
    conn.close()
    return str(quizzes)


# ─── STUDENT ROUTING ───

@app.route("/student_dashboard")
def student_dashboard():
    if session.get("user_type") != "student":
        return redirect('/login')

    reg_no = session.get("reg_no")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    assignments = cursor.execute("SELECT id, title, description, deadline FROM assignments").fetchall()
    quizzes = cursor.execute("""
        SELECT id, topic, num_questions, deadline FROM quizzes
        WHERE id NOT IN (SELECT quiz_id FROM quiz_results WHERE reg_no = ?)
    """, (reg_no,)).fetchall()
    conn.close()

    return render_template("student_dash.html", assignments=assignments, quizzes=quizzes)

@app.route("/take_quiz/<int:quiz_id>")
def take_quiz(quiz_id):
    if session.get("user_type") != "student": return redirect('/login')
        
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    quiz = cursor.execute("SELECT topic, num_questions, questions_content FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
    conn.close()

    if quiz is None: return "Quiz not found"

    topic, num_questions, raw_content = quiz[0], quiz[1], quiz[2] or ""
    parsed_questions = []
    current_question = None

    for line in raw_content.split("\n"):
        line = line.strip()
        if line.lower().startswith("correct answer:") or line.lower().startswith("correct:"):
            ans_letter = re.sub(r"^(?:correct answer|correct)\s*[:\-]*\s*", "", line, flags=re.IGNORECASE).strip()
            if current_question: current_question["correct"] = ans_letter.upper()
            continue
            
        if not line: continue
            
        is_new_question = re.match(r"^(?:Question\s*\d+[:\.]?|\d+[\.\)]|\*\*?Question\s*\d+)", line, re.IGNORECASE)
        is_option = re.match(r"^[A-Da-d][\.\)]", line)
        
        if is_new_question:
            if current_question and len(current_question["options"]) >= 2:
                parsed_questions.append(current_question)
            clean_q = re.sub(r"^(?:Question\s*\d+[\.:\-]*|\d+[\.\)]|\*\*?Question\s*\d+[\.:\-]*)\s*", "", line, flags=re.IGNORECASE).strip()
            current_question = {"question": clean_q, "options": [], "correct": "A"} 
        elif is_option and current_question:
            clean_opt = re.sub(r"^[A-Da-d][\.\)]\s*", "", line).strip()
            current_question["options"].append(clean_opt)
        elif current_question:
            if not current_question["options"]: current_question["question"] += " " + line
            else: current_question["options"][-1] += " " + line

    if current_question and len(current_question["options"]) >= 2:
        parsed_questions.append(current_question)

    return render_template("quiz_test.html", topic=topic, num_questions=num_questions, questions_json=json.dumps(parsed_questions))

@app.route("/submit_quiz_score", methods=["POST"])
def submit_quiz_score():
    if session.get("user_type") != "student":
        return jsonify({"status": "error", "message": "Unauthorized"}), 403

    data = request.get_json()
    student_name = data.get("student_name")
    roll_number = data.get("roll_number")
    quiz_id = data.get("quiz_id")
    score = data.get("score")
    total = data.get("total")
    today = date.today().strftime("%Y-%m-%d")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO quiz_results (reg_no, quiz_id, score, total, submission_date) VALUES (?, ?, ?, ?, ?)", 
                   (roll_number, quiz_id, score, total, today))
    cursor.execute("INSERT INTO results (student_name, roll_number, quiz_name, marks) VALUES (?, ?, ?, ?)", 
                   (student_name, roll_number, f"Quiz {quiz_id}", score))
    conn.commit()
    conn.close()

    return jsonify({"status": "success", "message": "Score saved successfully!"})


# ─── MULTI-FORMAT & SIZE RANGE UPLOAD ───
@app.route("/submit_assignment", methods=["POST"])
def submit_assignment():
    if session.get("user_type") != "student": 
        return redirect('/login')
        
    reg_no = request.form["reg_no"]
    title = request.form["assignment_title"]
    
    if 'file' not in request.files:
        return "No file part ❌"
        
    file = request.files["file"]

    if file.filename == '':
        return "No selected file ❌"

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(file_path)

        # 🎯 Custom Range Check (Min: 5 KB to Max: 500 MB)
        file_size = os.path.getsize(file_path)
        min_size = 5 * 1024           # 5 KB Range Start
        max_size = 500 * 1024 * 1024   # 500 MB Range End

        if not (min_size <= file_size <= max_size):
            os.remove(file_path)  # Size correct-ah illana file-ai server-ilirundhu delete seithidum
            return f"File size out of range! Allowed range is 5KB to 500MB. Your file: {file_size / (1024*1024):.2f} MB ❌"

        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("INSERT INTO submissions (reg_no, assignment_title, submission_text) VALUES (?, ?, ?)", (reg_no, title, filename))
        conn.commit()
        conn.close()

        return "<h2>File Uploaded Successfully (PDF/Image/ZIP) ✅</h2><a href='/student_dashboard'>Back to Dashboard</a>"
    else:
        return "Invalid File Format! Only PDF, PNG, JPG, JPEG, GIF, and ZIP are allowed ❌"


# ─── LOGOUT & FIX TOOLS ───

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route("/fix_db")
def fix_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 🚀 Pazhaya teachers table-ai muzhuvathaga delete (drop) seiyuroom
    cursor.execute("DROP TABLE IF EXISTS teachers;")
    conn.commit()
    conn.close()
    
    # Fresh ah puthu columns (`name`, `username`, `email`, `password`) oda create seiyuroom
    init_db_auto()
    return "<h2>Teachers table successfully deleted and recreated with all columns! ✅</h2><a href='/'>Go Home</a>"
# ─── APP RUN EXECUTION ───
if __name__ == "__main__":
    init_db_auto()  # Server run aagumpodhe tables config aagi vidum
    app.run(debug=True)