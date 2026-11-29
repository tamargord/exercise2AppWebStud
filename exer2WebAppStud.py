"""Mobile-friendly classroom attendance prototype."""

import argparse
import csv
import hmac
import io
import json
import math
import os
import re
from pathlib import Path
import secrets
import socket
import sqlite3
import webbrowser
import qrcode
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from contextlib import contextmanager

from flask import Flask, Response, abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, URLSafeTimedSerializer
from werkzeug.serving import make_server
from quizzes import QuizRepository, register_quizzes
from lesson_summaries import register_lesson_summaries
from teaching_ai import register_teaching_ai
from email_verification import register_email_verification


ISRAEL_TIME = ZoneInfo("Asia/Jerusalem")


def israel_time(value, format="%d/%m/%Y %H:%M:%S"):
    """Show stored UTC timestamps in Israel's local time, including DST."""
    return datetime.fromisoformat(value).astimezone(ISRAEL_TIME).strftime(format)


def read_location(form):
    values = [form.get(key, "").strip() for key in ("latitude", "longitude", "accuracy")]
    if not any(values):
        return None
    try:
        lat, lon, accuracy = map(float, values)
        if not all(math.isfinite(x) for x in (lat, lon, accuracy)) or not (
                -90 <= lat <= 90 and -180 <= lon <= 180 and 0 <= accuracy <= 100000):
            raise ValueError
        return lat, lon, accuracy
    except (ValueError, TypeError):
        raise ValueError("Location is invalid. Share your location again before submitting.")


def location_check(lesson, record):
    result = dict(record)
    result.update(location_status="Not shared", distance_m=None)
    if record["latitude"] is None:
        return result
    if lesson["latitude"] is None:
        result["location_status"] = "Campus not set"
        return result
    lat1, lat2 = map(math.radians, (lesson["latitude"], record["latitude"]))
    dlat = lat2 - lat1
    dlon = math.radians(record["longitude"] - lesson["longitude"])
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    distance = 6371000 * 2 * math.asin(math.sqrt(min(1, max(0, a))))
    radius = lesson["radius_m"]
    status = "Within campus radius" if distance <= radius else "Outside campus radius"
    result.update(location_status=status, distance_m=round(distance))
    return result


