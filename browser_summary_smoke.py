"""Check the public summary library and mobile layout using isolated app data."""
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

from exer2WebAppStud import create_app


def main():
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY='summary-browser', LECTURER_PASSWORD='password',
                              DATABASE=str(Path(directory) / 'test.sqlite3')))
        server = make_server('127.0.0.1', 0, app, threaded=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        screenshots = Path(__file__).parent / 'instance'
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel='msedge', headless=True)
                page = browser.new_page(viewport={'width': 1365, 'height': 950})
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base + '/', wait_until='domcontentloaded')
                page.get_by_role('link', name='Browse lesson summaries').click()
                expect(page.get_by_role('heading', name='Lesson summaries.')).to_be_visible()
                page.get_by_role('link', name='Read lesson summary').click()
                expect(page.get_by_role('heading', name='The four core concepts of OOP')).to_be_visible()
                expect(page.locator('iframe')).to_have_attribute('src', 'https://www.youtube-nocookie.com/embed/pTB0EiLXUC8')
                expect(page.get_by_role('link', name='Watch the recap at 6:24')).to_have_attribute('href', 'https://www.youtube.com/watch?v=pTB0EiLXUC8&t=384s')
                page.screenshot(path=str(screenshots / 'lesson-summary-desktop.png'), full_page=True)
                for width in (320, 390):
                    page.set_viewport_size({'width': width, 'height': 844})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
                    expect(page.get_by_role('link', name='Watch on YouTube')).to_be_visible()
                page.locator('details').first.locator('summary').click()
                expect(page.locator('details').first.locator('p')).to_be_visible()
                page.screenshot(path=str(screenshots / 'lesson-summary-mobile.png'), full_page=True)
                page.get_by_role('link', name='All lesson summaries').click()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.goto(base + '/lecturer/login')
                page.get_by_label('Lecturer password').fill('password')
                page.get_by_role('button', name='Open dashboard').click()
                page.locator('.sidebar').get_by_role('link', name='Lesson summaries').click()
                expect(page.get_by_role('heading', name='Lesson summaries.')).to_be_visible()
                assert not errors, errors
                browser.close()
            print('Summary browser check passed: navigation, video source, timestamps, revision answers, 320px and 390px layouts.')
        finally:
            server.shutdown()
            worker.join()
            server.server_close()


if __name__ == '__main__':
    main()
