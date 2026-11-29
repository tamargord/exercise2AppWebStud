"""Production-default check-in flow with a fake mail transport, not real recipients."""
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from exer2WebAppStud import create_app


class CapturedMail:
    available = True

    def __init__(self):
        self.messages = []

    def send(self, email, code, title):
        self.messages.append((email, code, title))


def main():
    with tempfile.TemporaryDirectory() as directory:
        mail = CapturedMail()
        app = create_app(dict(TESTING=True, SECRET_KEY='browser-email-test', LECTURER_PASSWORD='password',
                              MAILER=mail, DATABASE=str(Path(directory) / 'test.db')))
        repo = app.extensions['attendance']
        app.extensions['email_verification'].import_roster([('dana@example.test', '')])
        code = repo.create_session('Email verification demo')
        server = make_server('127.0.0.1', 0, app, threaded=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        screenshots = Path(__file__).parent / 'instance'
        screenshots.mkdir(exist_ok=True)
        errors = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel='msedge', headless=True)
                student = browser.new_page(viewport={'width': 390, 'height': 844},
                    permissions=['geolocation'], geolocation={'latitude': 32, 'longitude': 34})
                student.on('pageerror', lambda error: errors.append(str(error)))
                student.goto(base + '/join/' + code)
                expect(student.get_by_label('Full name')).to_be_visible()
                expect(student.get_by_label('Student ID or chosen identifier')).to_have_count(0)
                for width in (320, 390):
                    student.set_viewport_size({'width': width, 'height': 844})
                    assert student.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                student.screenshot(path=str(screenshots / 'email-request-mobile.png'), full_page=True)
                student.get_by_label('Full name').fill('Dana Student')
                student.get_by_label('Your email from the class list').fill('dana@example.test')
                student.get_by_role('button', name='Email me a verification code').click()
                expect(student).to_have_url(base + '/join/' + code + '#enter-email-code')
                expect(student.get_by_label('Six-digit email code')).to_be_in_viewport()
                assert len(mail.messages) == 1
                otp = mail.messages[0][1]
                wrong = '000000' if otp != '000000' else '111111'
                student.get_by_label('Six-digit email code').fill(wrong)
                student.get_by_role('button', name='Confirm my email').click()
                expect(student.get_by_text('The code is incorrect', exact=False)).to_be_visible()
                assert not repo.records(repo.find_session(code)['id'])
                student.get_by_label('Six-digit email code').fill(otp)
                student.get_by_role('button', name='Confirm my email').click()
                expect(student.get_by_role('heading', name='Email confirmed.')).to_be_visible()
                expect(student.get_by_role('button', name='Confirm attendance')).to_be_disabled()
                student.get_by_role('button', name='Share my current location').click()
                expect(student.get_by_role('button', name='Confirm attendance')).to_be_enabled()
                student.screenshot(path=str(screenshots / 'email-confirmed-mobile.png'), full_page=True)
                student.get_by_role('button', name='Confirm attendance').click()
                expect(student.get_by_role('heading', name="You're checked in.")).to_be_visible()
                row = repo.records(repo.find_session(code)['id'])[0]
                assert row['email'] == 'dana@example.test' and row['email_verified_at']
                student.reload()
                expect(student.get_by_role('heading', name='Already checked in.')).to_be_visible()
                teacher = browser.new_page(viewport={'width': 1365, 'height': 950})
                teacher.goto(base + '/lecturer/login')
                teacher.get_by_label('Lecturer password').fill('password')
                teacher.get_by_role('button', name='Open dashboard').click()
                teacher.get_by_role('link', name='Email verification setup').click()
                expect(teacher.get_by_text('Configured', exact=True)).to_be_visible()
                teacher.goto(base + '/lecturer/session/' + code)
                expect(teacher.get_by_role('cell', name='dana@example.test', exact=False)).to_be_visible()
                student.get_by_role('link', name='Open quiz room').click()
                expect(student.get_by_text('Waiting for your lecturer', exact=False)).to_be_visible()
                assert not errors, errors
                browser.close()
            print('Email browser flow passed: roster form, captured OTP, wrong-code rejection, verified GPS check-in, duplicate prevention, lecturer status and quiz access. No real emails sent.')
        finally:
            server.shutdown()
            worker.join()
            server.server_close()


if __name__ == '__main__':
    main()
