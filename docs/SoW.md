# Statement of Work

Project: Classroom Teaching Web App, Introduction to Software Engineering, Exercise 2.
Revision: 14 November 2026. Baseline: the supplied Ex2 assignment, pages 1–2.

## Purpose and success criteria

Design and demonstrate a simple smartphone-accessible teaching application. Attendance and an exportable spreadsheet are the primary outcome. Design quality, implementable workflows, and reuse of existing tools take priority over writing code from scratch.

Success means a lecturer can run a ten-minute classroom demonstration covering attendance, comments, a lesson-specific poll, a recording summary, and a homework review with an available peer comparison. The design and test evidence must describe limitations accurately. Completion of local development does not establish that the classroom demonstration or course submission occurred.

## Scope and work products

| Work package | Deliverable | Acceptance |
| --- | --- | --- |
| Problem and scope | Repository README | States problem, users, all five features, launch instructions, dependencies and limits |
| Tool evaluation | tools-report.md | Distinguishes executed local tests, simulated provider tests and outstanding real-service checks |
| Requirements | SRS.md, use-cases.md | Identified functional/nonfunctional requirements with observable acceptance outcomes |
| Architecture | design.md | Components, implemented classes, data records, relationships, sequence diagrams and failure paths |
| Verification | testing-strategy.md and repeatable scripts | Repository/service behavior, privacy, concurrent requests, offline recovery and mobile flows tested |
| Demonstration | demo.md | Runnable ten-minute script, real-phone rehearsal and evidence checklist |
| Conclusion | results.md | Actual outcomes, limitations and unfinished external validation |

Functional scope includes persistent session attendance and CSV; live/after-class feedback plus disconnected drafting; lecturer-written multiple-choice opinion polls and curated OOP quizzes; summaries from exported recording transcripts; rubric-based homework reviews with same-assignment consenting peer excerpts. AI is composed through prompt export/result import or an optional configured API. No provider credentials are embedded in the repository.

## Boundaries and assumptions

Students use a web browser; lecturers use a password-protected browser dashboard. A student identifier is self-reported. Browser cookies and optional campus comparison aid review but do not establish identity. The existing mandatory-location policy is retained; the classroom demo therefore needs HTTPS, location permission and a manual attendance fallback operated by the lecturer outside this app if a device cannot share location.

Recordings are supplied as text transcripts, up to 30,000 characters. Recording platforms provide transcript export; direct Zoom/Meet/Moodle integration and raw video ingestion are outside scope. Homework is pasted text/code up to 12,000 characters, not executed or fetched from repositories. Comparisons use up to three already submitted, consenting peer excerpts of 4,000 characters each. Peers are anonymized by label, but authors must remove identifiers embedded in their own text.

No native app, automatic final grading, plagiarism verdict, production deployment, biometric identification, or high-load guarantee is promised. The assignment gives photo-based counting as an example, not a mandatory implementation. A browser-based attendance table and count support lecturer review here.

## Milestones and responsibility

1. Establish requirements and traceability; retain the attendance baseline.
2. Complete implementable designs and integrate the remaining workflows.
3. Run local behavior and browser checks; record results and limitations.
4. Project owner supplies an actual recording transcript, two consenting sample homework submissions and an LLM tool/account; completes a real-provider quality check and physical-phone rehearsal.
5. Project owner performs the classroom demo, submits the repository via the course form and records the final conclusion.

The assignment PDF lists 25 November 2026 as the deadline; the project owner should confirm the current course submission date. No invented team names, completed classroom tests or submission receipts are included.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Wi-Fi isolation, phone GPS denial or insecure origin | Rehearse public HTTPS; prepare a hotspot; lecturer handles exceptional attendance separately |
| AI account unavailable, timeout or quota | Saved prompt and manual import; preserve existing results on failure |
| Incorrect or fabricated AI feedback | Require transcript/rubric evidence; review output before publishing or using it |
| Peer privacy | Explicit opt-in; same-assignment filtering; pseudonymous excerpts; no public homework results |
| Offline browser storage unavailable | Explicit save failure; keep typed text; do not claim unsaved messages were delivered |
| Temporary public URL changes | Restart launcher, refresh QR codes and reinitialize offline page on the new origin |

Changes to input limits, identity model, integrations or automated grading require updating the SRS, diagrams and matching verification together.
