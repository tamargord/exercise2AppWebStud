# Classroom Teaching Web App - Exercise 2

## Project status

The first attendance prototype is implemented using Python, Flask, and SQLite.
It includes a password-protected lecturer dashboard, mobile student check-in,
persistent records, duplicate prevention, session closure, and CSV export.
Comments and suggestions are saved for lecturer review during or after class.
The lecturer session page refreshes attendance and feedback every 10 seconds.
Student feedback is available from the session check-in page, even after attendance
closes; names are optional and messages are visible only to the lecturer.
Outside-class submission requires connectivity to the app; disconnected submission
is not supported. Polls and AI features remain planned. Actual phone connectivity in
the classroom still needs a real-device test.

## How the lecturer checks classroom attendance

The lecturer reviews two checks together to help identify registrations that may
have been submitted for friends or from outside the classroom:

1. **One registration per browser per lecture.** After a student checks in on their
   phone, the same browser cannot submit another student's name or identifier for
   that lecture. Refreshing the page does not reset this restriction. Each student
   identifier is also limited to one attendance record per lecture.
2. **Shared location compared with the classroom.** For a location comparison,
   students need to tap **Share my current location**, allow location access, wait
   for **Location ready**, and then confirm attendance. The lecturer first sets the
   classroom position and radius. The attendance table and CSV show the reported
   position, accuracy, distance, and whether it is within or outside the reference
   area, using the configured campus radius.

These checks help the lecturer review attendance; they do not guarantee that only
students physically in class can register. The restriction identifies a browser,
not a physical phone. Another browser, private browsing, or clearing cookies can
bypass it, so the app cannot promise there is no way to register for a friend.
Location can also be inaccurate or spoofed.

**Current location policy:** sharing is required for every new attendance
registration. Students must allow location access and wait for **Location ready**.
If permission is denied, GPS fails, or coordinates are missing, the app does not
register attendance. The server enforces this even if the browser form is bypassed.
Older records made before this requirement may still show **Not shared**. A location added after check-in is
marked **Added later** and is not evidence of the student's location at check-in.
The lecturer should review missing, uncertain, or distant locations before drawing
conclusions about physical attendance.

## Lecturer demo login

