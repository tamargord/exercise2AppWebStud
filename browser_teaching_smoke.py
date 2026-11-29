"""Exercise composed teaching workflows and real offline browser recovery."""
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from exer2WebAppStud import create_app


def main():
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY='browser', LECTURER_PASSWORD='password',
                              OPENAI_API_KEY='', OPENAI_MODEL='', DATABASE=str(Path(directory) / 'demo.db')))
        repo = app.extensions['attendance']
        code = repo.create_session('Software Engineering')
        lesson = repo.find_session(code)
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
                teacher = browser.new_page(viewport={'width': 1365, 'height': 1000})
                context = browser.new_context(viewport={'width': 390, 'height': 844},
                    permissions=['geolocation'], geolocation={'latitude': 32, 'longitude': 34})
                student = context.new_page()
                for page in (teacher, student):
                    page.on('pageerror', lambda error: errors.append(str(error)))
                teacher.goto(base + '/lecturer/login')
                teacher.get_by_label('Lecturer password').fill('password')
                teacher.get_by_role('button', name='Open dashboard').click()
                student.goto(base + '/join/' + code)
                student.get_by_label('Student ID or chosen identifier').fill('demo-student')
                student.get_by_label('Full name').fill('Demo Student')
                student.get_by_role('button', name='Share my current location').click()
                student.get_by_role('button', name='Confirm attendance').click()
                expect(student.get_by_text("You're checked in.", exact=True)).to_be_visible()

                teacher.goto(base + f'/lecturer/session/{code}/quizzes')
                teacher.get_by_label('Poll question').fill('Which concept needs revision?')
                teacher.get_by_label('Choices (one per line, 2 to 6)').fill('Encapsulation\nInheritance')
                teacher.get_by_role('button', name='Start my poll').click()
                quiz_id = app.extensions['quizzes'].listing(lesson['id'])[0]['id']
                student.goto(base + f'/join/{code}/quizzes/{quiz_id}')
                student.get_by_label('Inheritance', exact=True).check()
                student.get_by_role('button', name='Submit my answers').click()
                expect(teacher.get_by_text('1 response(s)', exact=True)).to_be_visible(timeout=12000)
                teacher.get_by_role('button', name='Close quiz & reveal answers').click()
                expect(student.get_by_text('Poll response recorded. This poll is ungraded.')).to_be_visible(timeout=12000)

                teacher.goto(base + '/teaching/' + code)
                teacher.get_by_label('Recording title').fill('Recorded encapsulation lesson')
                teacher.get_by_label('Recording transcript').fill('00:10 Encapsulation groups state and behavior. 00:30 Hide internal details.')
                teacher.get_by_role('button', name='Prepare summary').click()
                expect(teacher.get_by_label('Prepared prompt')).to_contain_text('Encapsulation')
                # A labeled fixture verifies import/publishing, not live LLM quality.
                teacher.get_by_label('Summary or review').fill('BROWSER TEST FIXTURE: encapsulation groups state and behavior.')
                teacher.get_by_label('Share this reviewed summary').check()
                teacher.get_by_role('button', name='Save result').click()
                student.goto(teacher.url)
                expect(student.get_by_text('BROWSER TEST FIXTURE:', exact=False)).to_be_visible()
                expect(student.get_by_label('Prepared prompt')).to_have_count(0)

                teacher.goto(base + '/teaching/' + code)
                teacher.get_by_label('Assignment title').fill('Counter class')
                teacher.get_by_label('Instructions and review rubric').fill('Encapsulation, correctness, zero and negative inputs, tests.')
                teacher.get_by_role('button', name='Create assignment').click()
                student.goto(base + '/teaching/' + code)
                student.get_by_label('Your homework text or code').fill('class Counter: pass')
                student.get_by_role('button', name='Prepare my homework review').click()
                expect(student.get_by_label('Prepared prompt')).to_contain_text('No peer work available.')
                student.get_by_label('Summary or review').fill('BROWSER TEST FIXTURE: add behavior and boundary tests.')
                student.get_by_role('button', name='Save result').click()
                for width in (320, 390):
                    student.set_viewport_size({'width': width, 'height': 844})
                    assert student.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('AI task', width)
                student.screenshot(path=str(screenshots / 'teaching-homework-mobile.png'), full_page=True)
                teacher.goto(student.url)
                expect(teacher.locator('.ai-output')).to_contain_text('BROWSER TEST FIXTURE: add behavior')
                teacher.screenshot(path=str(screenshots / 'teaching-review-desktop.png'), full_page=True)

                student.goto(base + '/offline-feedback?code=' + code)
                expect(student.locator('#offline-ready')).to_contain_text('Offline composer ready')
                student.wait_for_function('navigator.serviceWorker.controller !== null')
                context.set_offline(True)
                student.reload()
                expect(student.get_by_role('heading', name='Feedback, even offline.')).to_be_visible()
                student.get_by_label('Your message').fill('Explain composition next lesson.')
                student.get_by_role('button', name='Save draft on this browser').click()
                expect(student.locator('#draft-status')).to_contain_text('It has not been sent')
                student.reload()
                expect(student.locator('#drafts')).to_contain_text('Explain composition')
                student.get_by_role('button', name='Send saved drafts').click()
                expect(student.locator('#draft-status')).to_contain_text('Remaining drafts kept')
                for width in (320, 390):
                    student.set_viewport_size({'width': width, 'height': 844})
                    assert student.evaluate('document.documentElement.scrollWidth <= innerWidth'), ('Offline composer', width)
                student.screenshot(path=str(screenshots / 'teaching-offline-mobile.png'), full_page=True)
                context.set_offline(False)
                student.get_by_role('button', name='Send saved drafts').click()
                expect(student.locator('#draft-status')).to_have_text('1 draft(s) sent to your lecturer.')
                self_records = repo.feedback(lesson['id'])
                assert len(self_records) == 1 and self_records[0]['message'] == 'Explain composition next lesson.'
                assert not errors, errors
                browser.close()
            print('Teaching browser checks passed: custom poll, summary import/publish, private review, mobile widths, offline reload/save/retry/send. AI results used labeled fixtures, not a live service.')
        finally:
            server.shutdown()
            worker.join()
            server.server_close()


if __name__ == '__main__':
    main()
