# Exercise 2 - Classroom Teaching App

## Open the live app

- **Students** can open the [student page](https://classroom-teaching-app.onrender.com/) or scan the QR code shared by the lecturer.
- **Lecturers** can sign in at [https://classroom-teaching-app.onrender.com/lecturer](https://classroom-teaching-app.onrender.com/lecturer). The service owner can find the hosted password under **Environment → `LECTURER_PASSWORD`** in Render. Share it privately with authorized lecturers or graders.

The site runs on Render over HTTPS. You can open it from a phone or another computer while the developer's computer is off. For the separate Windows copy, see [Run a local copy](#3-run-a-local-copy).

**[Watch the project presentation](https://classroom-teaching-app.onrender.com/static/project-presentation.mp4)** · 4 min 33 sec · [YouTube](https://www.youtube.com/watch?v=_Vn4gOE-47E)

This project is part of the Introduction to Software Engineering course. The idea is to put a few useful classroom tools in one website, so students can use them from their phones and the lecturer can manage them from a laptop.

The main feature is attendance: students scan a QR code, enter their name and class email, confirm an emailed code, and share their location. The lecturer gets a saved attendance list that can be downloaded as a CSV file. The project also includes feedback, polls, lesson summaries, and homework reviews.

The assignment focuses on software design, so the repository includes the requirements, use cases, diagrams, and testing plan as well as the application.

## 1. What the app includes

| Feature | What it does |
| --- | --- |
| Attendance | Students verify an email from the class list before checking in. The lecturer can see the attendance list, verified emails, reported locations, and download a CSV. |
| Comments and suggestions | Students can send feedback during or after class, or save an offline draft to send later. |
| Polls and quizzes | The lecturer can write a poll for the current lesson or start a quiz from the OOP question bank. |
| Lesson summaries | The lecturer can use a recording transcript to prepare an AI summary, review it, and share it with the class. |
| Homework reviews | Students can get AI feedback based on the lecturer's rubric, including comparisons with classmates who agreed to share their work. |

Students do not need to install an app. They use their browser, while the lecturer signs in to a separate dashboard.

## 2. Tools used

- **Python and Flask** for the web application.
- **SQLite** to save classes, attendance, messages, quizzes, and reviews.
- **HTML, CSS, and JavaScript** for the pages and phone layout.
- **qrcode** to generate class and quiz QR codes.
- **Browser storage and a service worker** for offline feedback drafts.
- **An external AI tool** for summaries and homework feedback, through copy/paste or an optional API connection.

Render runs the hosted Flask app with Waitress and stores the SQLite database on a persistent disk.

## 3. Run a local copy

### Start on the computer

Install Python 3 for Windows, then download or clone the [`classroom-hosting` branch](https://github.com/tamargord/exercise2AppWebStud/tree/classroom-hosting) to run the same version as Render. Double-click `start-local.cmd` in the project folder. The first launch downloads dependencies, chooses an available local port, and opens lecturer sign-in. Use the local password printed in the launcher window and keep that window open. If the browser does not open automatically, copy the local address from the window.

Class data and the generated login settings are saved in the local `instance/` folder. Closing and reopening the app preserves the saved records. A fresh download starts with an empty database and generates its own lecturer password.

### Start from a terminal

Open PowerShell in the project folder. On the first run, create the environment and install the dependencies.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the server with:

```powershell
.\.venv\Scripts\python.exe exer2WebAppStud.py
```

For local development, keep the server running and open `http://127.0.0.1:5000/lecturer` on the computer running it. The lecturer password is printed in the terminal. To choose a different password, set the `LECTURER_PASSWORD` environment variable before starting the app.

### Run a temporary phone demo from your computer

Use the live site for normal phone access. If you need to demo your local copy on a phone, start a temporary HTTPS tunnel so the browser can request location permission.

```powershell
.\start-public.ps1
```

This script needs the virtual environment and a signed copy of `cloudflared.exe` in `instance/`. On another computer, download it using the [Cloudflare installation instructions](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) first.

The script prints a public HTTPS link and runs the app on port 5001. Open that lecturer link and share the class QR code with students. Keep the computer and terminal running during the demo.

The temporary link can change when the script restarts. Use the new link and QR codes each time. Offline drafts stay with the address where you saved them.

### Maintain the Render deployment

The `classroom-teaching-app` service deploys from `classroom-hosting` using a Render Blueprint. The 1 GB disk keeps SQLite and runtime files under `/var/data/classroom` across service restarts and deployments. The hosted service and the local `instance/` directory hold separate data. [Deployment configuration](https://github.com/tamargord/exercise2AppWebStud/blob/classroom-hosting/render.yaml)

To release an app change, push it to `classroom-hosting`, confirm the deploy succeeds in Render, and open the live student and lecturer pages. For a new service, connect that branch using the Blueprint setup. [Render Blueprint setup](https://render.com/docs/infrastructure-as-code#setup)

## 4. Using the app

### Set up attendance email verification

Attendance requires a listed email and a verification code. Configure the sender and roster on the copy of the app your class will use. Keep the roster and credentials out of Git.

**Hosted site.** In Render's **Environment** settings, set `SMTP_USERNAME` and `SMTP_PASSWORD`. Set `SMTP_HOST`, `SMTP_PORT`, or `SMTP_FROM` if your sender requires different values. Upload the roster as a Render secret file named `student-roster.csv` and apply the environment changes. [Render environment settings](https://render.com/docs/configure-environment-variables#secret-files)

In the running service's **Shell**, import or replace the active roster. [Render Shell documentation](https://render.com/docs/ssh)

```sh
python manage_roster.py /etc/secrets/student-roster.csv
```

**Local Windows copy.** Import or replace the roster from a private CSV or JSON file.

```powershell
.\.venv\Scripts\python.exe manage_roster.py instance/student-roster.json
```

For Gmail on the local copy, enable 2-Step Verification, create an app password, and run the setup script. [Google app password setup](https://support.google.com/accounts/answer/185833)

```powershell
.\.venv\Scripts\python.exe setup_email.py
```

Enter your Gmail address and app password when prompted. The password is hidden while typing. The script checks the Gmail login and saves settings under the ignored `instance/` folder; it does not send student emails. Restart the app afterward. Do not paste the app password into chat, use your normal Gmail password, or commit the settings.

A CSV needs `Email` or `Email Address` and may include `Name` or `Full name`. JSON uses a `students` list with `email` and optional `name` fields. Importing replaces the active list. Students enter their own name, and it must match the roster name when one is supplied.

In the lecturer dashboard, **Email verification setup** shows the roster count and sender status. Test a real code after setup to confirm delivery.

### Attendance

1. Sign in as lecturer and create a class.
2. Set the campus location and radius if you want to compare students' reported locations.
3. Share the QR code from the hosted lecturer dashboard for remote access. Students scan it, enter their full name and listed email, and request a code.
4. They enter the six-digit code received by email, share location, wait for **Location ready**, and select **Confirm attendance**.
5. Check the lecturer's attendance table or select **Download CSV**.
6. Select **Close session** when attendance should end.

Codes last ten minutes and allow five attempts. Requests are rate-limited; a new request invalidates the previous code for that browser/class. A code works only in its original browser and class. Only active roster addresses receive codes, and no roster is displayed publicly.

The table refreshes every ten seconds. Repeated check-ins with the same verified email or browser are prevented. Students should use the same browser later for quizzes and homework. Name/email come from the verification request, so changing the final form cannot change them. Old records are kept and labeled as not email verified.

Times are shown in Israel time, including daylight saving. When opening the CSV in a spreadsheet program, import student identifiers as text to keep leading zeros.

Location is required for new check-ins, but it does not prove that a student is in class. GPS can be inaccurate, and browser restrictions can be bypassed. A location outside the chosen radius is flagged for the lecturer to review; it does not automatically block attendance.

### Comments and suggestions

Students select **Send a comment or suggestion** on the class page. A name is optional, and only the lecturer can read submitted messages. Feedback stays available after attendance closes.

For offline use:

1. Open **Open offline feedback** once while connected over HTTPS.
2. Wait for **Offline composer ready**.
3. When disconnected, write a message and select **Save draft on this browser**.
4. Reconnect and select **Send saved drafts**.

Saving a draft does not send it. Failed messages stay saved for another attempt. Drafts are stored in that browser and can be seen by someone else using it until they are sent or deleted.

### Polls and OOP quizzes

From the lecturer's class page, open **Live polls & OOP quizzes**.

- For a custom poll, enter a question and 2–6 different choices, then select **Start my poll**. These polls have no grade.
- For an OOP quiz, choose 1–10 random questions from the 20-question bank.

Checked-in students open the quiz room and submit once. Results update every five seconds. Only one poll or quiz can be open in a class at a time. Quiz scores and explanations appear after the lecturer closes it.

### Lesson summaries

Open **Class summaries & homework**, then enter the recording title and paste its transcript. The app accepts transcripts up to 30,000 characters; a video file or link alone is not enough.

The app prepares a prompt for an AI tool. Copy it to the tool, paste the response back, and save it. The lecturer can check the summary before sharing it with students.

There is also a saved OOP video-summary example under **Lesson summaries**. That example is separate from the workflow for new recordings.

### Homework reviews

The lecturer creates an assignment with instructions and a review rubric. Checked-in students can choose a listed GitHub project, enter a public GitHub repository link when no project is listed for their email, or paste up to 12,000 characters of text or code. The app prepares a prompt from a bounded sample of the repository's default branch, including source files, tests, and a README when available.

The lecturer can choose a project directly from the imported list under **Review a submitted GitHub project**. The optional private catalog is `homework-projects.json` in the app's data directory (`instance/` locally or `/var/data/classroom/` on Render). It contains a JSON list of objects with `email` and `url` fields. Keep it out of Git and restart the app after updating it.

Peer sharing is off by default. If a student agrees to share, excerpts can be included in other students' AI prompts for the same assignment. The app includes up to three consenting peer submissions and leaves out their identity fields. Students should still remove names or personal details from the work itself.

Copy the prepared review prompt to an AI tool and save its response, or use the optional API connection. The student and lecturer can read the review; other students cannot. If no shared peer work is available, the prompt says so.

AI feedback needs to be checked against the original work and rubric. It is not a final grade or proof of plagiarism. Changing sharing permission affects future prompts, but does not remove excerpts from prompts already saved.

### Optional AI API connection

The copy/paste method works without an API key. For automatic generation, add these variables in Render's **Environment** settings or set them in the local terminal before starting the app.

- `OPENAI_API_KEY`: your API key.
- `OPENAI_MODEL`: a model available to your account that supports the Responses API.

The variable names are also listed in [.env.example](.env.example). The app reads environment variables; it does not load that file automatically.

Each generation asks for confirmation before sending the prompt to the provider. If a request fails, the saved prompt and previous result remain available.

## 5. Project documents

| Document | Contents |
| --- | --- |
| [Statement of Work](docs/SoW.md) | Project scope, work to complete, and acceptance criteria |
| [SRS](docs/SRS.md) | Functional and nonfunctional requirements |
| [Use cases](docs/use-cases.md) | Student and lecturer stories and main workflows |
| [Software design](docs/design.md) | Components, class diagrams, data model, and sequence diagrams |
| [Testing strategy](docs/testing-strategy.md) | What is tested and how tests relate to the requirements |
| [Tools report](docs/tools-report.md) | Tools used, checks performed, and remaining limitations |
| [Demo script](docs/demo.md) | Plan for the ten-minute classroom demonstration |
| [Results](docs/results.md) | Current results and what still needs to be checked |

The diagrams use Mermaid and can be viewed on GitHub.

## 6. Running the tests

Run the behavior tests with:

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

For the browser checks, install the development requirements and make sure Microsoft Edge is installed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe browser_smoke.py
.\.venv\Scripts\python.exe browser_quiz_smoke.py
.\.venv\Scripts\python.exe browser_summary_smoke.py
.\.venv\Scripts\python.exe browser_teaching_smoke.py
.\.venv\Scripts\python.exe browser_email_smoke.py
```

The deployed source passed **59 behavior tests**. The email browser check uses a captured test mailbox. `browser_email_smoke.py` covers wrong-code rejection, location sharing, and lecturer visibility. The other browser checks use a legacy check-in fixture, and AI responses are mocked or labeled as test examples.
