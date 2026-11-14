# Use cases and user stories

Revision: 14 November 2026. Actors: student, lecturer, external LLM.

## UC-1: Record and evaluate attendance

Story: As a student, I want to scan a QR and record my attendance from my phone. As a lecturer, I want a saved table and downloadable spreadsheet.

Preconditions: Lecturer is authenticated, class is open, phone has HTTPS access and location permission. Trigger: student scans the session QR.

1. Lecturer creates a session and optionally configures the campus reference.
2. Student opens the link, enters name/identifier and shares location.
3. Server validates fields and atomically inserts a timestamped record.
4. Lecturer sees the count/table on refresh and exports CSV.
5. Lecturer closes attendance; saved links cannot add new records.

Alternatives: invalid fields retain a retry form; denied GPS requires retry; repeated browser/identifier adds no record; unknown class is 404; closed class displays closure. Postcondition: exactly one accepted attendance record per browser and identifier per lecture. Requirements: ATT-01–05, NFR-01–04.

## UC-2: Send a comment during or after class

Story: As a student, I want to ask a question or suggest an improvement without interrupting, even if my connection drops.

Precondition: class exists. Connected flow: open feedback, optionally enter name, select comment/suggestion, submit; lecturer sees the saved message within the ten-second refresh cycle. Feedback remains open after attendance closes.

Disconnected flow: open Offline feedback once while connected; wait for readiness; disconnect; write and explicitly save a draft; later reconnect and select Send saved drafts. Server validates a fresh CSRF token and an idempotency identifier. Only acknowledged drafts are removed.

Alternatives: unavailable storage leaves typed message in place and reports failure; unavailable class/network retains drafts for retry; repeated delivery with the same request identifier creates one record. Another browser user can see local drafts until deleted/sent. Requirements: FDB-01–03, NFR-07–08.

## UC-3: Ask a lesson-specific poll

Story: As a lecturer, I want to ask which concept needs explanation right now and see the class response.

Preconditions: authenticated lecturer, open class, no other live quiz. Lecturer writes a question and 2–6 choices, starts poll and shares QR. Checked-in students choose once. Lecturer watches counts/percentages, then closes poll. This opinion poll has no correct choice or grade. Invalid/duplicate choices are rejected; a concurrent second start is rejected. Requirements: POL-01–02.

Alternative UC-3a: select 1–10 random curated OOP questions; students submit once and see their own scores/explanations after closure. Graded quizzes reuse the same storage and voting components. Requirements: POL-03.

## UC-4: Summarize a new recording

Story: As a lecturer, I want useful revision notes from a recording without integrating the app with my recording platform.

1. Export/copy the recording transcript from Zoom/Meet/captions.
2. Open Class summaries & homework; enter title and transcript.
3. App saves a prompt requesting source-grounded overview, concepts, timestamped chapters where supported, examples and revision questions.
4. Copy the prompt to an LLM, then paste its actual response into Save result; alternatively consent to the configured API request.
5. Check output against transcript, correct unsupported claims and share the reviewed summary with the class.

Alternatives: no API credentials uses manual composition; incomplete API response/network timeout preserves prompt and earlier result; no timestamps means no invented timestamps; unpublished summaries are hidden from students. Postcondition: reviewable saved result with origin label; transcript is not exposed to student readers. Requirements: VID-01–03, AI-01.

## UC-5: Review homework and compare approaches

Story: As a student, I want specific feedback and comparison with classmates' approaches. As a lecturer, I want to inspect that feedback against my rubric.

Preconditions: lecturer created assignment; student checked in using this browser; class may be closed.

1. Student chooses assignment and pastes text/code, removing identifiers before optionally opting into peer comparison.
2. Server stores work and prepares a rubric prompt including at most three consenting prior peers from this exact assignment.
3. Student or lecturer sends the prepared prompt to an actual LLM through manual composition or the configured API.
4. Save the response; student and lecturer inspect rubric coverage, evidence, tests, improvements and comparison of approaches.

Alternatives: no peers produces an explicit comparison-unavailable instruction; another assignment/class is rejected; unauthorized task reads return 404; updates affect future comparison snapshots. Neither the LLM nor the app executes submissions or issues a final grade. Requirements: HW-01–04, AI-01, NFR-05–08.

## UC-6: Manage or remove a class

Lecturer renames a class without losing records. For deletion, app shows confirmation; lecturer explicitly confirms; server removes related records and invalidates old links. Unauthorized requests redirect to login; missing CSRF is rejected. Requirement: ADM-01.
