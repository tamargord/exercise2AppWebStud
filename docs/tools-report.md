# Initial technical tools report

Evaluation date: 2 November 2026. Scope: the first attendance milestone.
This is an initial report; it does not cover the remaining features or replace
the assignment's classroom demonstration.

## Tools selected and tested

| Tool | Purpose | Practical test and result |
| --- | --- | --- |
| Python 3.14 and Flask 3.1.3 | Web server, forms, routes, templates, signed login sessions | Installed in a local virtual environment. Lecturer login, session creation, student check-in, and closure passed through an actual HTTP server and Edge browser. |
| Python sqlite3 / SQLite | Local persistent storage | Reopening the app against the same database retained attendance. Six simultaneous check-ins with the same student ID yielded exactly one record. |
| Python csv | Spreadsheet export | CSV download passed in Edge. Parsed exports preserved Unicode names, columns, and UTC timestamps. Formula-like names were escaped. |
| HTML and CSS | Smartphone-friendly student interface | Edge with mobile emulation at 320px and 390px widths showed no horizontal page overflow. Student and lecturer screenshots were visually inspected. |
| Python unittest | Repeatable behavior verification | Eight tests passed for persistence, validation, authorization/logout, session creation/closure, CSV, unknown codes/CSRF, concurrency/session separation, and HTML escaping. |
| Playwright 1.64.1 with installed Microsoft Edge | Browser automation for the prototype | Full lecturer/student workflow passed, including duplicate check-in, attendance table, CSV download, and closed-session message. Optional development dependency only. |

## Design rationale

Flask provides a small Python web application without a separate frontend build.
SQLite provides persistent storage without installing a database server. Plain
HTML/CSS avoids a native phone installation and external font or script services.
CSV provides a simple downloadable spreadsheet-compatible attendance table.

Official references used:

- [Flask installation](https://flask.palletsprojects.com/en/stable/installation/)
- [Flask SQLite pattern](https://flask.palletsprojects.com/en/stable/patterns/sqlite3/)

## Limits and remaining practical checks

- Physical phone access and classroom Wi-Fi connectivity have not been tested.
  Run the phone-to-laptop demo before marking that requirement complete.
- The lecturer session page now refreshes every 10 seconds; there is no live push update.
- Student identifiers are self-entered. Duplicate prevention is per identifier
  per session and does not verify student identity or physical presence.
- CSV import may require setting the student ID column to text to preserve
  leading zeros and long identifiers. An actual Excel import has not been tested.
- This is a local HTTP demonstration with one lecturer role, not a publicly
  deployed service. Production hosting and large-class load testing remain open.
- Polls, transcription, video summarization, and homework review tools
  have not been implemented or tested. Their evaluation remains part of the full
  assignment deliverables.

## Update: 3 November 2026

Comments and suggestions now persist in SQLite and are visible only in the lecturer
session view. Submission remains available after attendance closes. Ten behavior
tests passed, including feedback validation, CSRF, privacy, persistence, session
separation, and escaped HTML. The existing Edge attendance workflow test also passed.
Disconnected submission is not supported; outside-class feedback requires a
connection to the running application.

Attendance QR update: twelve behavior tests and the Edge workflow passed. Checks
cover QR generation with the public session link, lecturer-only QR access, QR
removal on closure, rejection through saved links, chosen identifiers, duplicate
prevention per lecture, and spreadsheet formula escaping for identifiers.

Browser registration restriction: sixteen tests passed, including concurrent
different identifiers from one browser, persistence, logout, separate lectures,
separate browsers, and upgrading an existing database without losing attendance.
The Edge attendance workflow also passed. This cookie-based restriction is a
deterrent and does not verify physical presence or identity.

Location check: twenty behavior tests passed, including coordinates validation,
no-location check-in, reference authorization, distance/uncertainty, persistence,
CSV and privacy. Edge used simulated browser geolocation to test sharing and the
lecturer comparison. Real classroom GPS accuracy still requires a phone test.

Location submission fix: 23 tests passed, including missing-coordinate rejection
after sharing is attempted, retaining coordinates on validation errors, and adding
a missing location only to the same browser record once. The Edge test delayed
the geolocation callback and verified attendance submission stays disabled until
coordinates arrive. Previously collected location is never overwritten.

Current policy update: location is now mandatory for all new attendance submissions.
The 23 behavior tests pass with valid simulated GPS for successful check-ins and
explicit rejection tests for missing, invalid and skipped location. Edge verifies
that denial keeps submission disabled, no skip control exists, and valid GPS
enables attendance. Historical no-location behavior described above is superseded.

Class management: 25 behavior tests passed, covering rename persistence, validation,
preserved records and closure, authorization/CSRF, deletion confirmation, removal of
related records and invalidation of old links. Edge exercised editing and deleting
a temporary class. No real classroom records were deleted during verification.

Campus-area update: the location comparison now uses a configurable circular
campus radius (default 1,000 m), rather than GPS uncertainty thresholds. It reports
Within campus radius or Outside campus radius. Accuracy is still displayed.
This supersedes the previous three-way classroom classification. The behavior
and browser checks passed, including acceptance inside the campus radius even
when reported accuracy is poor.

Visual redesign: 25 behavior tests passed. Edge verified the full attendance,
location, CSV, edit and deletion flow and checked student/lecturer dashboard
widths of 320px and 390px. Desktop dashboard, class detail and mobile form
screenshots were rendered and inspected.

## Bug review: 3 November 2026

Reproduced and fixed inconsistent class-name validation, invalid GPS remaining in
retry forms, an existing browser check-in incorrectly showing another registration
form on malformed requests, and feedback failing if the lecturer deletes the class
during submission. The latter now returns a normal not-found page. Location
permission failure now preserves the lecturer's entered campus coordinates. GPS
readiness checks validate finite values and valid coordinate ranges. The join
code also has an explicit label.

All 29 behavior tests passed. Edge verified login, class creation, mandatory GPS,
denied/delayed location, preservation of campus coordinates on failure, attendance,
CSV, closure, editing, deletion and 320px/390px layouts. No JavaScript page errors
occurred in that workflow. Checks used temporary records and simulated location.
