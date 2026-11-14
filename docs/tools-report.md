# Technical tools report

Evaluation date: 14 November 2026. This revision replaces the earlier attendance-only report. Scope: all five assignment features and their supporting design. Tests use synthetic data and temporary databases.

## Selected tools and practical evidence

| Tool | Purpose | Executed check and result | Remaining limit |
| --- | --- | --- | --- |
| Python 3.14 / Flask 3.1.3 / Jinja | Web application, validated forms, signed session login, CSRF, escaped UI | 47 behavior tests pass; actual temporary HTTP servers exercised by four Edge browser scripts | Classroom network and production hosting not established |
| SQLite / Python sqlite3 | Persistence and atomic constraints | Attendance migration/restart, concurrent duplicate prevention, one live quiz, private teaching tasks, opt-in peer selection and class-deletion cascades pass | Large-class load not measured |
| Python csv | Spreadsheet-compatible attendance export | Downloaded CSV checked by attendance browser flow; behavior checks cover Unicode, identifiers, formula escaping and timezone conversion | Actual Excel import remains a human acceptance check |
| qrcode 8.2 / Pillow | Per-class and quiz invitation images | QR endpoint authentication, PNG generation, configured public address and class-closure invalidation pass | Physical phone scan still needs rehearsal |
| HTML/CSS and browser geolocation | Smartphone interface and reported-campus comparison | Real Edge with simulated GPS covers permission denial/delay, valid check-in and 320px/390px layouts | Real indoor GPS accuracy and permissions not tested |
| Browser service worker and localStorage | Disconnected feedback | Edge network switched offline; composer reloaded; draft survived another reload; failed send retained it; reconnection delivered exactly one message | One connected HTTPS initialization required; browser/origin-local storage |
| Reused quiz engine and curated OOP bank | Live custom polls and graded quizzes | Teacher-written ungraded poll, live counts and closure pass; random quiz/score workflow passes | Polls are multiple-choice; no free-text polling |
| Prompt composition and manual result import | Summaries and deep homework review without embedded credentials | Actual browser forms build/save prompts, import labeled test fixtures, publish summaries and enforce private reviews; repository tests verify consenting same-assignment comparisons | Imported fixtures test application behavior, not LLM output quality |
| Optional OpenAI Responses API adapter | Automatic summary/review generation | Mock HTTP response tests verify request shape, store=false, completed output parsing, external-sharing consent and recoverable provider/incomplete-output errors | No real provider call made; account/model access, cost, latency and quality remain unverified |
| unittest | Repeatable behavior verification | 47 tests pass on this revision | Not evidence of external-service or classroom completion |
| Playwright 1.64.1 with installed Edge | End-to-end behavior and mobile emulation | attendance, quiz, saved-summary and new teaching/offline browser scripts all pass; screenshots inspected | Emulation is not a physical device |
| Mermaid in Markdown | Design diagrams | Component, low-level class, data relationship and four sequence diagrams authored against actual source classes/flows | View in a Mermaid-capable Markdown viewer such as GitHub |

## Why these tools

Flask and SQLite keep the classroom demo small and avoid a frontend build or database service. CSV satisfies the online/offline spreadsheet outcome through a table and downloadable file. The existing quiz engine can also represent a current-lesson opinion poll by storing a null correct answer.

Transcript export from a recording tool avoids an unnecessary Zoom/Meet integration. This project consumes the supplied text rather than claiming to ingest video files. The external AI boundary supports both a configured API and manual prompt/result composition, consistent with the assignment's preference for reusing tools. Homework text is never executed.

Service workers cache only the public offline composer and assets. localStorage retains explicitly saved drafts, and server-side request identifiers make retries idempotent within the browser identity. This supplies disconnected drafting without caching private lecturer data or pretending delivery can occur without a connection.

## Verification run

All commands run from the project folder with the existing virtual environment:

- python -m unittest -v: 47 passed.
- python browser_smoke.py: passed lecturer/attendance/location/export/edit/delete workflow.
- python browser_quiz_smoke.py: passed random quiz, waiting room, live counts and score reveal.
- python browser_summary_smoke.py: passed saved-example navigation, source links and mobile layout.
- python browser_teaching_smoke.py: passed custom poll, transcript prompt/import/publication, private homework review and genuine browser offline reload/save/retry/send.
- git diff --check: passed for tracked changes.

Behavior tests use isolated data. Browser AI results are visibly labeled fixtures. Generated screenshots and local logs stay under ignored instance or temporary directories; they are not classroom evidence.

## External tool evaluation still required

Before final submission, evaluate an actual recording transcript and two consenting homework examples with an actual LLM. Use the criteria in testing-strategy.md: source coverage, unsupported claims, rubric evidence, useful tests and accurate approach comparison. Record provider/model/date and errors corrected. The optional API is not claimed to be tested live merely because its adapter tests pass.

Rehearse on a real smartphone using the actual classroom connection and current HTTPS origin. Open CSV in spreadsheet software, preserving identifiers as text. Perform the timed classroom demonstration and record the course submission receipt. These cannot be established by this development environment.

## Official references consulted

- [Flask documentation](https://flask.palletsprojects.com/en/stable/)
- [OpenAI create-response reference](https://developers.openai.com/api/reference/resources/responses/methods/create) — request and response contract for the optional adapter.
- [MDN: Using service workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers) — public offline cache and secure-context deployment requirements.
- [Cloudflare installation](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) — obtain the launcher dependency on another machine.
