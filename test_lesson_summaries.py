"""Read-only summary library behavior with isolated app storage."""
import tempfile
import unittest
from pathlib import Path

from exer2WebAppStud import create_app
from lesson_summaries import LESSON_SUMMARIES


class LessonSummaryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        app = create_app(dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY='summary-test', LECTURER_PASSWORD='password',
                              DATABASE=str(Path(directory.name) / 'test.sqlite3')))
        self.client = app.test_client()

    def test_students_can_open_library_and_source_grounded_summary_without_login(self):
        library = self.client.get('/summaries')
        self.assertEqual(library.status_code, 200)
        self.assertIn(b'/summaries/oop-core-concepts', library.data)
        response = self.client.get('/summaries/oop-core-concepts')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'pTB0EiLXUC8', response.data)
        self.assertIn(b'English auto-generated captions', response.data)
        for chapter in LESSON_SUMMARIES['oop-core-concepts']['chapters']:
            self.assertIn(chapter['title'].encode(), response.data)
            self.assertIn(f'&amp;t={chapter["seconds"]}s'.encode(), response.data)
        self.assertIn(b'&amp;t=384s', response.data)
        self.assertIn(b'youtube-nocookie.com/embed/pTB0EiLXUC8', response.data)

    def test_navigation_is_available_from_home_and_unknown_summary_is_not_found(self):
        self.assertIn(b'href="/summaries"', self.client.get('/').data)
        self.assertEqual(self.client.get('/summaries/unknown').status_code, 404)


if __name__ == '__main__':
    unittest.main()
