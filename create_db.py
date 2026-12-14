import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Staff Table
cursor.execute("""
CREATE TABLE IF NOT EXISTS staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT DEFAULT 'staff'
)
""")

# Results Table
cursor.execute("""
CREATE TABLE IF NOT EXISTS results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_name TEXT,
    roll_number TEXT,
    quiz_name TEXT,
    marks INTEGER
)
""")

# Default Admin Account
cursor.execute("""
INSERT OR IGNORE INTO staff (name, email, password, role)
VALUES (?, ?, ?, ?)
""", (
    "Admin",
    "admin@gmail.com",
    "admin123",
    "admin"
))

conn.commit()
conn.close()

print("Database created successfully!")