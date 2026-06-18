"""
database.py – SQLite database layer for the Attendance Monitoring System.
Handles all DB initialization, CRUD operations, and queries.
"""

import sqlite3
import os
from datetime import date, datetime
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database.db")


def get_connection():
    """Return a new SQLite connection with row_factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables and seed default admin + settings on first run."""
    conn = get_connection()
    cur = conn.cursor()

    # ── Students table ──────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id  TEXT    UNIQUE NOT NULL,
            name        TEXT    NOT NULL,
            department  TEXT    NOT NULL,
            year        TEXT    NOT NULL,
            email       TEXT,
            phone       TEXT,
            image_path  TEXT,
            registered_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── Attendance table ─────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id    TEXT NOT NULL,
            date          TEXT NOT NULL,
            time          TEXT NOT NULL,
            status        TEXT DEFAULT 'Present',
            UNIQUE(student_id, date)
        )
    """)

    # ── Admin table ──────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS admin (
            id       INTEGER PRIMARY KEY,
            username TEXT    UNIQUE NOT NULL,
            password TEXT    NOT NULL
        )
    """)

    # ── Settings table ───────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # Seed default admin (admin / admin123)
    cur.execute("SELECT COUNT(*) FROM admin")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO admin (username, password) VALUES (?, ?)",
            ("admin", generate_password_hash("admin123"))
        )

    # Seed default settings
    defaults = {
        "smtp_host":        "smtp.gmail.com",
        "smtp_port":        "587",
        "smtp_email":       "",
        "smtp_password":    "",
        "confidence_threshold": "55",
        "capture_count":    "100",
        "email_notify":     "0",
    }
    for k, v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    conn.commit()
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Admin
# ─────────────────────────────────────────────────────────────────────────────

def verify_admin(username: str, password: str) -> bool:
    """Return True if credentials are valid."""
    conn = get_connection()
    row = conn.execute(
        "SELECT password FROM admin WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    if row:
        return check_password_hash(row["password"], password)
    return False


def update_admin_password(username: str, new_password: str):
    """Update admin password hash."""
    conn = get_connection()
    conn.execute(
        "UPDATE admin SET password = ? WHERE username = ?",
        (generate_password_hash(new_password), username)
    )
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Settings
# ─────────────────────────────────────────────────────────────────────────────

def get_settings() -> dict:
    """Return all settings as a plain dict."""
    conn = get_connection()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def save_settings(data: dict):
    """Upsert settings key/value pairs."""
    conn = get_connection()
    for k, v in data.items():
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, v)
        )
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# Students
# ─────────────────────────────────────────────────────────────────────────────

def add_student(student_id, name, department, year, email, phone) -> bool:
    """Insert a new student. Returns False if student_id already exists."""
    try:
        conn = get_connection()
        conn.execute(
            """INSERT INTO students (student_id, name, department, year, email, phone)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (student_id, name, department, year, email, phone)
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        return False


def get_all_students() -> list:
    """Return list of all students ordered by registration date desc."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM students ORDER BY registered_at DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_student_by_sid(student_id: str) -> dict | None:
    """Return a single student dict or None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM students WHERE student_id = ?", (student_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_student(student_id: str):
    """Delete student and all their attendance records."""
    conn = get_connection()
    conn.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
    conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
    conn.commit()
    conn.close()


def get_student_count() -> int:
    conn = get_connection()
    count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    conn.close()
    return count


# ─────────────────────────────────────────────────────────────────────────────
# Attendance
# ─────────────────────────────────────────────────────────────────────────────

def mark_attendance(student_id: str) -> bool:
    """
    Mark attendance for today. Returns True if newly marked, False if duplicate.
    Raises if student_id not in students table.
    """
    today = date.today().isoformat()
    now   = datetime.now().strftime("%H:%M:%S")
    try:
        conn = get_connection()
        conn.execute(
            "INSERT INTO attendance (student_id, date, time, status) VALUES (?, ?, ?, 'Present')",
            (student_id, today, now)
        )
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        # Duplicate – already marked today
        return False


def get_today_stats() -> dict:
    """Return dict with present, absent, total, percentage for today."""
    today = date.today().isoformat()
    conn  = get_connection()
    total   = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    present = conn.execute(
        "SELECT COUNT(*) FROM attendance WHERE date = ?", (today,)
    ).fetchone()[0]
    conn.close()
    absent  = total - present
    pct     = round((present / total * 100), 1) if total > 0 else 0
    return {"total": total, "present": present, "absent": absent, "percentage": pct}


def get_attendance_records(student_id=None, name=None, department=None,
                           date_from=None, date_to=None) -> list:
    """Flexible attendance query with optional filters."""
    conn   = get_connection()
    query  = """
        SELECT a.attendance_id, a.student_id, s.name, s.department,
               a.date, a.time, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.student_id
        WHERE 1=1
    """
    params = []
    if student_id:
        query += " AND a.student_id LIKE ?"
        params.append(f"%{student_id}%")
    if name:
        query += " AND s.name LIKE ?"
        params.append(f"%{name}%")
    if department:
        query += " AND s.department LIKE ?"
        params.append(f"%{department}%")
    if date_from:
        query += " AND a.date >= ?"
        params.append(date_from)
    if date_to:
        query += " AND a.date <= ?"
        params.append(date_to)
    query += " ORDER BY a.date DESC, a.time DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_weekly_trend() -> list:
    """Return last-7-days attendance counts as list of {date, count}."""
    conn = get_connection()
    rows = conn.execute("""
        SELECT date, COUNT(*) as count
        FROM attendance
        WHERE date >= date('now', '-6 days')
        GROUP BY date
        ORDER BY date ASC
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_department_stats() -> list:
    """Return per-department present count for today."""
    today = date.today().isoformat()
    conn  = get_connection()
    rows  = conn.execute("""
        SELECT s.department, COUNT(a.attendance_id) as present
        FROM students s
        LEFT JOIN attendance a ON s.student_id = a.student_id AND a.date = ?
        GROUP BY s.department
    """, (today,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
