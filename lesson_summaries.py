"""Saved AI-written study notes grounded in the linked recording's captions.

These notes were generated during development from the retrieved English
auto-captions. Serving this library does not call an AI service at runtime.
"""

LESSON_SUMMARIES = {
    'oop-core-concepts': {
        'title': 'The four core concepts of OOP',
        'video_title': 'Object-Oriented Programming, Simplified',
        'author': 'Programming with Mosh',
        'video_id': 'pTB0EiLXUC8',
        'source_url': 'https://www.youtube.com/watch?v=pTB0EiLXUC8',
        'shared_url': 'https://www.youtube.com/watch?v=pTB0EiLXUC8&t=384s',
        'duration': '7 min 34 sec',
        'reading_time': '2 min read',
        'source_note': 'AI-generated summary based on the recording’s English auto-generated captions. Covers the full video, including the recap at 6:24.',
        'overview': 'The lesson introduces four ways object-oriented programming can organize growing programs: combine related state and behavior, hide implementation details, reuse shared behavior, and support different implementations through a common operation.',
        'chapters': [
            {
                'title': 'Encapsulation', 'time': '0:59', 'seconds': 59,
                'text': 'Group related data and operations inside an object. The employee example keeps salary, overtime, and rate together with wage calculation, reducing the need to pass that information between separate functions.',
                'takeaway': 'Keep related state and behavior together.',
            },
            {
                'title': 'Abstraction', 'time': '3:29', 'seconds': 209,
                'text': 'Expose a simple interface while hiding internal complexity. A DVD player illustrates this: users operate buttons without knowing its circuitry. Hidden implementation details can change with less impact on callers.',
                'takeaway': 'Expose essentials; hide implementation details.',
            },
            {
                'title': 'Inheritance', 'time': '4:43', 'seconds': 283,
                'text': 'Reuse common features through a shared parent. The video uses HTML controls that share properties and operations, avoiding repeated definitions in each individual control type.',
                'takeaway': 'Reuse shared behavior instead of duplicating it.',
            },
            {
                'title': 'Polymorphism', 'time': '5:25', 'seconds': 325,
                'text': 'Let different types implement the same operation differently. Each HTML control supplies its own rendering behavior, so callers can request rendering without a long conditional for every control type.',
                'takeaway': 'One operation can have type-specific behavior.',
            },
        ],
        'recap': 'Together, these ideas support simpler interfaces, less duplication, and changes that affect fewer parts of a program.',
        'practice': [
            {'question': 'Which concept keeps an employee’s salary and wage calculation in one object?',
             'answer': 'Encapsulation: the state and the operation that uses it belong together.'},
            {'question': 'How does hiding a DVD player’s internal circuitry relate to software?',
             'answer': 'It illustrates abstraction: callers use a small interface without needing to know the implementation.'},
            {'question': 'How do inheritance and polymorphism differ in the HTML-control example?',
             'answer': 'Inheritance shares common features. Polymorphism lets different controls supply different rendering behavior through the same operation.'},
        ],
    },
}


def register_lesson_summaries(app):
    from flask import abort, render_template

    @app.get('/summaries')
    def lesson_summaries():
        return render_template('page.html', page='summaries', summaries=LESSON_SUMMARIES)

    @app.get('/summaries/<slug>')
    def lesson_summary(slug):
        summary = LESSON_SUMMARIES.get(slug)
        if summary is None:
            abort(404)
        return render_template('page.html', page='summary', summary=summary)
