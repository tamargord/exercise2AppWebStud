"""Persistent class quizzes, with student identity supplied by attendance."""

import io
import json
import secrets
import sqlite3
from datetime import datetime, timezone

import qrcode
from flask import Blueprint, Response, abort, flash, g, jsonify, redirect, render_template, request, url_for

from oop_questions import QUESTION_BANK


class QuizRepository:
    def __init__(self, attendance):
        self.attendance = attendance
        with attendance.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS quizzes (
                    id INTEGER PRIMARY KEY,
                    session_id INTEGER NOT NULL REFERENCES class_sessions(id) ON DELETE CASCADE,
                    questions_json TEXT NOT NULL, is_open INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL);
                CREATE UNIQUE INDEX IF NOT EXISTS one_open_quiz ON quizzes(session_id) WHERE is_open=1;
                CREATE TABLE IF NOT EXISTS quiz_submissions (
                    id INTEGER PRIMARY KEY,
                    quiz_id INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
                    attendance_id INTEGER NOT NULL REFERENCES attendance(id) ON DELETE CASCADE,
                    browser_token TEXT NOT NULL, answers_json TEXT NOT NULL,
                    score INTEGER NOT NULL, submitted_at TEXT NOT NULL,
                    UNIQUE(quiz_id, attendance_id), UNIQUE(quiz_id, browser_token));
            """)

    def start(self, session_id, count):
        if not 1 <= count <= 10:
            raise ValueError("Choose between 1 and 10 questions.")
        questions = secrets.SystemRandom().sample(QUESTION_BANK, count)
        # Shuffle choices once per quiz; all students receive the same saved questions.
        shuffled = []
        for question in questions:
            order = list(range(len(question['options'])))
            secrets.SystemRandom().shuffle(order)
            shuffled.append(dict(question, options=[question['options'][i] for i in order],
                                 correct=order.index(question['correct'])))
        return self.save(session_id, shuffled)

    def start_poll(self, session_id, text, options):
        text = text.strip()
        options = [option.strip() for option in options]
        if not text or len(text) > 500 or not 2 <= len(options) <= 6:
            raise ValueError('Enter a question (up to 500 characters) and 2 to 6 choices.')
        if any(not option or len(option) > 200 for option in options) or len(set(options)) != len(options):
            raise ValueError('Choices must be distinct, nonempty, and up to 200 characters each.')
        return self.save(session_id, [dict(topic='Class poll', text=text, options=options,
                                          correct=None, explanation='This is an opinion poll; there is no correct answer.')])

    def save(self, session_id, shuffled):
        with self.attendance.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            lesson = db.execute('SELECT is_open FROM class_sessions WHERE id=?', (session_id,)).fetchone()
            if not lesson or not lesson['is_open']:
                raise ValueError("Open quizzes only in an open class.")
            if db.execute('SELECT 1 FROM quizzes WHERE session_id=? AND is_open=1', (session_id,)).fetchone():
                raise ValueError("Close the current quiz before starting another.")
            return db.execute('INSERT INTO quizzes(session_id, questions_json, created_at) VALUES (?, ?, ?)',
                (session_id, json.dumps(shuffled), datetime.now(timezone.utc).isoformat(timespec='seconds'))).lastrowid

    def find(self, session_id, quiz_id):
        with self.attendance.connect() as db:
            row = db.execute('SELECT * FROM quizzes WHERE id=? AND session_id=?', (quiz_id, session_id)).fetchone()
        if row is None:
            return None
        quiz = dict(row)
        quiz['questions'] = json.loads(quiz.pop('questions_json'))
        quiz['is_poll'] = all(q['correct'] is None for q in quiz['questions'])
        return quiz

    def listing(self, session_id):
        with self.attendance.connect() as db:
            rows = db.execute('''SELECT q.id, q.is_open, q.created_at, q.questions_json, COUNT(s.id) AS response_count
                FROM quizzes q LEFT JOIN quiz_submissions s ON s.quiz_id=q.id
                WHERE q.session_id=? GROUP BY q.id ORDER BY q.id DESC''', (session_id,)).fetchall()
        listing = []
        for row in rows:
            item = dict(row)
            item['is_poll'] = all(q['correct'] is None for q in json.loads(item.pop('questions_json')))
            listing.append(item)
        return listing

    def identity(self, session_id, browser_token):
        with self.attendance.connect() as db:
            return db.execute('SELECT * FROM attendance WHERE session_id=? AND browser_token=?',
                              (session_id, browser_token)).fetchone()

    def submission(self, quiz_id, attendance_id):
        with self.attendance.connect() as db:
            row = db.execute('SELECT * FROM quiz_submissions WHERE quiz_id=? AND attendance_id=?',
                             (quiz_id, attendance_id)).fetchone()
        if row is None:
            return None
        result = dict(row)
        result['answers'] = json.loads(result.pop('answers_json'))
        return result

    def submit(self, session_id, quiz_id, browser_token, answers):
        with self.attendance.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('''SELECT q.* FROM quizzes q JOIN class_sessions c ON c.id=q.session_id
                WHERE q.id=? AND q.session_id=? AND q.is_open=1 AND c.is_open=1''', (quiz_id, session_id)).fetchone()
            if row is None:
                raise ValueError("This quiz is closed. No answers were saved.")
            identity = db.execute('SELECT id FROM attendance WHERE session_id=? AND browser_token=?',
                                  (session_id, browser_token)).fetchone()
            if identity is None:
                raise ValueError("Check in on this phone before answering the quiz.")
            questions = json.loads(row['questions_json'])
            if len(answers) != len(questions) or any(type(a) is not int or not 0 <= a < len(q['options'])
                                                   for a, q in zip(answers, questions)):
                raise ValueError("Choose one answer for every question before submitting.")
            score = sum(a == q['correct'] for a, q in zip(answers, questions))
            try:
                db.execute('''INSERT INTO quiz_submissions(quiz_id, attendance_id, browser_token, answers_json,
                    score, submitted_at) VALUES (?, ?, ?, ?, ?, ?)''',
                    (quiz_id, identity['id'], browser_token, json.dumps(answers), score,
                     datetime.now(timezone.utc).isoformat(timespec='seconds')))
            except sqlite3.IntegrityError:
                raise ValueError("You have already answered this quiz. Your original answers are saved.")

    def close(self, session_id, quiz_id):
        with self.attendance.connect() as db:
            db.execute('UPDATE quizzes SET is_open=0 WHERE id=? AND session_id=?', (quiz_id, session_id))

    def results(self, quiz):
        with self.attendance.connect() as db:
            rows = db.execute('''SELECT s.*, a.name, a.student_id FROM quiz_submissions s
                JOIN attendance a ON a.id=s.attendance_id WHERE s.quiz_id=? ORDER BY s.id''', (quiz['id'],)).fetchall()
        counts = [[0] * len(q['options']) for q in quiz['questions']]
        students = []
        for row in rows:
            for index, answer in enumerate(json.loads(row['answers_json'])):
                counts[index][answer] += 1
            students.append(dict(name=row['name'], student_id=row['student_id'], score=row['score'],
                                 submitted_at=row['submitted_at']))
        return dict(total=len(rows), counts=counts, students=students)


def register_quizzes(app, attendance, lecturer_only, lesson_or_404, student_url):
    repo = attendance.quizzes
    app.extensions['quizzes'] = repo
    bp = Blueprint('quizzes', __name__)

    def quiz_or_404(lesson, quiz_id):
        quiz = repo.find(lesson['id'], quiz_id)
        if quiz is None:
            abort(404)
        return quiz

    @bp.route('/lecturer/session/<code>/quizzes', methods=['GET', 'POST'])
    @lecturer_only
    def manage(code):
        lesson = lesson_or_404(code)
        if request.method == 'POST':
            try:
                if request.form.get('action') == 'poll':
                    quiz_id = repo.start_poll(lesson['id'], request.form.get('question', ''),
                                              request.form.get('options', '').splitlines())
                    return redirect(url_for('quizzes.results', code=code, quiz_id=quiz_id))
                try:
                    count = int(request.form.get('question_count', '5'))
                except ValueError:
                    raise ValueError("Choose between 1 and 10 questions.")
                quiz_id = repo.start(lesson['id'], count)
                return redirect(url_for('quizzes.results', code=code, quiz_id=quiz_id))
            except ValueError as error:
                flash(str(error), 'error')
        return render_template('page.html', page='quiz_manage', lesson=lesson,
                               quizzes=repo.listing(lesson['id']), bank_size=len(QUESTION_BANK))

    @bp.get('/lecturer/session/<code>/quizzes/<int:quiz_id>')
    @lecturer_only
    def results(code, quiz_id):
        lesson = lesson_or_404(code)
        quiz = quiz_or_404(lesson, quiz_id)
        return render_template('page.html', page='quiz_results', lesson=lesson, quiz=quiz,
                               results=repo.results(quiz), quiz_url=student_url(code) + '/quizzes/' + str(quiz_id))

    @bp.get('/lecturer/session/<code>/quizzes/<int:quiz_id>/results')
    @lecturer_only
    def live_results(code, quiz_id):
        lesson = lesson_or_404(code)
        quiz = quiz_or_404(lesson, quiz_id)
        return (render_template('quiz_results_fragment.html', quiz=quiz, results=repo.results(quiz)),
                200, {'X-Quiz-Open': str(quiz['is_open'])})

    @bp.post('/lecturer/session/<code>/quizzes/<int:quiz_id>/close')
    @lecturer_only
    def close(code, quiz_id):
        lesson = lesson_or_404(code)
        quiz_or_404(lesson, quiz_id)
        repo.close(lesson['id'], quiz_id)
        flash('Quiz closed. Students can now see their scores and explanations.', 'success')
        return redirect(url_for('quizzes.results', code=code, quiz_id=quiz_id))

    @bp.get('/lecturer/session/<code>/quizzes/<int:quiz_id>/qr.png')
    @lecturer_only
    def qr(code, quiz_id):
        lesson = lesson_or_404(code)
        quiz_or_404(lesson, quiz_id)
        output = io.BytesIO()
        qrcode.make(student_url(code) + '/quizzes/' + str(quiz_id)).save(output, format='PNG')
        return Response(output.getvalue(), mimetype='image/png', headers={'Cache-Control': 'no-store'})

    @bp.get('/join/<code>/quizzes')
    def student_list(code):
        lesson = lesson_or_404(code.upper())
        return render_template('page.html', page='quiz_list', lesson=lesson,
                               quizzes=repo.listing(lesson['id']))

    @bp.get('/join/<code>/quizzes/status')
    def status(code):
        lesson = lesson_or_404(code.upper())
        # No student identities, scores, responses, or correct answers in this endpoint.
        return jsonify(version=[[q['id'], q['is_open']] for q in repo.listing(lesson['id'])])

    @bp.route('/join/<code>/quizzes/<int:quiz_id>', methods=['GET', 'POST'])
    def answer(code, quiz_id):
        lesson = lesson_or_404(code.upper())
        quiz = quiz_or_404(lesson, quiz_id)
        identity = repo.identity(lesson['id'], g.browser_token)
        if request.method == 'POST':
            try:
                try:
                    answers = [int(request.form.get('answer_' + str(i), '')) for i in range(len(quiz['questions']))]
                except ValueError:
                    raise ValueError("Choose one answer for every question before submitting.")
                repo.submit(lesson['id'], quiz_id, g.browser_token, answers)
                flash('Your answers have been saved.', 'success')
                return redirect(url_for('quizzes.answer', code=lesson['code'], quiz_id=quiz_id))
            except ValueError as error:
                flash(str(error), 'error')
            quiz = quiz_or_404(lesson, quiz_id)
        submission = repo.submission(quiz_id, identity['id']) if identity else None
        reveal = not quiz['is_open']
        # Strip answer keys before passing active questions to the student template.
        if not reveal:
            quiz = dict(quiz, questions=[{k: v for k, v in q.items() if k not in ('correct', 'explanation')}
                                         for q in quiz['questions']])
        return render_template('page.html', page='quiz_answer', lesson=lesson, quiz=quiz,
                               identity=identity, submission=submission, reveal=reveal)

    @bp.after_request
    def no_cache(response):
        response.headers['Cache-Control'] = 'no-store'
        return response

    app.register_blueprint(bp)
