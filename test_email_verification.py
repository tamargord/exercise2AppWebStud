"""No real students or email services are contacted by these tests."""
import csv
import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from exer2WebAppStud import create_app
from email_verification import SMTPMailer


class FakeMailer:
    available = True

    def __init__(self):
        self.messages = []

    def send(self, email, code, title):
        self.messages.append((email, code, title))


class EmailVerificationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.mail = FakeMailer()
        # Intentionally use the production default: verification is required.
        self.config = dict(TESTING=True, SECRET_KEY='email-test', LECTURER_PASSWORD='password',
                           MAILER=self.mail, DATABASE=str(Path(directory.name) / 'attendance.db'))
        self.app = create_app(self.config)
        self.repo = self.app.extensions['attendance']
        self.verify = self.app.extensions['email_verification']
        self.verify.import_roster([('dana@example.test', ''), ('ron@example.test', 'Ron Student')])
        self.code = self.repo.create_session('Email verified class')
        self.lesson = self.repo.find_session(self.code)
        self.join = '/join/' + self.code
        self.client = self.app.test_client()
        self.teacher = self.app.test_client()

    def post(self, client, path, **fields):
        client.get('/')
        with client.session_transaction() as cookie:
            fields['csrf'] = cookie['csrf']
        return client.post(path, data=fields, follow_redirects=True)

    def issue(self, client=None, email='dana@example.test', name='Dana Student'):
        return self.post(client or self.client, self.join + '/request-code', email=email, name=name)

    def confirm(self, client=None, code=None):
        return self.post(client or self.client, self.join + '/verify-email', verification_code=code or self.mail.messages[-1][1])

    def finish(self, client=None, **extra):
        fields = dict(latitude='32', longitude='34', accuracy='10')
        fields.update(extra)
        return self.post(client or self.client, self.join, **fields)

    def challenge(self, client=None):
        with (client or self.client).session_transaction() as cookie:
            return cookie['email_challenge']

    def records(self):
        return self.repo.records(self.lesson['id'])

    def test_required_by_default_and_no_forged_form_bypass(self):
        response = self.client.get(self.join)
        self.assertIn(b'Email me a verification code', response.data)
        self.assertNotIn(b'id="student_id"', response.data)
        self.finish(student_id='123', name='Forged', email='dana@example.test', verified='yes')
        self.assertEqual(self.records(), [])
        self.issue()
        self.finish()
        self.assertEqual(self.records(), [])
        self.assertTrue(self.app.config['EMAIL_VERIFICATION_REQUIRED'])

    def test_full_flow_binds_name_email_and_persists(self):
        response = self.issue(email='DANA@EXAMPLE.TEST')
        self.assertEqual(len(self.mail.messages), 1)
        otp = self.mail.messages[0][1]
        self.assertNotIn(otp.encode(), response.data)
        self.assertIn(b'Six-digit email code', response.data)
        with self.client.session_transaction() as cookie:
            self.assertNotIn(otp, str(dict(cookie)))
        with self.repo.connect() as db:
            stored = db.execute('SELECT code_hash FROM email_challenges WHERE id=?', (self.challenge(),)).fetchone()[0]
            self.assertEqual(len(stored), 64)
            self.assertNotEqual(stored, otp)
        self.assertIn(b'Email confirmed.', self.confirm().data)
        self.assertIn(b'Location sharing is required', self.post(self.client, self.join).data)
        response = self.finish(name='Attacker changed name', email='someoneelse@example.test', student_id='spoofed')
        self.assertIn(b"You're checked in.", response.data)
        row = self.records()[0]
        self.assertEqual(row['email'], 'dana@example.test')
        self.assertEqual(row['name'], 'Dana Student')
        self.assertIsNotNone(row['email_verified_at'])
        self.finish()
        self.assertEqual(len(self.records()), 1)
        restarted = create_app(self.config).extensions['attendance']
        self.assertEqual(restarted.records(self.lesson['id'])[0]['email'], row['email'])

    def test_nonroster_and_wrong_roster_name_receive_no_email(self):
        response = self.issue(email='unknown@example.test')
        self.assertIn(b'If these details match the class list', response.data)
        self.assertEqual(self.mail.messages, [])
        self.confirm(code='000000')
        self.finish()
        self.assertEqual(self.records(), [])
        other = self.app.test_client()
        self.issue(other, email='ron@example.test', name='Incorrect Name')
        self.assertEqual(self.mail.messages, [])

    def test_limits_attempts_expiry_and_browser_class_binding(self):
        self.issue()
        otp = self.mail.messages[-1][1]
        other = self.app.test_client()
        other.get('/')
        with other.session_transaction() as cookie:
            cookie['email_challenge'] = self.challenge()
        self.confirm(other, otp)
        self.finish(other)
        self.assertEqual(self.records(), [])
        other_code = self.repo.create_session('Other class')
        self.post(self.client, '/join/' + other_code + '/verify-email', verification_code=otp)
        self.assertNotIn(b'Email confirmed.', self.client.get('/join/' + other_code).data)
        wrong = '000000' if otp != '000000' else '111111'
        for _ in range(5):
            self.confirm(code=wrong)
        self.assertNotIn(b'Email confirmed.', self.confirm(code=otp).data)
        self.finish()
        self.assertEqual(self.records(), [])
        response = self.issue()
        self.assertIn(b'Too many code requests', response.data)

    def test_expired_code_and_removed_roster_entry_fail(self):
        self.issue()
        with self.repo.connect() as db:
            db.execute('UPDATE email_challenges SET expires_at=0')
        self.assertNotIn(b'Email confirmed.', self.confirm().data)
        self.finish()
        self.assertEqual(self.records(), [])
        with self.repo.connect() as db:
            db.execute('DELETE FROM email_request_limits')
        self.issue()
        self.confirm()
        self.verify.import_roster([('ron@example.test', 'Ron Student')])
        self.finish()
        self.assertEqual(self.records(), [])

    def test_duplicate_email_different_browser_and_concurrent_consumption(self):
        self.issue()
        self.confirm()
        challenge = self.challenge()
        with self.repo.connect() as db:
            browser = db.execute('SELECT browser_token FROM email_challenges WHERE id=?', (challenge,)).fetchone()[0]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.verify.check_in(self.code, challenge, browser, (32, 34, 10)), range(4)))
        self.assertEqual(results.count('recorded'), 1)
        with self.repo.connect() as db:
            db.execute('DELETE FROM email_request_limits')
        other = self.app.test_client()
        self.issue(other)
        self.confirm(other)
        self.assertIn(b'Already checked in.', self.finish(other).data)
        self.assertEqual(len(self.records()), 1)

    def test_resend_invalidates_old_code_and_class_can_close_after_verification(self):
        self.issue()
        previous = self.challenge()
        old_code = self.mail.messages[-1][1]
        with self.repo.connect() as db:
            db.execute('UPDATE email_request_limits SET created_at=created_at-61')
        self.issue()
        self.assertNotEqual(previous, self.challenge())
        with self.repo.connect() as db:
            browser = db.execute('SELECT browser_token FROM email_challenges WHERE id=?', (previous,)).fetchone()[0]
        self.assertFalse(self.verify.verify(previous, self.lesson['id'], browser, old_code))
        self.confirm()
        self.repo.close(self.lesson['id'])
        self.assertIn(b'This session is closed', self.finish().data)
        self.assertEqual(self.records(), [])

    def test_closed_class_missing_sender_delivery_failure_and_csrf(self):
        self.mail.available = False
        response = self.issue()
        self.assertIn(b'Email delivery is not configured', response.data)
        self.assertEqual(self.mail.messages, [])
        self.finish()
        self.assertEqual(self.records(), [])
        self.mail.available = True
        with patch.object(self.mail, 'send', side_effect=ValueError('Email could not be delivered.')):
            self.assertIn(b'could not be delivered', self.issue().data)
        with self.repo.connect() as db:
            self.assertEqual(db.execute('SELECT SUM(sent) FROM email_challenges').fetchone()[0], 0)
        self.assertEqual(self.client.post(self.join + '/request-code', data={'email':'dana@example.test'}).status_code, 400)
        self.repo.close(self.lesson['id'])
        self.assertIn(b'This session is closed', self.confirm(code='123456').data)
        self.finish()
        self.assertEqual(self.records(), [])

    def test_lecturer_csv_privacy_migration_and_deletion(self):
        self.repo.check_in(self.code, 'old', 'Historical Record')
        self.issue()
        self.confirm()
        self.finish()
        self.assertNotIn(b'dana@example.test', self.app.test_client().get(self.join).data)
        self.post(self.teacher, '/lecturer/login', password='password')
        detail = f'/lecturer/session/{self.code}'
        response = self.teacher.get(detail)
        self.assertIn(b'dana@example.test', response.data)
        self.assertIn(b'Not email verified (older record)', response.data)
        rows = list(csv.DictReader(io.StringIO(self.teacher.get(detail + '/export').data.decode('utf-8-sig'))))
        self.assertEqual(rows[1]['Email'], 'dana@example.test')
        self.assertTrue(rows[1]['Email verified (Israel time)'])
        self.assertFalse(rows[0]['Email verified (Israel time)'])
        self.assertEqual(self.app.test_client().get('/lecturer/email-setup').status_code, 302)
        self.assertIn(b'Active student email addresses', self.teacher.get('/lecturer/email-setup').data)
        self.repo.delete_session(self.lesson['id'])
        with self.repo.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM email_challenges').fetchone()[0], 0)
        self.assertEqual(self.verify.roster_count(), 2)

    def test_smtp_uses_tls_and_redacts_failures(self):
        config = dict(SMTP_USERNAME='sender@example.test', SMTP_PASSWORD='fake-secret', SMTP_FROM='sender@example.test')
        with tempfile.TemporaryDirectory() as directory:
            mailer = SMTPMailer(config, directory)
            smtp = MagicMock()
            smtp.__enter__.return_value = smtp
            smtp.send_message.return_value = {}
            with patch('email_verification.smtplib.SMTP_SSL', return_value=smtp) as factory:
                mailer.send('dana@example.test', '123456', 'Class')
                self.assertEqual(factory.call_args.args[:2], ('smtp.gmail.com', 465))
                message = smtp.send_message.call_args.args[0]
                self.assertIn('123456', message.get_content())
                self.assertEqual(message['To'], 'dana@example.test')
            with patch('email_verification.smtplib.SMTP_SSL', side_effect=OSError('fake-secret')):
                with self.assertRaises(ValueError) as error:
                    mailer.send('dana@example.test', '123456', 'Class')
                self.assertNotIn('fake-secret', str(error.exception))


if __name__ == '__main__':
    unittest.main()
