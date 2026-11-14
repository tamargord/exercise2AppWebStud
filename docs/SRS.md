# Software Requirements Specification

Revision: 14 November 2026. Related documents: [SoW](SoW.md), [use cases](use-cases.md), [design](design.md), [verification](testing-strategy.md).

## Product and actors

Classroom is a Flask web application backed by SQLite. Students open a class QR or link in a smartphone browser. One authenticated lecturer role manages sessions. A third-party LLM is an optional external actor. A transcript-export tool supplies recording text; spreadsheet software consumes exported CSV.

The assignment's five requested capabilities are retained. Its instruction that design is primary is addressed through explicit requirements, implemented component/class designs, sequence diagrams and a test strategy. The app composes Flask, SQLite, QR generation, browser storage/service workers and an external LLM rather than rebuilding these tools.

## Functional requirements

| ID | Requirement | Acceptance criterion |
| --- | --- | --- |
| ATT-01 | Lecturer creates and closes a session | New session has its own code/link/QR; closure rejects subsequent check-ins, including saved links |
| ATT-02 | Student records attendance simply | QR opens mobile form; valid identifier, name and location create one timestamped record |
| ATT-03 | Lecturer evaluates attendance | Lecturer sees count, names, identifiers, timestamps and reported campus comparison; these labels are not proof of presence |
| ATT-04 | Export spreadsheet-compatible data | CSV contains session, student and time details, is Unicode-compatible, and escapes formula-like text |
| ATT-05 | Prevent duplicates and retain records | Repeated/concurrent identifier or browser registrations create one record per session; restart preserves data |
| FDB-01 | Students comment/suggest during or after class | A valid message is available in the lecturer view, including after session closure; other students cannot read it |
| FDB-02 | Compose feedback while disconnected | After one connected HTTPS setup, offline composer reloads without network and saves drafts locally |
| FDB-03 | Deliver drafts when connected again | Explicit Send saved drafts obtains fresh CSRF and sends each saved draft; failed sends retain drafts; retries do not duplicate records |
| POL-01 | Lecturer creates an on-the-spot poll on current material | Enter a question and 2–6 distinct choices; all students see the same question; no forced correct answer or score |
| POL-02 | Students vote and lecturer sees totals | Checked-in browser submits once; totals update every five seconds; closing blocks further votes |
| POL-03 | Reuse OOP quizzes | Random 1–10 question selection persists; answer keys stay hidden until closure; personal scores are private |
| VID-01 | Prepare a summary for a new class recording | Lecturer pastes title/transcript; system saves source-grounded summary prompt rather than using the single saved example |
| VID-02 | Obtain and store an ML/LLM summary | Copy prompt to an actual LLM and import response, or explicitly invoke configured API; saved output records its origin |
| VID-03 | Review before sharing | New summary is private; lecturer may publish/retract reviewed output; students never receive private source prompts |
| HW-01 | Lecturer defines homework instructions and rubric | Saved assignments are associated with exactly one class |
| HW-02 | Student requests detailed feedback | Checked-in browser submits text/code to an assignment; prompt covers rubric, strengths, evidenced errors, tests and improvements |
| HW-03 | Compare with other students' work | Prompt includes up to three consenting, same-assignment peer excerpts; excludes self, other assignments and nonconsenting work; missing peers are stated explicitly |
| HW-04 | Both student and lecturer can obtain/review LLM feedback | Student owner and lecturer can access prompt and result; unrelated students and other classes cannot |
| AI-01 | Support realistic composition | Manual export/import needs no API key; automatic path requires server-side key/model and per-request consent; failures preserve previous results |
| ADM-01 | Manage class records | Authorized rename preserves records; confirmed deletion removes attendance, feedback, quizzes, homework and AI tasks |

“Offline” has two supported meanings here: feedback after class with a connection, and disconnected drafting with later delivery. Delivery itself requires reconnection. The composer must have been loaded and initialized previously on the same origin; opening a never-visited app while already offline is not supported.

## Nonfunctional requirements

| ID | Requirement and measurable verification |
| --- | --- |
| NFR-01 | Student pages must fit 320px and 390px viewports without document-level horizontal overflow; tabular results may scroll inside their panel |
| NFR-02 | Lecturer actions require signed login state; POST routes require CSRF; student output is escaped and private task responses use no-store |
| NFR-03 | Use atomic SQLite operations and unique constraints for duplicate attendance, one active quiz and duplicate feedback retries |
| NFR-04 | Persist records across restart; migrations retain preexisting attendance/feedback |
| NFR-05 | AI calls use HTTPS, do not expose the API key to browsers, request no stored response, and timeout after 45 seconds; incomplete output is not saved as success |
| NFR-06 | Limit request body to 256 KiB; transcript 30,000, homework 12,000, rubric 5,000, saved output 30,000 characters; no uploaded code is executed |
| NFR-07 | Offline cache contains only the public composer and two static assets; never cache attendance, private prompts or lecturer HTML |
| NFR-08 | Explain local draft storage, peer sharing, AI limitations and the location requirement before those operations |
| NFR-09 | Keep classroom demonstration to ten minutes; avoid installation on student phones |

Attendance and quiz submissions require an open class. Feedback and homework remain usable after closure for already checked-in browsers. A new browser cannot claim an existing student's homework identity. Cookie loss requires lecturer assistance; account recovery is outside this prototype.

## Data and privacy rules

UTC ISO timestamps are stored; UI/CSV display Asia/Jerusalem with DST. Foreign keys are enabled on each connection. Class deletion cascades through teaching assignments/work/tasks as well as the baseline records.

Homework sharing defaults off. Opt-in means pseudonymized text may appear in a classmate's prepared prompt and be sent to their chosen AI service; the UI says to remove personal information. Updating sharing affects future prompts, not already saved snapshots or external copies. AI output is advisory; no automated misconduct decision is made. Public summary links are accessible to anyone with the class code after publication; this is link-based classroom sharing, not a student account system.

## External acceptance still required

The project owner must verify an actual LLM response using a representative recording and homework pair, compare it with the source/rubric, test a physical smartphone over the classroom connection, execute the in-class demonstration, and submit through the course form. Local automated tests do not substitute for these requirements.
