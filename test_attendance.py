"""Behavior tests using isolated temporary databases, never real attendance."""

import csv
import io
from pathlib import Path
import tempfile
import sqlite3
import unittest
from unittest.mock import patch
import qrcode
from concurrent.futures import ThreadPoolExecutor

from exer2WebAppStud import AttendanceRepository, create_app, israel_time, location_check


class AttendanceTests(unittest.TestCase):
    def test_creating_class_rejects_control_characters(self):
        self.login()
        before = len(self.repo.sessions())
        for title in ("Class\x00name", "Class\nname"):
            self.post("/lecturer", title=title)
        self.assertEqual(len(self.repo.sessions()), before)

    def test_invalid_gps_is_cleared_from_retry_form(self):
        response = self.post(self.join, student_id="123", name="Dana",
                             latitude="nan", longitude="34", accuracy="10")
        self.assertIn(b"Location is invalid", response.data)
        self.assertNotIn(b'name="latitude" value="nan"', response.data)
        self.assertIn(b'name="name" autocomplete="name"', response.data)

    def test_stale_feedback_form_after_class_deletion(self):
        original = self.repo.add_feedback
        lesson_id = self.repo.find_session(self.code)["id"]
        def delete_then_submit(*args):
            self.repo.delete_session(lesson_id)
            return original(*args)
        with patch.object(self.repo, "add_feedback", side_effect=delete_then_submit):
            response = self.post(self.join + "/feedback", kind="comment", message="Hello")
        self.assertEqual(response.status_code, 404)

    def test_registered_browser_cannot_get_new_form_by_posting_missing_gps(self):
        self.post(self.join, student_id="123", name="Dana")
        response = self.post(self.join, with_location=False, student_id="456", name="Friend")
        self.assertIn(b"Already checked in.", response.data)
        self.assertNotIn(b'id="student_id"', response.data)

    def test_edit_class_permissions_validation_and_preserved_records(self):
        path = self.detail + "/edit"
        self.assertEqual(self.client.get(path).status_code, 302)
        self.post(path, title="Unauthorized change")
        self.assertEqual(self.repo.find_session(self.code)["title"], "Software Engineering")
        self.post(self.join, student_id="123", name="Dana")
        lesson = self.repo.find_session(self.code)
        self.repo.add_feedback(lesson["id"], "Dana", "comment", "Keep this")
        self.repo.close(lesson["id"])
        self.login()
        self.assertEqual(self.client.post(path, data={"title": "No CSRF"}).status_code, 400)
        for title in (" ", "x" * 121, "Invalid\nname"):
            self.post(path, title=title)
            self.assertEqual(self.repo.find_session(self.code)["title"], "Software Engineering")
        response = self.post(path, title="Updated class")
        self.assertIn(b"Class name updated", response.data)
        saved = create_app(self.config).extensions["attendance"]
        self.assertEqual(saved.find_session(self.code)["title"], "Updated class")
        self.assertFalse(saved.find_session(self.code)["is_open"])
        self.assertEqual(len(saved.records(lesson["id"])), 1)
        self.assertEqual(len(saved.feedback(lesson["id"])), 1)

    def test_delete_class_confirmation_authorization_and_related_records(self):
        path = self.detail + "/delete"
        lesson = self.repo.find_session(self.code)
        another = self.repo.create_session("Keep this class")
        self.repo.check_in(self.code, "123", "Dana")
        self.repo.add_feedback(lesson["id"], "Dana", "comment", "Feedback")
        self.assertEqual(self.client.get(path).status_code, 302)
        self.post(path, confirm_delete="yes")
        self.assertIsNotNone(self.repo.find_session(self.code))
        self.login()
        self.assertIn(b"1 attendance record(s)", self.client.get(path).data)
        self.assertIsNotNone(self.repo.find_session(self.code))  # Confirmation GET only reads.
        self.assertEqual(self.client.post(path, data={"confirm_delete": "yes"}).status_code, 400)
        self.post(path)
        self.assertIsNotNone(self.repo.find_session(self.code))
        self.post(path, confirm_delete="yes")
        self.assertIsNone(self.repo.find_session(self.code))
        self.assertEqual(self.repo.records(lesson["id"]), [])
        self.assertEqual(self.repo.feedback(lesson["id"]), [])
        self.assertIsNotNone(self.repo.find_session(another))
        for url in (self.join, self.detail, path, self.detail + "/export", self.detail + "/edit"):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_israel_date_time_winter_summer_and_midnight(self):
        self.assertEqual(israel_time("2026-11-03T20:04:12+00:00"), "03/11/2026 22:04:12")
        self.assertEqual(israel_time("2026-07-03T20:04:12+00:00"), "03/07/2026 23:04:12")
        self.assertEqual(israel_time("2026-11-03T23:04:12+00:00"), "04/11/2026 01:04:12")

    def test_location_distance_accuracy_and_missing(self):
        lesson = dict(latitude=32.0, longitude=34.0, accuracy=10, radius_m=100)
        record = dict(latitude=32.0, longitude=34.0, accuracy=20)
        self.assertEqual(location_check(lesson, record)["location_status"], "Within campus radius")
        record["latitude"] = 32.01
        checked = location_check(lesson, record)
        self.assertEqual(checked["location_status"], "Outside campus radius")
        self.assertGreater(checked["distance_m"], 1000)
        record["accuracy"] = 2000
        self.assertEqual(location_check(lesson, record)["location_status"], "Outside campus radius")
        lesson["radius_m"] = 1000
        record["latitude"] = 32.005
        self.assertEqual(location_check(lesson, record)["location_status"], "Within campus radius")
        record["latitude"] = None
        self.assertEqual(location_check(lesson, record)["location_status"], "Not shared")

    def test_location_settings_privacy_persistence_and_csv(self):
        path = self.detail + "/location"
        self.post(path, latitude="32", longitude="34", accuracy="5", radius="100")
        self.assertIsNone(self.repo.find_session(self.code)["latitude"])
        self.login()
        self.post(path, latitude="32", longitude="34", accuracy="5", radius="100")
        self.assertEqual(self.repo.find_session(self.code)["latitude"], 32)
        self.post("/lecturer/logout")
        self.post(self.join, student_id="123", name="Dana", latitude="33", longitude="35", accuracy="15")
        self.assertNotIn(b"33.00000", self.client.get(self.join).data)
        restarted = create_app(self.config).extensions["attendance"]
        row = restarted.records(restarted.find_session(self.code)["id"])[0]
        self.assertEqual(row["latitude"], 33)
        self.login()
        self.assertIn(b"Outside campus radius", self.client.get(self.detail).data)
        rows = list(csv.reader(io.StringIO(self.client.get(self.detail + "/export").data.decode("utf-8-sig"))))
        self.assertEqual(rows[1][5:8], ["33.0", "35.0", "15.0"])
        self.assertEqual(rows[1][rows[0].index("Location check")], "Outside campus radius")

    def test_invalid_location_and_no_permission(self):
        for values in [("nan", "34", "5"), ("91", "34", "5"), ("32", "181", "5"),
                       ("32", "34", "-1"), ("32", "", "5")]:
            response = self.post(self.join, student_id="123", name="Dana",
                latitude=values[0], longitude=values[1], accuracy=values[2])
            self.assertIn(b"Location is invalid", response.data)
        self.assertEqual(self.repo.records(self.repo.find_session(self.code)["id"]), [])
        response = self.post(self.join, with_location=False, student_id="123", name="Dana")
        self.assertIn(b"Location sharing is required", response.data)
        self.assertEqual(self.repo.records(self.repo.find_session(self.code)["id"]), [])

    def test_location_request_cannot_silently_save_without_coordinates(self):
        for state in ("", "requested", "failed", "ready", "skip"):
            response = self.post(self.join, with_location=False, student_id="123", name="Dana", location_state=state)
            self.assertIn(b"Location sharing is required", response.data)
        self.assertEqual(self.repo.records(self.repo.find_session(self.code)["id"]), [])
        self.post(self.join, student_id="123", name="Dana", location_state="ready")
        self.assertEqual(len(self.repo.records(self.repo.find_session(self.code)["id"])), 1)

    def test_add_missing_location_only_for_own_browser_once(self):
        self.post(self.join, student_id="123", name="Dana")
        # Historical check-ins made before location became mandatory remain editable.
        with self.repo.connect() as db:
            db.execute('UPDATE attendance SET latitude=NULL, longitude=NULL, accuracy=NULL')
        self.assertIn(b"Add location to your attendance", self.client.get(self.join).data)
        response = self.post(self.join + "/location", latitude="32", longitude="34", accuracy="20")
        self.assertIn(b"Location saved to your attendance", response.data)
        row = self.repo.records(self.repo.find_session(self.code)["id"])[0]
        self.assertEqual(row["latitude"], 32)
        self.assertIsNotNone(row["location_added_at"])
        self.post(self.join + "/location", latitude="33", longitude="35", accuracy="20")
        self.assertEqual(self.repo.records(row["session_id"])[0]["latitude"], 32)
        self.client = self.app.test_client()
        self.post(self.join + "/location", latitude="34", longitude="36", accuracy="20")
        self.assertEqual(self.repo.records(row["session_id"])[0]["latitude"], 32)

    def test_location_preserved_after_name_validation_error(self):
        response = self.post(self.join, student_id="123", name="", location_state="ready",
                             latitude="32", longitude="34", accuracy="20")
        self.assertIn(b'name="latitude" value="32"', response.data)
        self.assertIn(b'name="location_state" value="ready"', response.data)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY="test-only", LECTURER_PASSWORD="test-password",
                           DATABASE=str(Path(self.temp.name) / "attendance.sqlite3"))
        self.app = create_app(self.config)
        self.client = self.app.test_client()
        self.repo = self.app.extensions["attendance"]
        self.code = self.repo.create_session("Software Engineering")
        self.join = f"/join/{self.code}"
        self.detail = f"/lecturer/session/{self.code}"

    def post(self, path, with_location=True, **fields):
        # Normal student submissions include simulated GPS; negative tests opt out.
        if with_location and path.startswith('/join/') and path.count('/') == 2 and 'latitude' not in fields:
            fields.update(latitude='32', longitude='34', accuracy='10')
        self.client.get("/")
        with self.client.session_transaction() as cookie:
            fields["csrf"] = cookie["csrf"]
        return self.client.post(path, data=fields, follow_redirects=True)

    def login(self):
        return self.post("/lecturer/login", password="test-password")

    def test_check_in_duplicate_and_persistence(self):
        response = self.post(self.join, student_id="00123", name="Dana Student")
        self.assertIn(b"You're checked in.", response.data)
        response = self.post(self.join, student_id="00123", name="Changed name")
        self.assertIn(b"Already checked in.", response.data)
        restarted = create_app(self.config).extensions["attendance"]
        records = restarted.records(restarted.find_session(self.code)["id"])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["name"], "Dana Student")
        self.assertEqual(records[0]["student_id"], "00123")
        self.assertTrue(records[0]["checked_in_at"].endswith("+00:00"))

    def test_general_qr_opens_name_form_or_lecture_choice(self):
        response = self.client.get("/", follow_redirects=True)
        self.assertIn(b'for="name">Full name', response.data)
        self.assertNotIn(b'for="code"', response.data)
        other = self.repo.create_session("Second lecture")
        response = self.client.get("/")
        self.assertIn(self.join.encode(), response.data)
        self.assertIn(f"/join/{other}".encode(), response.data)
        for lesson in self.repo.sessions():
            self.repo.close(lesson["id"])
        response = self.client.get("/")
        self.assertIn(b"No lecture is open", response.data)
        self.assertNotIn(b'Mark attendance</span>', response.data)

    def test_validation(self):
        for student_id, name in [("", "Dana"), ("has space", "Dana"), ("123", " "),
                                 ("1" * 41, "Dana"), ("123", "a" * 101)]:
            response = self.post(self.join, student_id=student_id, name=name)
            self.assertIn(b'role="alert"', response.data)
        self.assertEqual(self.repo.records(self.repo.find_session(self.code)["id"]), [])

    def test_lecturer_permissions_and_logout(self):
        for path in ["/lecturer", self.detail, self.detail + "/export"]:
            self.assertEqual(self.client.get(path).status_code, 302)
        self.post(self.detail + "/close")
        self.assertTrue(self.repo.find_session(self.code)["is_open"])
        self.assertIn(b"Incorrect lecturer password", self.post("/lecturer/login", password="wrong").data)
        self.login()
        self.assertEqual(self.client.get(self.detail).status_code, 200)
        self.post("/lecturer/logout")
        self.assertEqual(self.client.get(self.detail + "/export").status_code, 302)

    def test_session_creation_and_closure(self):
        self.login()
        self.post("/lecturer", title="New lecture")
        self.assertEqual(len(self.repo.sessions()), 2)
        self.post("/lecturer", title=" ")
        self.assertEqual(len(self.repo.sessions()), 2)
        self.post(self.detail + "/close")
        self.assertIn(b"This session is closed", self.post(self.join, student_id="123", name="Dana").data)
        self.assertEqual(self.repo.records(self.repo.find_session(self.code)["id"]), [])

    def test_csv_unicode_formula_and_escaping(self):
        self.post(self.join, student_id="123", name="=SUM(1,2)")
        self.client.delete_cookie("attendance_browser")  # A different student's browser.
        self.post(self.join, student_id="456", name="דנה כהן")
        self.login()
        response = self.client.get(self.detail + "/export")
        rows = list(csv.reader(io.StringIO(response.data.decode("utf-8-sig"))))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertEqual(rows[1][3], "'=SUM(1,2)")
        self.assertEqual(rows[2][3], "דנה כהן")
        self.assertIn("Israel", rows[0][4])
        stored = self.repo.records(self.repo.find_session(self.code)["id"])[0]["checked_in_at"]
        self.assertEqual(rows[1][4], israel_time(stored))

    def test_invalid_code_and_csrf(self):
        self.assertEqual(self.client.get("/join/NOSUCH").status_code, 404)
        self.assertIn(b"Session not found", self.post("/", code="NOSUCH").data)
        self.assertEqual(self.client.post(self.join, data={"student_id": "123", "name": "Dana"}).status_code, 400)
        response = self.post("/", code=self.code.lower())
        self.assertIn(b"Confirm attendance", response.data)

    def test_separate_sessions_and_simultaneous_duplicates(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.repo.check_in(self.code, "123", "Dana"), range(6)))
        self.assertEqual(results.count("recorded"), 1)
        self.assertEqual(results.count("duplicate"), 5)
        another = self.repo.create_session("Next lecture")
        self.assertEqual(self.repo.check_in(another, "123", "Dana"), "recorded")

    def test_student_page_escapes_html(self):
        code = self.repo.create_session("<script>alert(1)</script>")
        response = self.client.get(f"/join/{code}")
        self.assertNotIn(b"<script>", response.data)
        self.assertIn(b"&lt;script&gt;", response.data)

    def test_feedback_saved_after_closure_and_private(self):
        lesson = self.repo.find_session(self.code)
        self.repo.close(lesson["id"])
        path = self.join + "/feedback"
        response = self.post(path, name="", kind="suggestion", message="<script>More examples</script>")
        self.assertIn(b"Your message has been saved", response.data)
        self.assertNotIn(b"More examples", self.client.get(path).data)
        self.assertEqual(self.client.get(self.detail).status_code, 302)
        restarted = create_app(self.config).extensions["attendance"]
        self.assertEqual(len(restarted.feedback(lesson["id"])), 1)
        other = self.repo.create_session("Another class")
        self.assertEqual(self.repo.feedback(self.repo.find_session(other)["id"]), [])
        self.login()
        response = self.client.get(self.detail)
        self.assertIn(b"Anonymous", response.data)
        self.assertIn(b"&lt;script&gt;More examples&lt;/script&gt;", response.data)
        self.assertIn(b'http-equiv="refresh" content="10"', response.data)

    def test_feedback_validation_and_csrf(self):
        path = self.join + "/feedback"
        self.assertEqual(self.client.post(path, data={"message": "Hello"}).status_code, 400)
        for fields in [dict(kind="other", message="Hello"), dict(kind="comment", message=" "),
                       dict(kind="comment", message="x" * 2001),
                       dict(kind="comment", message="Hello", name="x" * 101)]:
            self.assertIn(b'role="alert"', self.post(path, **fields).data)
        self.assertEqual(self.repo.feedback(self.repo.find_session(self.code)["id"]), [])
        self.assertEqual(self.client.get('/join/NOSUCH/feedback').status_code, 404)

    def test_lecture_qr_and_saved_link_expire_on_closure(self):
        qr_path = self.detail + "/qr.png"
        self.assertEqual(self.client.get(qr_path).status_code, 302)
        self.login()
        self.app.config["PUBLIC_URL"] = "https://class.example"
        with patch("exer2WebAppStud.qrcode.make", wraps=qrcode.make) as make_qr:
            response = self.client.get(qr_path)
            make_qr.assert_called_once_with("https://class.example" + self.join)
        self.assertEqual(response.mimetype, "image/png")
        self.assertTrue(response.data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn(b'class="session-qr"', self.client.get(self.detail).data)
        self.post(self.detail + "/close")
        self.assertEqual(self.client.get(qr_path).status_code, 410)
        self.assertNotIn(b'class="session-qr"', self.client.get(self.detail).data)
        self.post("/lecturer/logout")
        response = self.post(self.join, student_id="student-42", name="Dana")
        self.assertIn(b"This session is closed", response.data)
        self.assertEqual(self.repo.records(self.repo.find_session(self.code)["id"]), [])

    def test_chosen_identifier_duplicate_per_lecture_and_csv(self):
        for identifier in ["student-42", "-42"]:
            self.client.delete_cookie("attendance_browser")
            self.assertIn(b"You're checked in.", self.post(self.join,
                student_id=identifier, name="Dana").data)
        self.client.delete_cookie("attendance_browser")
        self.assertIn(b"Already checked in.", self.post(self.join,
            student_id="student-42", name="Different name").data)
        another = self.repo.create_session("Next lecture")
        self.assertIn(b"You're checked in.", self.post(f"/join/{another}",
            student_id="student-42", name="Dana").data)
        self.login()
        rows = list(csv.reader(io.StringIO(self.client.get(self.detail + "/export").data.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1][2], "student-42")
        self.assertEqual(rows[2][2], "'-42")

    def test_browser_cannot_register_friend_even_after_logout(self):
        self.post(self.join, student_id="123", name="Dana")
        self.assertNotIn(b'id="name"', self.client.get(self.join).data)
        self.login()
        self.post("/lecturer/logout")
        response = self.post(self.join, student_id="456", name="Friend")
        self.assertIn(b"cannot register another student", response.data)
        self.assertEqual(len(self.repo.records(self.repo.find_session(self.code)["id"])), 1)
        another = self.repo.create_session("Next lecture")
        response = self.post(f"/join/{another}", student_id="123", name="Dana")
        self.assertIn(b"You're checked in.", response.data)
        # A separate browser can still register a different student in the first lecture.
        self.client = self.app.test_client()
        self.assertIn(b"You're checked in.", self.post(self.join,
            student_id="456", name="Friend").data)

    def test_simultaneous_different_ids_same_browser_and_restart(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda number: self.repo.check_in(
                self.code, str(number), "Student", "same-browser"), range(6)))
        self.assertEqual(results.count("recorded"), 1)
        self.assertEqual(results.count("browser_used"), 5)
        restarted = create_app(self.config).extensions["attendance"]
        self.assertTrue(restarted.browser_registered(self.repo.find_session(self.code)["id"], "same-browser"))

    def test_existing_database_upgrade_preserves_attendance(self):
        path = str(Path(self.temp.name) / "old.sqlite3")
        with sqlite3.connect(path) as db:
            db.executescript("""
                CREATE TABLE class_sessions(id INTEGER PRIMARY KEY, title TEXT NOT NULL,
                    code TEXT NOT NULL UNIQUE, is_open INTEGER NOT NULL DEFAULT 1);
                CREATE TABLE attendance(id INTEGER PRIMARY KEY, session_id INTEGER NOT NULL,
                    student_id TEXT NOT NULL, name TEXT NOT NULL, checked_in_at TEXT NOT NULL,
                    UNIQUE(session_id, student_id));
                INSERT INTO class_sessions VALUES(1, 'Previous lecture', 'OLD123', 1);
                INSERT INTO attendance VALUES(1, 1, '123', 'Dana', '2026-11-03T12:00:00+00:00');
            """)
        db.close()
        upgraded = AttendanceRepository(path)
        self.assertEqual(upgraded.records(1)[0]["name"], "Dana")
        self.assertEqual(upgraded.check_in("OLD123", "456", "New student", "browser"), "recorded")
        self.assertEqual(upgraded.check_in("OLD123", "789", "Friend", "browser"), "browser_used")


if __name__ == "__main__":
    unittest.main()
