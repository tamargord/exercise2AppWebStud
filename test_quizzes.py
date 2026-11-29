"""Quiz behavior against isolated databases; never uses saved classroom data."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from exer2WebAppStud import create_app
from oop_questions import QUESTION_BANK


class QuizTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = dict(TESTING=True, EMAIL_VERIFICATION_REQUIRED=False, SECRET_KEY='quiz-test', LECTURER_PASSWORD='password',
                           DATABASE=str(Path(directory.name) / 'test.sqlite3'))
        self.app = create_app(self.config)
        self.repo = self.app.extensions['attendance']
        self.quizzes = self.app.extensions['quizzes']
        self.code = self.repo.create_session('OOP class')
        self.lesson = self.repo.find_session(self.code)
        self.manage = f'/lecturer/session/{self.code}/quizzes'
        self.teacher = self.app.test_client()
        self.student = self.app.test_client()

    def post(self, client, path, **fields):
        client.get('/')
        with client.session_transaction() as cookie:
            fields['csrf'] = cookie['csrf']
        return client.post(path, data=fields, follow_redirects=True)

    def login(self):
        self.post(self.teacher, '/lecturer/login', password='password')

    def check_in(self, client=None, identifier='123', name='Student One'):
        client = client or self.student
        self.post(client, '/join/' + self.code, student_id=identifier, name=name,
                  latitude='32', longitude='34', accuracy='10')

    def start(self, count=3):
        return self.quizzes.start(self.lesson['id'], count)

    def answer_path(self, quiz_id):
        return f'/join/{self.code}/quizzes/{quiz_id}'

    def answers(self, quiz_id):
        quiz = self.quizzes.find(self.lesson['id'], quiz_id)
        return {f'answer_{i}': str(q['correct']) for i, q in enumerate(quiz['questions'])}

    def test_random_bank_snapshot_and_public_quiz_qr(self):
        self.login()
        with patch('quizzes.secrets.SystemRandom.sample', return_value=QUESTION_BANK[3:6]) as sample:
            response = self.post(self.teacher, self.manage, question_count='3')
            sample.assert_called_once_with(QUESTION_BANK, 3)
        self.assertIn(b'Students can answer now', response.data)
        quiz = self.quizzes.find(self.lesson['id'], self.quizzes.listing(self.lesson['id'])[0]['id'])
        self.assertEqual([q['topic'] for q in quiz['questions']], [q['topic'] for q in QUESTION_BANK[3:6]])
        for saved, original in zip(quiz['questions'], QUESTION_BANK[3:6]):
            self.assertEqual(saved['options'][saved['correct']], original['options'][original['correct']])
        restarted = create_app(self.config).extensions['quizzes']
        self.assertEqual(restarted.find(self.lesson['id'], quiz['id'])['questions'], quiz['questions'])
        self.app.config['PUBLIC_URL'] = 'https://class.example'
        with patch('quizzes.qrcode.make', wraps=__import__('qrcode').make) as make_qr:
            response = self.teacher.get(self.manage + f'/{quiz["id"]}/qr.png')
            self.assertEqual(response.mimetype, 'image/png')
            make_qr.assert_called_once_with('https://class.example' + self.answer_path(quiz['id']))

    def test_student_submit_once_and_score_reveal_only_after_close(self):
        self.check_in()
        quiz_id = self.start()
        path = self.answer_path(quiz_id)
        response = self.student.get(path)
        self.assertIn(b'Submit my answers', response.data)
        quiz = self.quizzes.find(self.lesson['id'], quiz_id)
        for question in quiz['questions']:
            self.assertNotIn(question['explanation'].encode(), response.data)
        response = self.post(self.student, path, **self.answers(quiz_id))
        self.assertIn(b'Your answers are saved.', response.data)
        self.assertNotIn(b'Correct answer:', response.data)
        self.post(self.student, path, **{key: '0' for key in self.answers(quiz_id)})
        results = self.quizzes.results(quiz)
        self.assertEqual(results['total'], 1)
        self.assertEqual(results['students'][0]['score'], 3)
        self.quizzes.close(self.lesson['id'], quiz_id)
        response = self.student.get(path)
        self.assertIn(b'3 / 3', response.data)
        self.assertIn(b'Correct answer:', response.data)
        # Results remain private to each student's identity.
        other = self.app.test_client()
        self.check_in(other, '456', 'Student Two')
        self.assertNotIn(b'Student One', other.get(path).data)

    def test_unregistered_invalid_and_incomplete_answers_do_not_save(self):
        quiz_id = self.start()
        path = self.answer_path(quiz_id)
        self.assertIn(b'Check in first', self.student.get(path).data)
        self.post(self.student, path, **self.answers(quiz_id))
        self.check_in()
        for fields in ({}, {'answer_0': '999', 'answer_1': '0', 'answer_2': '0'},
                       {'answer_0': '-1', 'answer_1': '0', 'answer_2': '0'},
                       {'answer_0': 'nan', 'answer_1': '0', 'answer_2': '0'}):
            self.assertIn(b'Choose one answer', self.post(self.student, path, **fields).data)
        self.assertEqual(self.quizzes.results(self.quizzes.find(self.lesson['id'], quiz_id))['total'], 0)

    def test_permissions_csrf_and_cross_class_isolation(self):
        quiz_id = self.start()
        for path in (self.manage, self.manage + f'/{quiz_id}', self.manage + f'/{quiz_id}/results',
                     self.manage + f'/{quiz_id}/qr.png'):
            self.assertEqual(self.student.get(path).status_code, 302)
        self.assertEqual(self.student.post(self.manage).status_code, 400)
        self.assertEqual(self.student.post(self.answer_path(quiz_id)).status_code, 400)
        self.post(self.student, self.manage + f'/{quiz_id}/close')
        self.assertTrue(self.quizzes.find(self.lesson['id'], quiz_id)['is_open'])
        other_code = self.repo.create_session('Different class')
        self.assertEqual(self.student.get(f'/join/{other_code}/quizzes/{quiz_id}').status_code, 404)
        self.login()
        self.assertEqual(self.teacher.get(f'/lecturer/session/{other_code}/quizzes/{quiz_id}/results').status_code, 404)

    def test_closure_blocks_stale_submissions_and_class_close_closes_quiz(self):
        self.check_in()
        quiz_id = self.start()
        fields = self.answers(quiz_id)
        self.repo.close(self.lesson['id'])
        self.assertFalse(self.quizzes.find(self.lesson['id'], quiz_id)['is_open'])
        self.assertIn(b'This quiz is closed', self.post(self.student, self.answer_path(quiz_id), **fields).data)
        self.assertEqual(self.quizzes.results(self.quizzes.find(self.lesson['id'], quiz_id))['total'], 0)
        with self.assertRaises(ValueError):
            self.start()

    def test_one_active_quiz_validation_and_class_deletion_cascades(self):
        self.login()
        for count in ('0', '11', 'bad'):
            self.assertIn(b'Choose between 1 and 10', self.post(self.teacher, self.manage, question_count=count).data)
        quiz_id = self.start(1)
        self.assertIn(b'Close the current quiz', self.post(self.teacher, self.manage, question_count='2').data)
        self.check_in()
        self.post(self.student, self.answer_path(quiz_id), **self.answers(quiz_id))
        self.post(self.teacher, self.manage + f'/{quiz_id}/close')
        next_id = self.start(2)
        self.assertNotEqual(quiz_id, next_id)
        self.repo.delete_session(self.lesson['id'])
        with self.repo.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM quiz_submissions').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM quizzes').fetchone()[0], 0)

    def test_live_counts_and_status_without_private_data(self):
        self.check_in()
        quiz_id = self.start(1)
        fields = self.answers(quiz_id)
        self.post(self.student, self.answer_path(quiz_id), **fields)
        self.login()
        response = self.teacher.get(self.manage + f'/{quiz_id}/results')
        self.assertIn(b'1 response(s)', response.data)
        self.assertIn(b'100%', response.data)
        self.assertIn(b'Student One', response.data)
        status = self.student.get(f'/join/{self.code}/quizzes/status')
        self.assertEqual(status.json, {'version': [[quiz_id, 1]]})
        self.assertNotIn(b'Student One', status.data)
        self.assertEqual(status.headers['Cache-Control'], 'no-store')

    def test_concurrent_duplicate_answers_and_concurrent_starts(self):
        self.repo.check_in(self.code, '123', 'Student', 'browser')
        def start(_):
            try:
                return self.start(1)
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            ids = list(pool.map(start, range(4)))
        self.assertEqual(sum(i is not None for i in ids), 1)
        quiz_id = next(i for i in ids if i is not None)
        def submit(_):
            try:
                self.quizzes.submit(self.lesson['id'], quiz_id, 'browser', [0])
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=4) as pool:
            saved = list(pool.map(submit, range(4)))
        self.assertEqual(sum(saved), 1)


if __name__ == '__main__':
    unittest.main()