class AttendanceRepository:
    """Persist attendance and enforce one record per student per session."""

    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS class_sessions (
                    id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                    code TEXT NOT NULL UNIQUE, is_open INTEGER NOT NULL DEFAULT 1);
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY,
                    session_id INTEGER NOT NULL REFERENCES class_sessions(id),
                    student_id TEXT NOT NULL, name TEXT NOT NULL, checked_in_at TEXT NOT NULL,
                    UNIQUE(session_id, student_id));
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY,
                    session_id INTEGER NOT NULL REFERENCES class_sessions(id),
                    name TEXT NOT NULL, kind TEXT NOT NULL,
                    message TEXT NOT NULL, submitted_at TEXT NOT NULL);
            """)
            if "browser_token" not in {column["name"] for column in db.execute("PRAGMA table_info(attendance)")}:
                db.execute("ALTER TABLE attendance ADD COLUMN browser_token TEXT")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS attendance_browser ON attendance(session_id, browser_token)")
            if 'client_request_id' not in {column['name'] for column in db.execute('PRAGMA table_info(feedback)')}:
                db.execute('ALTER TABLE feedback ADD COLUMN client_request_id TEXT')
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS feedback_request ON feedback(session_id, client_request_id)')
            for table, additions in {
                "attendance": {"latitude": "REAL", "longitude": "REAL", "accuracy": "REAL", "location_added_at": "TEXT",
                               "email": "TEXT", "email_verified_at": "TEXT"},
                "class_sessions": {"latitude": "REAL", "longitude": "REAL", "accuracy": "REAL", "radius_m": "REAL"},
            }.items():
                columns = {column["name"] for column in db.execute(f"PRAGMA table_info({table})")}
                for name, sql_type in additions.items():
                    if name not in columns:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}")
            db.execute('CREATE UNIQUE INDEX IF NOT EXISTS attendance_email ON attendance(session_id,email)')
        self.quizzes = QuizRepository(self)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def create_session(self, title):
        for _ in range(10):
            code = secrets.token_hex(3).upper()
            try:
                with self.connect() as db:
                    db.execute("INSERT INTO class_sessions(title, code) VALUES (?, ?)", (title, code))
                return code
            except sqlite3.IntegrityError:
                continue
        raise RuntimeError("Could not allocate a session code. Try again.")

    def sessions(self):
        with self.connect() as db:
            return db.execute("""SELECT s.*, COUNT(a.id) AS attendance_count
                FROM class_sessions s LEFT JOIN attendance a ON a.session_id = s.id
                GROUP BY s.id ORDER BY s.id DESC""").fetchall()

    def find_session(self, code):
        with self.connect() as db:
            return db.execute("SELECT * FROM class_sessions WHERE code = ?", (code,)).fetchone()

    def records(self, session_id):
        with self.connect() as db:
            return db.execute("SELECT * FROM attendance WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()

    def close(self, session_id):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE class_sessions SET is_open = 0 WHERE id = ?", (session_id,))
            db.execute("UPDATE quizzes SET is_open = 0 WHERE session_id = ?", (session_id,))

    def rename_session(self, session_id, title):
        with self.connect() as db:
            db.execute("UPDATE class_sessions SET title=? WHERE id=?", (title, session_id))

    def delete_session(self, session_id):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM quizzes WHERE session_id=?", (session_id,))
            db.execute("DELETE FROM feedback WHERE session_id=?", (session_id,))
            db.execute("DELETE FROM attendance WHERE session_id=?", (session_id,))
            db.execute("DELETE FROM class_sessions WHERE id=?", (session_id,))

    def set_location(self, session_id, location, radius):
        with self.connect() as db:
            db.execute("UPDATE class_sessions SET latitude=?, longitude=?, accuracy=?, radius_m=? WHERE id=?",
                       (*location, radius, session_id))

    def add_feedback(self, session_id, name, kind, message, client_request_id=None):
        with self.connect() as db:
            cursor = db.execute("""INSERT OR IGNORE INTO feedback(session_id, name, kind, message, submitted_at, client_request_id)
                SELECT ?, ?, ?, ?, ?, ? WHERE EXISTS(SELECT 1 FROM class_sessions WHERE id=?)""",
                (session_id, name, kind, message, datetime.now(timezone.utc).isoformat(timespec="seconds"), client_request_id, session_id))
            return cursor.rowcount == 1 or (client_request_id is not None and db.execute(
                'SELECT 1 FROM feedback WHERE session_id=? AND client_request_id=?', (session_id, client_request_id)).fetchone() is not None)

    def feedback(self, session_id):
        with self.connect() as db:
            return db.execute("SELECT * FROM feedback WHERE session_id = ? ORDER BY id DESC",
                              (session_id,)).fetchall()

    def browser_registered(self, session_id, browser_token):
        with self.connect() as db:
            return db.execute("SELECT 1 FROM attendance WHERE session_id = ? AND browser_token = ?",
                              (session_id, browser_token)).fetchone() is not None

    def browser_missing_location(self, session_id, browser_token):
        with self.connect() as db:
            return db.execute("SELECT 1 FROM attendance WHERE session_id=? AND browser_token=? AND latitude IS NULL",
                              (session_id, browser_token)).fetchone() is not None

    def attach_location(self, session_id, browser_token, location):
        with self.connect() as db:
            cursor = db.execute("""UPDATE attendance SET latitude=?, longitude=?, accuracy=?, location_added_at=?
                WHERE session_id=? AND browser_token=? AND latitude IS NULL
                AND EXISTS(SELECT 1 FROM class_sessions WHERE id=? AND is_open=1)""",
                (*location, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 session_id, browser_token, session_id))
            return cursor.rowcount == 1

    def check_in(self, code, student_id, name, browser_token=None, location=None):
        with self.connect() as db:
            # Serialize closure and check-in to avoid accepting a late check-in.
            db.execute("BEGIN IMMEDIATE")
            lesson = db.execute("SELECT * FROM class_sessions WHERE code = ?", (code,)).fetchone()
            if lesson is None or not lesson["is_open"]:
                return "closed"
            if browser_token:
                previous = db.execute("SELECT student_id FROM attendance WHERE session_id = ? AND browser_token = ?",
                                      (lesson["id"], browser_token)).fetchone()
                if previous:
                    return "duplicate" if previous["student_id"] == student_id else "browser_used"
            try:
                db.execute("""INSERT INTO attendance(session_id, student_id, name, checked_in_at, browser_token,
                    latitude, longitude, accuracy) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (lesson["id"], student_id, name,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"), browser_token,
                    *(location or (None, None, None))))
            except sqlite3.IntegrityError:
                return "duplicate"
        return "recorded"


