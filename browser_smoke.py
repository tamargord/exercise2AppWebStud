"""Optional end-to-end test. Requires Playwright and installed Microsoft Edge."""

import os
from pathlib import Path
import tempfile
import threading

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

from exer2WebAppStud import create_app


def main():
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY="browser-test-only",
            LECTURER_PASSWORD="browser-test-password", DATABASE=str(Path(directory) / "test.sqlite3")))
        server = make_server("127.0.0.1", 0, app, threaded=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f"http://127.0.0.1:{server.server_port}"
        screenshots = Path(os.environ.get("TEMP", directory)) / "exer2-preview"
        screenshots.mkdir(exist_ok=True)
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="msedge", headless=True)
                javascript_errors = []
                lecturer = browser.new_page(viewport={"width": 1440, "height": 1000})
                lecturer.on("pageerror", lambda error: javascript_errors.append(str(error)))
                lecturer.goto(base + "/lecturer")
                lecturer.get_by_label("Lecturer password").fill("browser-test-password")
                lecturer.get_by_role("button", name="Open dashboard").click()
                lecturer.get_by_label("Class name").fill("Introduction to Software Engineering")
                lecturer.get_by_role("button", name="Start session").click()
                code = lecturer.locator(".join-code").inner_text()
                lecturer.get_by_role("link", name="Set campus location").click()
                lecturer.get_by_label("Campus latitude").fill("32.0")
                lecturer.get_by_label("Campus longitude").fill("34.0")
                lecturer.get_by_label("Reference accuracy").fill("5")
                lecturer.get_by_role("button", name="Save campus location").click()
                lecturer.get_by_role("link", name="Set campus location").click()
                lecturer.evaluate("() => { navigator.geolocation.getCurrentPosition = (ok, fail) => fail({code: 1}); }")
                lecturer.get_by_role("button", name="Use my current location").click()
                expect(lecturer.get_by_label("Campus latitude")).to_have_value("32.0", timeout=1500)
                expect(lecturer.get_by_label("Campus longitude")).to_have_value("34.0", timeout=1500)
                lecturer.get_by_role("button", name="Save campus location").click()
                denied = browser.new_page()
                denied.on("pageerror", lambda error: javascript_errors.append(str(error)))
                denied.add_init_script("navigator.geolocation.getCurrentPosition = (ok, fail) => fail({code: 1});")
                denied.goto(base + "/join/" + code)
                expect(denied.get_by_role("button", name="Confirm attendance")).to_be_disabled()
                denied.get_by_role("button", name="Share my current location").click()
                expect(denied.get_by_role("status")).to_contain_text("Permission denied")
                expect(denied.get_by_role("button", name="Confirm attendance")).to_be_disabled()
                expect(denied.get_by_role("button", name="Continue without location")).to_have_count(0)
                denied.close()
                student = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                    geolocation={"latitude": 32.0, "longitude": 34.0, "accuracy": 15}, permissions=["geolocation"])
                student.on("pageerror", lambda error: javascript_errors.append(str(error)))
                student.add_init_script("""(() => {
                    const original = navigator.geolocation.getCurrentPosition.bind(navigator.geolocation);
                    navigator.geolocation.getCurrentPosition = (success, failure, options) =>
                        original(position => setTimeout(() => success(position), 750), failure, options);
                })();""")
                student.goto(base)
                expect(student.get_by_label("Full name")).to_be_visible()
                for width in [320, 390]:
                    student.set_viewport_size({"width": width, "height": 844})
                    assert student.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Phone page overflows"
                student.screenshot(path=str(screenshots / "student-check-in.png"), full_page=True)
                student.get_by_label("Student ID or chosen identifier").fill("001234567")
                student.get_by_label("Full name").fill("Dana Cohen")
                expect(student.get_by_role("button", name="Confirm attendance")).to_be_disabled()
                student.get_by_role("button", name="Share my current location").click()
                expect(student.get_by_role("button", name="Confirm attendance")).to_be_disabled()
                expect(student.get_by_role("status")).to_contain_text("Location ready")
                student.get_by_role("button", name="Confirm attendance").click()
                expect(student.get_by_role("heading", name="You're checked in.")).to_be_visible()
                student.goto(base + "/join/" + code)
                expect(student.get_by_role("heading", name="Already checked in.")).to_be_visible()
                lecturer.get_by_role("link", name="Refresh", exact=True).click()
                expect(lecturer.get_by_role("cell", name="Dana Cohen")).to_be_visible()
                expect(lecturer.get_by_role("cell", name="Within campus radius")).to_be_visible()
                lecturer.screenshot(path=str(screenshots / "lecturer-dashboard.png"), full_page=True)
                lecturer.goto(base + "/lecturer")
                lecturer.screenshot(path=str(screenshots / "class-overview.png"), full_page=True)
                for width in [320, 390]:
                    lecturer.set_viewport_size({"width": width, "height": 844})
                    assert lecturer.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Lecturer dashboard overflows"
                lecturer.screenshot(path=str(screenshots / "lecturer-mobile.png"), full_page=True)
                lecturer.set_viewport_size({"width": 1440, "height": 1000})
                lecturer.goto(base + "/lecturer/session/" + code)
                with lecturer.expect_download() as download:
                    lecturer.get_by_role("link", name="Download CSV").click()
                assert download.value.suggested_filename == f"attendance-{code}.csv"
                lecturer.get_by_role("button", name="Close session").click()
                student.goto(base + "/join/" + code)
                expect(student.get_by_role("heading", name="This session is closed.")).to_be_visible()
                lecturer.get_by_role("link", name="Edit class", exact=True).click()
                lecturer.get_by_label("Class name").fill("Updated class")
                lecturer.get_by_role("button", name="Save class name").click()
                expect(lecturer.get_by_role("heading", name="Updated class", exact=True)).to_be_visible()
                expect(lecturer.get_by_role("cell", name="Dana Cohen")).to_be_visible()
                lecturer.get_by_role("link", name="Delete class", exact=True).click()
                lecturer.get_by_role("checkbox").check()
                lecturer.get_by_role("button", name="Permanently delete class").click()
                expect(lecturer.get_by_role("heading", name="Ready for class.")).to_be_visible()
                expect(lecturer.get_by_text("Updated class", exact=True)).to_have_count(0)
                assert student.goto(base + "/join/" + code).status == 404
                assert not javascript_errors, javascript_errors
                browser.close()
            print("Browser workflow passed: lecturer login, create, mobile join, duplicate, table, CSV, closure.")
            print(f"Screenshots: {screenshots}")
        finally:
            server.shutdown()
            worker.join()
            server.server_close()


if __name__ == "__main__":
    main()
