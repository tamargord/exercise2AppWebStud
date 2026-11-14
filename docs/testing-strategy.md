# Testing strategy and requirement traceability

Revision: 14 November 2026. Tests use temporary SQLite databases and synthetic records. They must never use the real instance database, credentials or student work.

## Layers and class coverage

| Class/component | Risk and test method | Evidence |
| --- | --- | --- |
| AttendanceRepository | Duplicate/concurrent check-ins; session separation; closure race; migration; persistence; feedback; rename/delete | test_attendance.py |
| QuizRepository | Snapshot randomization; one active quiz under concurrency; one vote; invalid answers; custom poll validation; null answer key; isolation and persistence | test_quizzes.py, test_teaching.py |
| TeachingRepository | Cross-class/assignment access; private results; consenting peer filter; exclusion of own work; result persistence; cascade deletion | test_teaching.py |
| AIService | Configured request payload, no response storage, parsing completed output, timeout/provider errors and incomplete responses | test_teaching.py with fake HTTP responses; no live provider claim |
| Flask application functions | Authentication, CSRF, field limits, ownership, publication, escaped content, permission to generate | All unittest modules |
| Offline composer / service worker | Cached offline reload, explicit draft save, reload persistence, failed send retention, successful delivery | browser_teaching_smoke.py with actual browser network disabled |
| Feedback synchronization | Fresh token, repeated request identifier, invalid input, closed-class behavior and student privacy | test_teaching.py |
| Responsive templates / scripts | Lecturer and student workflows, narrow viewport overflow, browser JavaScript errors | Four browser smoke scripts |

The designs deliberately use route functions as controllers and SQLite rows as records. This strategy tests the real repository/service classes and route boundaries, rather than inventing tests for unimplemented domain classes.

## Requirement-to-check matrix

| Requirements | Automated check | Human acceptance |
| --- | --- | --- |
| ATT-01–05 | test_attendance.py; browser_smoke.py | Actual phone check-in; lecturer reviews count; open exported CSV in spreadsheet software |
| FDB-01 | feedback tests; browser_smoke.py | Read a classmate's real comment from lecturer view |
| FDB-02–03 | offline retry test; browser_teaching_smoke.py | Airplane mode after preparation, reload, save, reconnect and deliver |
| POL-01–02 | custom poll and permission tests; browser_teaching_smoke.py | Lecturer writes a current-lesson question and asks class to vote |
| POL-03 | test_quizzes.py; browser_quiz_smoke.py | Optional graded OOP quiz demonstration |
| VID-01–03 | summary visibility, escaping, persistence tests; browser_teaching_smoke.py | Actual class recording transcript → actual LLM → source-checked shared summary |
| HW-01–04 | privacy/scope/peer opt-in tests; browser_teaching_smoke.py | Two consenting sample submissions; actual LLM review compared with rubric and peer approaches |
| AI-01, NFR-05 | consent/error/payload tests | Real provider credentials/model or manual LLM path; confirm useful output |
| ADM-01, NFR-02–04 | authorization, CSRF, migration and cascade tests | Exercise deletion only on a disposable rehearsal class |
| NFR-01 | 320px/390px browser assertions | Actual student phone and accessibility/legibility review |
| NFR-06–08 | input limits and browser/privacy checks | Review sharing labels and provider policy for intended classroom use |
| NFR-09 | Demo script | Timed real classroom demonstration |

## Commands

From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe browser_smoke.py
.\.venv\Scripts\python.exe browser_quiz_smoke.py
.\.venv\Scripts\python.exe browser_summary_smoke.py
.\.venv\Scripts\python.exe browser_teaching_smoke.py
```

Browser checks require the development dependencies and installed Microsoft Edge. They run a temporary local server. Localhost is a browser secure context; that does not establish phone/LAN HTTPS operation. API responses and imported summaries/reviews are labeled fixtures during automated checks, and do not demonstrate model quality.

## Exit criteria

Local development is ready for rehearsal when all behavior and browser checks pass, screenshots show readable layouts, and documentation matches the implemented boundaries. Final assignment acceptance additionally requires actual tool evaluation, actual-phone rehearsal, classroom demonstration and submission evidence. Record those outcomes in results.md; do not infer completion from automated tests.

For a live AI evaluation, select transcript facts/timestamps in advance and score the summary for coverage and unsupported claims. For homework, prepare known correctness/test issues and compare feedback with the rubric. Verify that comparisons identify differing approaches without reproducing peer solutions or alleging misconduct. Record provider/model/date, source, prompt, reviewed output, errors and corrections, using synthetic or authorized work.