def local_address():
    """Determine the outbound LAN address without sending application data."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as connection:
            connection.connect(("192.0.2.1", 80))
            return connection.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def create_app(test_config=None):
    app = Flask(__name__, instance_path=os.environ.get("APP_INSTANCE_PATH") or None)
    app.add_template_filter(israel_time, "israel_time")
    app.config.update(MAX_CONTENT_LENGTH=262_144, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax", EMAIL_VERIFICATION_REQUIRED=True)
    if test_config is None:
        instance = Path(app.instance_path)
        instance.mkdir(parents=True, exist_ok=True)
        credentials_file = instance / "credentials.json"
        if not credentials_file.exists():
            credentials_file.write_text(json.dumps({"secret": secrets.token_hex(32),
                "password": secrets.token_urlsafe(12)}), encoding="utf-8")
        credentials = json.loads(credentials_file.read_text(encoding="utf-8"))
        app.config.update(SECRET_KEY=credentials["secret"],
            LECTURER_PASSWORD=os.environ.get("LECTURER_PASSWORD") or credentials["password"],
            DATABASE=str(instance / "attendance.sqlite3"))
    else:
        app.config.update(test_config)
    app.config["PUBLIC_URL"] = os.environ.get("APP_PUBLIC_URL", "").rstrip("/")
    if app.config["PUBLIC_URL"].startswith("https://"):
        app.config["SESSION_COOKIE_SECURE"] = True
    repo = AttendanceRepository(app.config["DATABASE"])
    app.extensions["attendance"] = repo
    browser_signer = URLSafeTimedSerializer(app.config["SECRET_KEY"], salt="attendance-browser")

    @app.before_request
    def identify_browser():
        try:
            g.browser_token = browser_signer.loads(request.cookies.get("attendance_browser", ""),
                                                   max_age=180 * 24 * 60 * 60)
            if not isinstance(g.browser_token, str):
                raise BadSignature("Invalid browser token")
            g.new_browser = False
        except BadSignature:
            g.browser_token = secrets.token_hex(32)
            g.new_browser = True

    @app.after_request
    def remember_browser(response):
        if g.get("new_browser"):
            response.set_cookie("attendance_browser", browser_signer.dumps(g.browser_token),
                                max_age=180 * 24 * 60 * 60, httponly=True,
                                secure=request.is_secure, samesite="Lax")
        return response

    def lecturer_only(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("lecturer"):
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    def lesson_or_404(code):
        lesson = repo.find_session(code)
        if lesson is None:
            abort(404)
        return lesson

    @app.before_request
    def csrf_protection():
        session.setdefault("csrf", secrets.token_hex(32))
        if request.method == "POST" and not hmac.compare_digest(
                session["csrf"].encode(), request.form.get("csrf", "").encode()):
            abort(400, description="This form expired. Reload the page and try again.")

    @app.errorhandler(404)
    def missing_page(error):
        return render_template("page.html", page="error", message="That page or class session was not found."), 404

    @app.errorhandler(400)
    def invalid_form(error):
        return render_template("page.html", page="error", message=error.description), 400

    @app.route("/", methods=["GET", "POST"])
    def home():
        active_lessons = [lesson for lesson in repo.sessions() if lesson["is_open"]]
        if request.method == "GET" and len(active_lessons) == 1:
            return redirect(url_for("join", code=active_lessons[0]["code"]))
        if request.method == "POST":
            code = request.form.get("code", "").strip().upper()
            if repo.find_session(code):
                return redirect(url_for("join", code=code))
            flash("Session not found. Check the code with your lecturer.", "error")
        return render_template("page.html", page="home", active_lessons=active_lessons)

    @app.route("/lecturer/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            if hmac.compare_digest(request.form.get("password", "").encode(),
                                   app.config["LECTURER_PASSWORD"].encode()):
                session.clear()
                session.update(lecturer=True, csrf=secrets.token_hex(32))
                return redirect(url_for("dashboard"))
            flash("Incorrect lecturer password.", "error")
        return render_template("page.html", page="login")

    @app.post("/lecturer/logout")
    def logout():
        session.clear()
        return redirect(url_for("home"))

    @app.route("/lecturer", methods=["GET", "POST"])
    @lecturer_only
    def dashboard():
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            if not title or len(title) > 120 or any(ord(char) < 32 for char in title):
                flash("Enter a class name of 1 to 120 characters without control characters.", "error")
            else:
                return redirect(url_for("detail", code=repo.create_session(title)))
        return render_template("page.html", page="dashboard", lessons=repo.sessions())

    @app.get("/lecturer/session/<code>")
    @lecturer_only
    def detail(code):
        lesson = lesson_or_404(code)
        return render_template("page.html", page="detail", lesson=lesson,
            records=[location_check(lesson, row) for row in repo.records(lesson["id"])], feedback=repo.feedback(lesson["id"]),
            join_url=student_url(code))

    @app.route("/lecturer/session/<code>/edit", methods=["GET", "POST"])
    @lecturer_only
    def edit_class(code):
        lesson = lesson_or_404(code)
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            if not title or len(title) > 120 or any(ord(char) < 32 for char in title):
                flash("Enter a class name of 1 to 120 characters without control characters.", "error")
            else:
                repo.rename_session(lesson["id"], title)
                flash("Class name updated.", "success")
                return redirect(url_for("detail", code=code))
        return render_template("page.html", page="edit_class", lesson=lesson)

    @app.route("/lecturer/session/<code>/delete", methods=["GET", "POST"])
    @lecturer_only
    def delete_class(code):
        lesson = lesson_or_404(code)
        if request.method == "POST":
            if request.form.get("confirm_delete") != "yes":
                flash("Confirm that you want to delete this class and its records.", "error")
            else:
                repo.delete_session(lesson["id"])
                flash("Class and its attendance and feedback records deleted.", "success")
                return redirect(url_for("dashboard"))
        return render_template("page.html", page="delete_class", lesson=lesson,
            attendance_count=len(repo.records(lesson["id"])), feedback_count=len(repo.feedback(lesson["id"])))

    @app.route("/lecturer/session/<code>/location", methods=["GET", "POST"])
    @lecturer_only
    def classroom_location(code):
        lesson = lesson_or_404(code)
        if request.method == "POST":
            try:
                location = read_location(request.form)
                radius = float(request.form.get("radius", ""))
                if location is None or not math.isfinite(radius) or not 10 <= radius <= 5000:
                    raise ValueError("Set the campus location and a radius from 10 to 5000 metres.")
                repo.set_location(lesson["id"], location, radius)
                flash("Campus location saved. Distance checks use this reference point and campus radius.", "success")
                return redirect(url_for("detail", code=code))
            except ValueError as error:
                flash(str(error), "error")
        return render_template("page.html", page="location", lesson=lesson)

    def student_url(code):
        base = app.config["PUBLIC_URL"] or request.host_url.rstrip("/")
        if not app.config["PUBLIC_URL"] and request.host.split(":")[0] in ("localhost", "127.0.0.1"):
            base = f"http://{local_address()}:{request.environ.get('SERVER_PORT', '5000')}"
        return base + url_for("join", code=code)

    @app.get("/lecturer/session/<code>/qr.png")
    @lecturer_only
    def session_qr(code):
        lesson = lesson_or_404(code)
        if not lesson["is_open"]:
            return render_template("page.html", page="error",
                message="This lecture has ended. Its attendance QR code is no longer active."), 410
        output = io.BytesIO()
        qrcode.make(student_url(code)).save(output, format="PNG")
        return Response(output.getvalue(), mimetype="image/png", headers={"Cache-Control": "no-store"})

    @app.route("/join/<code>/feedback", methods=["GET", "POST"])
    def feedback(code):
        lesson = lesson_or_404(code.upper())
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            kind = request.form.get("kind", "")
            message = request.form.get("message", "").strip()
            if len(name) > 100 or any(ord(char) < 32 for char in name):
                flash("Use a name of up to 100 characters, or leave it blank.", "error")
            elif kind not in ("comment", "suggestion"):
                flash("Choose comment or suggestion.", "error")
            elif not message or len(message) > 2000 or any(
                    ord(char) < 32 and char not in "\n\r\t" for char in message):
                flash("Enter a message of 1 to 2000 characters.", "error")
            else:
                if not repo.add_feedback(lesson["id"], name, kind, message):
                    abort(404)
                flash("Your message has been saved for your lecturer.", "success")
                return redirect(url_for("feedback", code=lesson["code"]))
        return render_template("page.html", page="feedback", lesson=lesson)

    @app.post("/lecturer/session/<code>/close")
    @lecturer_only
    def close(code):
        repo.close(lesson_or_404(code)["id"])
        flash("Session closed. Attendance is saved.", "success")
        return redirect(url_for("detail", code=code))

    @app.get('/service-worker.js')
    def service_worker():
        response = app.send_static_file('service-worker.js')
        response.headers['Cache-Control'] = 'no-cache'
        return response

    @app.get('/offline-feedback')
    def offline_feedback():
        return app.send_static_file('offline-feedback.html')

    @app.get('/join/<code>/feedback-token')
    def feedback_token(code):
        lesson_or_404(code.upper())
        return jsonify(csrf=session['csrf']), 200, {'Cache-Control': 'no-store'}

    @app.post('/join/<code>/feedback-sync')
    def feedback_sync(code):
        lesson = lesson_or_404(code.upper())
        name = request.form.get('name', '').strip()
        message = request.form.get('message', '').strip()
        kind = request.form.get('kind', '')
        nonce = request.form.get('request_id', '')
        if (len(name) > 100 or any(ord(c) < 32 for c in name) or not message or len(message) > 2000
                or any(ord(c) < 32 and c not in '\n\r\t' for c in message)
                or kind not in ('comment', 'suggestion') or not re.fullmatch(r'[a-f0-9-]{36}', nonce)):
            return jsonify(error='Check the name, message, and message type before sending.'), 400
        if not repo.add_feedback(lesson['id'], name, kind, message, g.browser_token + ':' + nonce):
            abort(404)
        return jsonify(saved=True)

    @app.get("/lecturer/session/<code>/export")
    @lecturer_only
    def export(code):
        lesson = lesson_or_404(code)
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Session ID", "Class", "Student ID", "Student name", "Check-in date and time (Israel - Asia/Jerusalem)",
                         "Latitude", "Longitude", "Accuracy (m)", "Distance from campus reference (m)",
                         "Location added later (Israel time)", "Location check", "Email", "Email verified (Israel time)"])
        def safe_cell(value):
            return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value
        for record in repo.records(lesson["id"]):
            checked = location_check(lesson, record)
            writer.writerow([lesson["id"], safe_cell(lesson["title"]), safe_cell(record["student_id"]),
                             safe_cell(record["name"]), israel_time(record["checked_in_at"]), record["latitude"],
                             record["longitude"], record["accuracy"], checked["distance_m"],
                             israel_time(record["location_added_at"]) if record["location_added_at"] else "",
                             checked["location_status"], safe_cell(record['email'] or ''),
                             israel_time(record['email_verified_at']) if record['email_verified_at'] else ''])
        return Response("\ufeff" + output.getvalue(), mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="attendance-{code}.csv"'})

    @app.route("/join/<code>", methods=["GET", "POST"])
    def join(code):
        code = code.upper()
        lesson = lesson_or_404(code)
        result = None
        if not lesson["is_open"]:
            return render_template("page.html", page="join", lesson=lesson, result="closed")
        if repo.browser_registered(lesson["id"], g.browser_token):
            return render_template("page.html", page="join", lesson=lesson, result="browser_used",
                can_add_location=repo.browser_missing_location(lesson["id"], g.browser_token))
        if app.config['EMAIL_VERIFICATION_REQUIRED']:
            show_email_checkin = app.extensions['email_checkin_page']
            if request.method == 'POST':
                verification = app.extensions['email_verification']
                challenge_id = session.get('email_challenge', '')
                challenge = verification.current(challenge_id, lesson['id'], g.browser_token)
                if not challenge or not challenge['verified']:
                    flash('Confirm your email code before recording attendance.', 'error')
                    return show_email_checkin(lesson)
                try:
                    location = read_location(request.form)
                    if location is None:
                        raise ValueError('Location sharing is required. Share your location before confirming attendance.')
                except ValueError as error:
                    flash(str(error), 'error')
                    return show_email_checkin(lesson, reset_location=True)
                result = verification.check_in(code, challenge_id, g.browser_token, location)
                if result == 'unverified':
                    flash('Email verification expired. Request and confirm a new code.', 'error')
                    return show_email_checkin(lesson)
                lesson = lesson_or_404(code)
                return render_template('page.html', page='join', lesson=lesson, result=result)
            return show_email_checkin(lesson)
        if request.method == "POST":
            try:
                location = read_location(request.form)
                if location is None:
                    raise ValueError("Location sharing is required. Allow location access and wait for Location ready before confirming attendance.")
            except ValueError as error:
                flash(str(error), "error")
                return render_template("page.html", page="join", lesson=lesson, result=None, reset_location=True)
            student_id = request.form.get("student_id", "").strip()
            name = request.form.get("name", "").strip()
            if not re.fullmatch(r"[\w.-]{1,40}", student_id):
                flash("Enter a student ID or identifier of 1 to 40 letters, digits, dots, hyphens, or underscores.", "error")
            elif not name or len(name) > 100 or any(ord(char) < 32 for char in name):
                flash("Enter your full name (up to 100 characters).", "error")
            else:
                result = repo.check_in(code, student_id, name, g.browser_token, location)
                lesson = lesson_or_404(code)
        return render_template("page.html", page="join", lesson=lesson, result=result,
            can_add_location=lesson["is_open"] and repo.browser_missing_location(lesson["id"], g.browser_token))

    @app.post("/join/<code>/location")
    def add_attendance_location(code):
        lesson = lesson_or_404(code.upper())
        try:
            location = read_location(request.form)
            if location is None:
                raise ValueError("Wait for Location ready before saving your location.")
            if not repo.attach_location(lesson["id"], g.browser_token, location):
                raise ValueError("No attendance without location is available for this browser in an open lecture.")
            flash("Location saved to your attendance. The lecturer will see that it was added after check-in.", "success")
        except ValueError as error:
            flash(str(error), "error")
        return redirect(url_for("join", code=lesson["code"]))

    register_quizzes(app, repo, lecturer_only, lesson_or_404, student_url)
    register_lesson_summaries(app)
    register_teaching_ai(app, repo, lecturer_only, lesson_or_404)
    register_email_verification(app, repo, lesson_or_404, lecturer_only)
    return app


def main():
    parser = argparse.ArgumentParser(description="Run the classroom teaching app.")
    parser.add_argument("--open-browser", action="store_true", help="Start a local demo and open the lecturer sign-in page.")
    args = parser.parse_args()
    app = create_app()
    if args.open_browser:
        # Let the OS reserve a free port before handing the URL to the browser.
        with make_server("127.0.0.1", 0, app, threaded=True) as server:
            app.config["PUBLIC_URL"] = f"http://127.0.0.1:{server.port}"
            url = f"{app.config['PUBLIC_URL']}/lecturer"
            print(f"Lecturer dashboard: {url}", flush=True)
            print(f"Lecturer password: {app.config['LECTURER_PASSWORD']}", flush=True)
            print("Keep this window open while using the app. Press Ctrl+C to stop.", flush=True)
            try:
                webbrowser.open(url)
            except webbrowser.Error:
                print("Open the dashboard address above in your browser.", flush=True)
            server.serve_forever()
        return

    port = int(os.environ.get("PORT", "5000"))
    print(f"Lecturer dashboard: http://127.0.0.1:{port}/lecturer", flush=True)
    print(f"Lecturer password: {app.config['LECTURER_PASSWORD']}", flush=True)
    print(f"Phones on the same Wi-Fi: http://{local_address()}:{port}", flush=True)
    app.run(host="0.0.0.0", port=port, debug=False)


if __name__ == "__main__":
    main()
