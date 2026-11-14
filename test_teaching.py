"""Integration checks for assignment workflows, privacy, retries and AI failures."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from exer2WebAppStud import create_app
from teaching_ai import AIService


class TeachingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.config = dict(TESTING=True, SECRET_KEY='test', LECTURER_PASSWORD='password',
                           OPENAI_API_KEY='', OPENAI_MODEL='', DATABASE=str(Path(directory.name) / 'test.db'))
        self.app = create_app(self.config)
        self.repo = self.app.extensions['attendance']
        self.teaching = self.app.extensions['teaching']
        self.code = self.repo.create_session('Software Engineering')
        self.lesson = self.repo.find_session(self.code)
        self.base = '/teaching/' + self.code
        self.teacher, self.student, self.peer, self.stranger = [self.app.test_client() for _ in range(4)]
        self.post(self.teacher, '/lecturer/login', password='password')
        for client, identifier in [(self.student, 'one'), (self.peer, 'two')]:
            self.post(client, '/join/' + self.code, student_id=identifier, name=identifier,
                      latitude='32', longitude='34', accuracy='10')

    def post(self, client, path, **fields):
        client.get('/')
        with client.session_transaction() as cookie:
            fields['csrf'] = cookie['csrf']
        return client.post(path, data=fields, follow_redirects=True)

    def assignment(self):
        return self.teaching.add_assignment(self.lesson['id'], 'Counter', 'Correctness, encapsulation, edge-case tests.')

    def task_id(self):
        with self.repo.connect() as db:
            return db.execute('SELECT MAX(id) FROM teaching_tasks').fetchone()[0]

    def test_custom_poll_votes_are_ungraded_and_persist(self):
        path = f'/lecturer/session/{self.code}/quizzes'
        response = self.post(self.teacher, path, action='poll', question='Which topic needs revision?', options='Inheritance\nComposition')
        self.assertIn(b'Which topic needs revision?', response.data)
        quizzes = self.app.extensions['quizzes']
        quiz_id = quizzes.listing(self.lesson['id'])[0]['id']
        answer = f'/join/{self.code}/quizzes/{quiz_id}'
        self.post(self.student, answer, answer_0='1')
        quizzes.close(self.lesson['id'], quiz_id)
        response = self.student.get(answer)
        self.assertIn(b'ungraded', response.data)
        self.assertNotIn(b'Correct answer:', response.data)
        self.assertNotIn(b'Incorrect', response.data)
        results = self.teacher.get(path + '/' + str(quiz_id))
        self.assertIn(b'Ungraded', results.data)
        self.assertEqual(quizzes.results(quizzes.find(self.lesson['id'], quiz_id))['counts'], [[0, 1]])
        restarted = create_app(self.config).extensions['quizzes']
        self.assertTrue(restarted.find(self.lesson['id'], quiz_id)['is_poll'])

    def test_poll_validation_permissions_and_csrf(self):
        path = f'/lecturer/session/{self.code}/quizzes'
        for choices in ['Only one', 'Same\nSame', '\nTwo', '\n'.join(map(str, range(7)))]:
            self.post(self.teacher, path, action='poll', question='Question?', options=choices)
        self.assertEqual(len(self.app.extensions['quizzes'].listing(self.lesson['id'])), 0)
        self.post(self.student, path, action='poll', question='Question?', options='Yes\nNo')
        self.assertEqual(len(self.app.extensions['quizzes'].listing(self.lesson['id'])), 0)
        self.assertEqual(self.teacher.post(path, data={'action': 'poll'}).status_code, 400)

    def test_summary_visibility_editing_and_escaping(self):
        response = self.post(self.teacher, self.base + '/summaries', title='New recording',
                             transcript='00:10 Encapsulation groups related data and behavior.')
        self.assertIn(b'00:10 Encapsulation', response.data)
        path = self.base + '/tasks/' + str(self.task_id())
        self.assertEqual(self.student.get(path).status_code, 404)
        self.post(self.teacher, path, result='<script>alert(1)</script> Summary.', publish='yes')
        response = self.student.get(path)
        self.assertIn(b'&lt;script&gt;', response.data)
        self.assertNotIn(b'00:10 Encapsulation', response.data)
        self.assertEqual(self.post(self.student, path, result='overwrite').status_code, 403)
        self.post(self.teacher, path, result='Private revision')
        self.assertEqual(self.student.get(path).status_code, 404)
        self.assertEqual(self.post(self.student, self.base + '/summaries', title='Bad', transcript='Bad').request.path, '/lecturer/login')

    def test_homework_private_comparisons_scoped_and_opt_in(self):
        assignment = self.assignment()
        other_assignment = self.assignment()
        self.post(self.peer, self.base + '/homework', assignment_id=other_assignment, work='OTHER ASSIGNMENT', share_comparison='yes')
        self.post(self.peer, self.base + '/homework', assignment_id=assignment, work='PRIVATE PEER')
        response = self.post(self.student, self.base + '/homework', assignment_id=assignment, work='MY WORK')
        self.assertIn(b'No peer work available.', response.data)
        self.assertNotIn(b'PRIVATE PEER', response.data)
        self.assertNotIn(b'OTHER ASSIGNMENT', response.data)
        self.post(self.peer, self.base + '/homework', assignment_id=assignment, work='CONSENTING PEER', share_comparison='yes')
        response = self.post(self.student, self.base + '/homework', assignment_id=assignment, work='MY REVISION')
        self.assertIn(b'CONSENTING PEER', response.data)
        path = self.base + '/tasks/' + str(self.task_id())
        self.assertEqual(self.peer.get(path).status_code, 404)
        self.assertEqual(self.stranger.get(path).status_code, 404)
        self.post(self.student, path, result='Review against rubric')
        self.assertIn(b'Review against rubric', self.teacher.get(path).data)
        self.assertEqual(self.post(self.stranger, self.base + '/homework', assignment_id=assignment, work='Bad').status_code, 403)

    def test_cross_class_invalid_size_persistence_and_deletion(self):
        other_code = self.repo.create_session('Other class')
        other_assignment = self.teaching.add_assignment(self.repo.find_session(other_code)['id'], 'Other', 'Rubric')
        self.post(self.student, self.base + '/homework', assignment_id=other_assignment, work='Bad')
        self.post(self.teacher, self.base + '/summaries', title='Too big', transcript='x' * 30001)
        self.assertIsNone(self.task_id())
        self.post(self.teacher, self.base + '/summaries', title='Retained', transcript='Source text')
        task_id = self.task_id()
        restarted = create_app(self.config).extensions['teaching']
        self.assertEqual(restarted.task(self.lesson['id'], task_id)['title'], 'Retained')
        self.assertEqual(self.teacher.get('/teaching/' + other_code + '/tasks/' + str(task_id)).status_code, 404)
        assignment = self.assignment()
        self.post(self.student, self.base + '/homework', assignment_id=assignment, work='My answer')
        self.repo.delete_session(self.lesson['id'])
        with self.repo.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM teaching_tasks').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM teaching_work').fetchone()[0], 0)

    def test_api_requires_consent_and_keeps_manual_path_on_failure(self):
        self.post(self.teacher, self.base + '/summaries', title='Lecture', transcript='Source')
        path = self.base + '/tasks/' + str(self.task_id())
        service = self.app.extensions['ai_service']
        with patch.object(service, 'generate', return_value='Generated summary') as generate:
            self.post(self.teacher, path, action='generate')
            generate.assert_not_called()
            self.post(self.teacher, path, action='generate', external_consent='yes')
            generate.assert_called_once()
        with patch.object(service, 'generate', side_effect=ValueError('Provider unavailable')):
            response = self.post(self.teacher, path, action='generate', external_consent='yes')
            self.assertIn(b'Provider unavailable', response.data)
            self.assertIn(b'Generated summary', response.data)
        self.assertEqual(self.teacher.post(path, data={'action': 'generate'}).status_code, 400)

    def test_provider_adapter_payload_errors_and_incomplete_results(self):
        service = AIService({'OPENAI_API_KEY': 'fake-secret', 'OPENAI_MODEL': 'configured-model'})
        result = {'status': 'completed', 'output': [{'content': [{'type': 'output_text', 'text': 'Realistic response'}]}]}
        with patch('teaching_ai.urlopen', return_value=io.BytesIO(json.dumps(result).encode())) as call:
            self.assertEqual(service.generate('Prompt text'), 'Realistic response')
            payload = json.loads(call.call_args.args[0].data)
            self.assertFalse(payload['store'])
            self.assertEqual(payload['input'], 'Prompt text')
        with patch('teaching_ai.urlopen', side_effect=URLError('fake-secret')):
            with self.assertRaises(ValueError) as error:
                service.generate('Prompt text')
            self.assertNotIn('fake-secret', str(error.exception))
        with patch('teaching_ai.urlopen', return_value=io.BytesIO(b'{"status":"incomplete","output":[]}')):
            with self.assertRaises(ValueError):
                service.generate('Prompt text')

    def test_offline_sync_retry_validation_closed_class_and_privacy(self):
        self.repo.close(self.lesson['id'])
        path = '/join/' + self.code + '/feedback-sync'
        fields = dict(name='', kind='suggestion', message='Offline idea', request_id='12345678-1234-1234-1234-123456789abc')
        token = self.student.get('/join/' + self.code + '/feedback-token').json['csrf']
        for _ in range(2):
            self.assertTrue(self.student.post(path, data=dict(fields, csrf=token)).json['saved'])
        self.assertEqual(len(self.repo.feedback(self.lesson['id'])), 1)
        self.assertEqual(self.student.post(path, data=fields).status_code, 400)
        self.assertEqual(self.post(self.student, path, **dict(fields, kind='bad')).status_code, 400)
        self.assertNotIn(b'Offline idea', self.stranger.get('/join/' + self.code + '/feedback').data)
        for path in ['/offline-feedback', '/service-worker.js']:
            with self.student.get(path) as response:
                self.assertEqual(response.status_code, 200)


if __name__ == '__main__':
    unittest.main()