[Open the lecturer dashboard](https://bargains-popular-elsewhere-garbage.trycloudflare.com/lecturer)

Lecturer password: `100Score`

Open the lecturer dashboard above and enter this password to view attendance and
download CSV files. This temporary link works while the computer, app, and tunnel
are running. Restarting the tunnel may generate a new link.

For local access on the computer running the app, open
[http://127.0.0.1:5000/lecturer](http://127.0.0.1:5000/lecturer).
This password is recorded here for this private demonstration repository. Anyone
with repository access can read it. On another computer, set `LECTURER_PASSWORD`
to `100Score` before starting the app to use the same password.

## Run on Windows

From the project folder (`exercise2AppWebStud`), run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe exer2WebAppStud.py
```

The virtual environment and dependencies have already been created on this
computer, so the final command is enough to start it here.

1. Open `http://127.0.0.1:5000/lecturer` on the laptop.
2. Sign in with the lecturer password printed in the terminal.
3. Enter a class name and start a session.
4. Put the laptop and phone on the same Wi-Fi. Open the student link displayed in
   the session dashboard on the phone, or use the phone address printed in the
   terminal and enter the session code.
5. Enter a student ID and full name, then confirm attendance.
6. On the lecturer page, select **Refresh** to see new records, or wait for the automatic 10-second refresh, then
   **Download CSV** to export them. Select **Close session** to stop check-ins.

Keep the terminal running; press Ctrl+C to stop the server. The app listens on
port 5000 on all network interfaces. If Windows prompts, allow Python on your
private demo network. Phone access depends on firewall settings and Wi-Fi client
isolation; a shared hotspot is an alternative when classroom Wi-Fi blocks peers.
The phone must use the laptop's LAN address, not `localhost`.

Optional PowerShell configuration before launching:

```powershell
$env:PORT = '5000'
$env:APP_PUBLIC_URL = 'http://192.168.1.100:5000'
```

Replace the example address with your laptop's address if automatic link
detection chooses the wrong network adapter. `LECTURER_PASSWORD` can optionally
set your own password. Otherwise, the app generates one and retains it with its
session-signing key in `instance/credentials.json`. Attendance is stored in
`instance/attendance.sqlite3`; both are excluded from Git. Restarting preserves
the password, sessions, and attendance.

This is a local classroom prototype using Flask's development server and HTTP.
Public hosting requires a production server and HTTPS configuration. Students
self-report identity; check-in does not independently prove physical presence.
Timestamps are stored in UTC. The dashboard and CSV display Israel time
(Asia/Jerusalem), including daylight saving, as DD/MM/YYYY and 24-hour HH:MM:SS. CSV is UTF-8 with a BOM for Unicode
names; when importing into Excel, treat student IDs as text to preserve leading
zeros and avoid numeric precision loss.

## Verification

Run the twenty-nine behavior tests, which use isolated temporary databases:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

Optional browser workflow test (requires Microsoft Edge):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe browser_smoke.py
```

The browser test uses temporary data, opens a local test server, exercises both
roles, and checks the student form at 320px and 390px widths. It does not replace
a physical phone test. See [tool evaluation](docs/tools-report.md) for results.

## Problem

Lecturers need a simple way to record classroom attendance and involve students
without switching between complicated teaching tools. Students need to access
these features easily from their smartphones.

## Goal

Design and demonstrate an end-to-end, mobile-friendly teaching web application.
The main priority is attendance recording and a spreadsheet that the lecturer can
view or download. The project emphasizes achievable software design and reuse of
existing tools and libraries.

Students will open a link in a smartphone browser. No native mobile application
or app-store installation is required. Lecturers will use a browser dashboard,
normally on a laptop.

## Users

| Role | Main activities |
| --- | --- |
| Student | Join a class session, record attendance, submit comments, answer polls, and request homework feedback. |
| Lecturer | Start and close sessions, review and export attendance, read comments, create polls, and request video summaries or homework reviews. |

## Project scope

All five features in the assignment remain in the project scope. Attendance is
the first implementation milestone; the other features are subsequent milestones,
not features assumed to be optional.

| Feature | Planned behavior | Order |
| --- | --- | --- |
| Attendance | A student checks in to an active session. The system records the student and time automatically, and the lecturer views and downloads the attendance table. | First |
| Comments and suggestions | Implemented: students submit text during or outside class; the lecturer reviews saved submissions. | Complete for connected prototype |
| Quick polls | A lecturer creates a short question with answer options; students vote and the lecturer views totals. | After attendance |
| Class video summaries | A lecturer supplies a recording or its transcript through a feasible, tested workflow and receives an AI summary. | After tool evaluation |
| Homework reviews | Students and lecturers receive LLM feedback, with comparisons against other submitted work within the class. | After tool evaluation |

The precise AI tools and input formats will be selected after practical tests.
The tools report will distinguish working capabilities from planned capabilities.

### Scope boundaries

- A working classroom demonstration lasting approximately 10 minutes.
- A responsive student interface usable in a smartphone browser.
- No required integration with Moodle, Zoom, Google Classroom, or the university
  student information system. Recorded material can be supplied separately.
- No native Android or iOS application.
- Design only capabilities that can realistically be implemented or composed from
  available tools.

## First milestone: attendance

### Proposed workflow

1. The lecturer opens the dashboard and starts a class session.
2. The application creates a session link, join code, and QR code on the lecturer
   session page. Scanning opens the attendance form directly, without installation
   or entering a class code. Each lecture has a separate QR code.
3. Students scan the QR code on their phones and enter their name and student ID
   or chosen identifier. No student list is needed in advance. Identifiers contain
   1?40 letters, digits, dots, hyphens, or underscores and are case-sensitive.
4. Students confirm attendance. The system stores the session, student identifier,
   name, and check-in timestamp automatically.
5. A second check-in with the same student identifier in the same session does not
   create another attendance record.
6. The lecturer refreshes the attendance table and downloads a CSV file that can be
   opened in spreadsheet software.
7. The lecturer selects **Close session** at the end of the lecture. Its QR code
   is removed and further check-ins through any saved QR or link are rejected.
   The attendance window is controlled manually; there is no scheduled expiry.

This is a proposed interpretation of automatic attendance: students initiate a
check-in and the system handles recording and spreadsheet preparation. It does
not establish physical presence or prevent someone from using another student's
identifier. Stronger identity or presence checks require a separate design
decision before being claimed as supported.

### Acceptance criteria

- A real smartphone can reach the running application through the demo network or
  a hosted URL, rather than a laptop-only localhost address.
- A student can complete check-in on a narrow screen without horizontal scrolling.
- A valid check-in appears in the correct lecturer session with a timestamp.
- Missing required fields and invalid or closed sessions produce clear messages.
- Repeating a check-in does not create duplicate attendance for that student and
  session.
- Attendance survives an application restart.
- The lecturer can export records with session ID, student identifier, student
  name, and check-in time, including a documented timezone.
- Only the lecturer can start or close sessions and access attendance exports.
  The prototype uses password login, a signed session cookie, and CSRF tokens on
  every form submission. Student sessions cannot access lecturer data.

### Initial design concepts

These are concepts to refine in the design documents. Currently the
`AttendanceRepository` class handles storage and atomic check-in, and Flask
routes handle validation, authorization, and CSV export. The other classes below
have not been introduced yet:

- `ClassSession`: session identifier, course label, join code, and open/closed state.
- `Student`: student identifier and display name.
- `AttendanceRecord`: a student, a session, and a check-in timestamp.
- `AttendanceService`: validates sessions and records check-ins without duplicates.
- `AttendanceRepository`: persists and retrieves attendance data.
- `AttendanceExporter`: prepares attendance data as CSV.

## Required assignment deliverables

- [x] Create a local project repository and define the problem and scope here.
- [ ] Test candidate tools in practice and write a technical tools report.
- [ ] Write a Statement of Work (SoW).
- [ ] Write a Software Requirements Specification (SRS).
- [ ] Define main use cases and user stories.
- [ ] Define main software components.
- [ ] Draw detailed class diagrams and sequence diagrams.
- [ ] Define a testing strategy covering the designed classes.
- [ ] Implement or compose the demo web application.
- [ ] Demonstrate the application in class.
- [ ] Write a short conclusion describing results and limitations.

## Next work

Verify the attendance prototype using a physical smartphone on the demo network.
Use the prototype and initial tools report to write the SoW and SRS, then refine
the component/class design. Evaluate tools for polls and AI features
before claiming those capabilities are complete. No AI service has been tested.

## Assignment reference

Introduction to Software Engineering, Ex2: Vibe Coding & Deep Designing:
Web-based Teaching Tool, supplied as `I2SE_Exe2.docx.pdf`.

The general website QR opens the name/identifier attendance form directly when
exactly one lecture is open. With multiple open lectures, students choose their
lecture first. With no open lectures, the page asks the lecturer to start one.

## One attendance registration per browser per lecture

New check-ins store a random browser token alongside the attendance record. A
signed, persistent browser cookie keeps that token across reloads and lecturer
logout. The database enforces one registration per browser token per lecture,
including simultaneous requests. The same browser can attend later lectures.
Existing records are preserved and cannot be linked retroactively to a browser.

This deters casual submissions for friends but does not establish identity or
physical presence: clearing cookies, private browsing, or another browser/device
can bypass it. Stronger verification needs an additional identity/presence check.
Students who enter incorrect details should contact their lecturer.

## Classroom location check

1. On the lecturer session page choose **Set campus location**. Stand in the
   classroom and use **Use my current location**, or enter its known coordinates.
   Set the radius (default 1,000 metres) and save. Browser location on a phone often
   gives better results than on a laptop. Use the public HTTPS link.
2. Students choose **Share my current location**, approve their browser's location
   prompt, wait for **Location ready**, then confirm attendance. Location sharing
   is mandatory: without coordinates, attendance cannot be registered. Location
   is saved with the check-in, not continuously tracked. Historical records may
   have no location.
3. The lecturer sees coordinates, reported accuracy, distance, and a comparison;
   the CSV contains the same fields. Student pages do not display other locations.

The campus check compares the reported GPS position with a radius around the
lecturer's campus reference point. **Within campus radius** means the reported
position is inside that radius; **Outside campus radius** means it is outside.
GPS accuracy is displayed for information and does not change this classification.
There is no **Uncertain accuracy** result. The default campus radius is 1,000 metres;
the lecturer can adjust it in **Set campus location** to fit the campus. This is an
approximate circle, not a map of the campus boundary. Changing the reference or
radius recalculates the displayed checks. No reference produces **Campus not set**.

Location can be denied, inaccurate indoors, or spoofed. These are distance checks,
not proof of identity or physical absence. Do not automatically penalize students
based on these labels. No classroom coordinates are assumed or filled in for you.

Location sharing waits for the position before enabling submission. If a location
request fails, students must enable location access and retry; they cannot register
attendance without coordinates. Valid
coordinates survive server-side form validation errors. A browser with an existing
check-in lacking location can use **Add location to your attendance** while the
lecture is open. This can only fill its own missing location once. The lecturer
and CSV label the later submission time; it is not treated as location at check-in.

## Edit and delete classes

Sign in as lecturer, select a class from **Your sessions**, then choose:

- **Edit class** to change its name. The session code, QR link, attendance,
  classroom location and feedback stay with the class.
- **Delete class** to review a confirmation showing the number of attendance and
  feedback records. Download the attendance CSV first if needed. Check the
  confirmation box and select **Permanently delete class** to remove the class
  and all its attendance and feedback. Its student link and QR stop working.
  Deletion cannot be undone; **Cancel and keep class** returns without deleting.

Both actions are restricted to lecturers and protected by CSRF tokens. Open and
closed classes can be renamed or deleted.

## Interface design

The app uses a soft teal dashboard with a lecturer sidebar, rounded cards, a
class overview with real session/check-in totals, and matching mobile student
forms. Navigation adapts to phones; attendance tables scroll within their panel.
All attendance, location, export, and class-management features remain available.
