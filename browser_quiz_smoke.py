"""Browser integration check with separate lecturer/student cookies and temporary data."""
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

from exer2WebAppStud import create_app


def main():
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY='quiz-browser', LECTURER_PASSWORD='password',
                              DATABASE=str(Path(directory) / 'test.sqlite3')))
        attendance = app.extensions['attendance']
        code = attendance.create_session('Object Oriented Programming')
        server = make_server('127.0.0.1', 0, app, threaded=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        screenshots = Path(__file__).parent / 'instance'
        errors = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel='msedge', headless=True)
                teacher = browser.new_page(viewport={'width': 1365, 'height': 950})
                context = browser.new_context(viewport={'width': 390, 'height': 844},
                                               geolocation={'latitude': 32, 'longitude': 34},
                                               permissions=['geolocation'])
                student = context.new_page()
                for page in (teacher, student):
                    page.on('pageerror', lambda error: errors.append(str(error)))
                teacher.goto(base + '/lecturer/login')
                teacher.get_by_label('Lecturer password').fill('password')
                teacher.get_by_role('button', name='Open dashboard').click()
                teacher.goto(base + f'/lecturer/session/{code}')
                teacher.get_by_role('link', name='Live polls & OOP quizzes').click()
                student.goto(base + '/join/' + code)
                student.get_by_label('Student ID or chosen identifier').fill('00123')
                student.get_by_label('Full name').fill('Quiz Student')
                student.get_by_role('button', name='Share my current location').click()
                expect(student.get_by_role('button', name='Confirm attendance')).to_be_enabled()
                student.get_by_role('button', name='Confirm attendance').click()
                student.get_by_role('link', name='Open quiz room').click()
                expect(student.get_by_text('Waiting for your lecturer')).to_be_visible()
                teacher.get_by_label('Number of questions').select_option('3')
                teacher.get_by_role('button', name='Start random OOP quiz').click()
                expect(teacher.get_by_text('Students can answer now')).to_be_visible()
                expect(student.get_by_role('link', name='OOP quiz')).to_be_visible(timeout=12000)
                student.get_by_role('link', name='OOP quiz').click()
                expect(student.get_by_role('button', name='Submit my answers')).to_be_visible()
                quiz_id = int(student.url.rsplit('/', 1)[1])
                quiz = app.extensions['quizzes'].find(attendance.find_session(code)['id'], quiz_id)
                for width in (320, 390):
                    student.set_viewport_size({'width': width, 'height': 844})
                    assert student.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                student.screenshot(path=str(screenshots / 'quiz-student-mobile.png'), full_page=True)
                for index, question in enumerate(quiz['questions']):
                    student.locator(f'input[name="answer_{index}"][value="{question["correct"]}"]').check()
                student.get_by_role('button', name='Submit my answers').click()
                expect(student.get_by_role('heading', name='Your answers are saved.')).to_be_visible()
                expect(teacher.get_by_text('1 response(s)', exact=True)).to_be_visible(timeout=12000)
                expect(teacher.get_by_role('cell', name='Quiz Student', exact=True)).to_be_visible()
                teacher.screenshot(path=str(screenshots / 'quiz-lecturer-live.png'), full_page=True)
                teacher.get_by_role('button', name='Close quiz & reveal answers').click()
                expect(student.locator('.quiz-score')).to_have_text('3 / 3', timeout=12000)
                expect(student.get_by_text('Correct answer:', exact=False)).to_have_count(3)
                student.screenshot(path=str(screenshots / 'quiz-student-result.png'), full_page=True)
                assert not errors, errors
                browser.close()
            print('Browser quiz flow passed: attendance, waiting room, random quiz, mobile answer, live totals, score reveal.')
        finally:
            server.shutdown()
            worker.join()
            server.server_close()


if __name__ == '__main__':
    main()
