"""
app.py – Flask entry point for the Attendance Monitoring System.
Handles routing, session auth, MJPEG streaming, and API endpoints.
"""

import os
import threading
from datetime import date, timedelta
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, Response, jsonify, send_file)

from modules.database import (
    init_db, verify_admin, update_admin_password,
    add_student, get_all_students, get_student_by_sid, delete_student,
    get_student_count, get_today_stats, get_attendance_records,
    get_weekly_trend, get_department_stats,
    get_settings, save_settings
)
from modules.train    import train_model, is_model_trained
from modules.reports  import generate_csv, generate_excel, generate_pdf

# ── App setup ─────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(__file__)
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "ams-secret-key-change-in-prod-2026")

DATASET_DIR = os.path.join(BASE_DIR, "dataset")
os.makedirs(DATASET_DIR, exist_ok=True)

# Initialise DB on startup
with app.app_context():
    init_db()


# ── Auth decorator ────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "admin" not in session:
            flash("Please log in to access the dashboard.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ── Auth routes ───────────────────────────────────────────────────────────────
@app.route("/", methods=["GET"])
def index():
    if "admin" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if "admin" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if verify_admin(username, password):
            session["admin"] = username
            flash(f"Welcome back, {username}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# ── Dashboard ─────────────────────────────────────────────────────────────────
@app.route("/dashboard")
@login_required
def dashboard():
    stats   = get_today_stats()
    trained = is_model_trained()
    trend   = get_weekly_trend()
    dept    = get_department_stats()
    return render_template("dashboard.html",
                           stats=stats, trained=trained,
                           trend=trend, dept_stats=dept,
                           active="dashboard")


@app.route("/api/stats")
@login_required
def api_stats():
    """JSON endpoint for real-time dashboard refresh."""
    stats = get_today_stats()
    trend = get_weekly_trend()
    dept  = get_department_stats()
    return jsonify(stats=stats, trend=trend, dept=dept)


# ── Student Registration ──────────────────────────────────────────────────────
@app.route("/register", methods=["GET", "POST"])
@login_required
def register():
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip()
        name       = request.form.get("name", "").strip()
        department = request.form.get("department", "").strip()
        year       = request.form.get("year", "").strip()
        email      = request.form.get("email", "").strip()
        phone      = request.form.get("phone", "").strip()

        if not all([student_id, name, department, year]):
            flash("Student ID, Name, Department and Year are required.", "danger")
            return render_template("register.html", active="register")

        ok = add_student(student_id, name, department, year, email, phone)
        if not ok:
            flash(f"Student ID '{student_id}' already exists.", "danger")
            return render_template("register.html", active="register")

        flash(f"Student '{name}' registered successfully! Now capture face images.", "success")
        return redirect(url_for("capture_page", student_id=student_id))

    return render_template("register.html", active="register")


@app.route("/capture/<student_id>")
@login_required
def capture_page(student_id):
    student = get_student_by_sid(student_id)
    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("register"))
    settings = get_settings()
    capture_count = int(settings.get("capture_count", 100))
    return render_template("capture.html", student=student,
                           capture_count=capture_count, active="register")


@app.route("/api/capture/<student_id>", methods=["POST"])
@login_required
def api_capture(student_id):
    """Launch webcam capture in a background thread and return JSON status."""
    from modules.register import capture_faces
    settings = get_settings()
    count = int(settings.get("capture_count", 100))

    result = capture_faces(student_id, capture_count=count)
    return jsonify(result)


# ── Students list ─────────────────────────────────────────────────────────────
@app.route("/students")
@login_required
def students():
    all_students = get_all_students()
    return render_template("students.html", students=all_students, active="register")


@app.route("/students/<student_id>/delete", methods=["POST"])
@login_required
def remove_student(student_id):
    from modules.register import delete_student_images
    delete_student(student_id)
    delete_student_images(student_id)
    flash("Student and all face data deleted.", "success")
    return redirect(url_for("students"))


# ── Training ──────────────────────────────────────────────────────────────────
@app.route("/train")
@login_required
def train_page():
    from modules.register import list_registered_ids
    registered = list_registered_ids()
    return render_template("train.html", registered=registered,
                           trained=is_model_trained(), active="train")


@app.route("/api/train", methods=["POST"])
@login_required
def api_train():
    """Blocking training call – returns JSON result."""
    result = train_model()
    return jsonify(result)


# ── Recognition / Live Feed ───────────────────────────────────────────────────
@app.route("/recognition")
@login_required
def recognition():
    trained = is_model_trained()
    return render_template("recognition.html", trained=trained, active="recognition")


@app.route("/video_feed")
@login_required
def video_feed():
    settings  = get_settings()
    threshold = int(settings.get("confidence_threshold", 55))
    from modules.recognize import generate_frames
    return Response(
        generate_frames(confidence_threshold=threshold),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


# ── Attendance Records ────────────────────────────────────────────────────────
@app.route("/attendance")
@login_required
def attendance():
    sid        = request.args.get("student_id", "")
    name       = request.args.get("name", "")
    department = request.args.get("department", "")
    date_from  = request.args.get("date_from", "")
    date_to    = request.args.get("date_to", "")

    records = get_attendance_records(
        student_id=sid or None,
        name=name or None,
        department=department or None,
        date_from=date_from or None,
        date_to=date_to or None,
    )
    return render_template("attendance.html", records=records,
                           filters=request.args, active="attendance")


# ── Reports ───────────────────────────────────────────────────────────────────
@app.route("/reports")
@login_required
def reports():
    today     = date.today()
    week_from = (today - timedelta(days=6)).isoformat()
    return render_template("reports.html",
                           today=today.isoformat(),
                           week_from=week_from,
                           active="reports")


@app.route("/reports/export/<fmt>")
@login_required
def export_report(fmt):
    date_from = request.args.get("date_from", date.today().isoformat())
    date_to   = request.args.get("date_to",   date.today().isoformat())
    period    = request.args.get("period",    "daily")

    import io
    if fmt == "csv":
        data     = generate_csv(date_from, date_to, period)
        filename = f"attendance_{date_from}_to_{date_to}.csv"
        return send_file(io.BytesIO(data), mimetype="text/csv",
                         as_attachment=True, download_name=filename)
    elif fmt == "excel":
        data     = generate_excel(date_from, date_to, period)
        filename = f"attendance_{date_from}_to_{date_to}.xlsx"
        return send_file(io.BytesIO(data),
                         mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                         as_attachment=True, download_name=filename)
    elif fmt == "pdf":
        data     = generate_pdf(date_from, date_to, period)
        filename = f"attendance_{date_from}_to_{date_to}.pdf"
        return send_file(io.BytesIO(data), mimetype="application/pdf",
                         as_attachment=True, download_name=filename)
    else:
        flash("Unknown export format.", "danger")
        return redirect(url_for("reports"))


# ── Settings ──────────────────────────────────────────────────────────────────
@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        action = request.form.get("action")

        if action == "save_settings":
            data = {
                "smtp_host":             request.form.get("smtp_host", ""),
                "smtp_port":             request.form.get("smtp_port", "587"),
                "smtp_email":            request.form.get("smtp_email", ""),
                "smtp_password":         request.form.get("smtp_password", ""),
                "confidence_threshold":  request.form.get("confidence_threshold", "55"),
                "capture_count":         request.form.get("capture_count", "100"),
                "email_notify":          "1" if request.form.get("email_notify") else "0",
            }
            save_settings(data)
            flash("Settings saved successfully.", "success")

        elif action == "change_password":
            cur_pass  = request.form.get("current_password", "")
            new_pass  = request.form.get("new_password", "")
            conf_pass = request.form.get("confirm_password", "")
            if not verify_admin(session["admin"], cur_pass):
                flash("Current password is incorrect.", "danger")
            elif new_pass != conf_pass:
                flash("New passwords do not match.", "danger")
            elif len(new_pass) < 6:
                flash("Password must be at least 6 characters.", "danger")
            else:
                update_admin_password(session["admin"], new_pass)
                flash("Password changed successfully.", "success")

        return redirect(url_for("settings"))

    cfg = get_settings()
    return render_template("settings.html", cfg=cfg, active="settings")


# ── Run ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000, threaded=True)
