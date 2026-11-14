# Software design

Revision: 14 November 2026. These diagrams describe the implemented design, not a proposed set of classes that do not exist. Flask route functions provide application services; repositories encapsulate database operations. Record types in the data diagram are SQLite rows rather than Python domain classes.

## Components and boundaries

```mermaid
flowchart LR
    Student[Student browser] --> Routes[Flask routes and CSRF/authentication]
    Lecturer[Lecturer browser] --> Routes
    Routes --> Attendance[AttendanceRepository]
    Routes --> Quiz[QuizRepository]
    Routes --> Teaching[TeachingRepository]
    Attendance --> DB[(SQLite)]
    Quiz --> DB
    Teaching --> DB
    Routes --> AI[AIService]
    AI --> Provider[OpenAI Responses API]
    Routes --> CSV[CSV and QR adapters]
    Student --> Composer[Offline composer and localStorage]
    Composer --> Sync[Feedback token and sync routes]
    Sync --> Attendance
    Transcript[Recording transcript export] --> Lecturer
    Lecturer --> Manual[External LLM with prompt copy/result import]
    Student --> Manual
    Manual --> Routes
```

| Component | Source and responsibility |
| --- | --- |
| Bootstrap and attendance application | exer2WebAppStud.py: create_app, route registration, validation, cookies, login/CSRF, CSV/QR, geolocation comparison |
| Attendance persistence | AttendanceRepository: session lifecycle, attendance, feedback, schema migration, transactions |
| Poll/quiz application | quizzes.py: register_quizzes and QuizRepository; same persistent engine handles graded quizzes and ungraded custom polls |
| AI teaching application | teaching_ai.py: register_teaching_ai, validated transcript/homework inputs, ownership and publication rules |
| Teaching persistence | TeachingRepository: assignments, opt-in submissions, saved prompts/results and same-assignment selection |
| Optional external adapter | AIService: configured model, HTTPS request, response parsing, bounded timeout and recoverable errors |
| Saved example library | lesson_summaries.py: a prior saved example, independent of dynamic class summaries |
| Browser UI | Jinja templates, style.css, location.js, quizzes.js, teaching.js |
| Disconnected feedback | offline-feedback.html/js and service-worker.js; explicit local drafts and reconnect synchronization |

## Low-level class diagram

```mermaid
classDiagram
    class AttendanceRepository {
        +str path
        +QuizRepository quizzes
        +connect() contextmanager
        +create_session(title) str
        +sessions() rows
        +find_session(code) row
        +records(session_id) rows
        +check_in(code, student_id, name, browser_token, location) str
        +browser_registered(session_id, browser_token) bool
        +browser_missing_location(session_id, browser_token) bool
        +attach_location(session_id, browser_token, location) bool
        +set_location(session_id, location, radius)
        +add_feedback(session_id, name, kind, message, client_request_id) bool
        +feedback(session_id) rows
        +close(session_id)
        +rename_session(session_id, title)
        +delete_session(session_id)
    }
    class QuizRepository {
        +AttendanceRepository attendance
        +start(session_id, count) int
        +start_poll(session_id, text, options) int
        +save(session_id, questions) int
        +find(session_id, quiz_id) dict
        +listing(session_id) rows
        +identity(session_id, browser_token) row
        +submission(quiz_id, attendance_id) dict
        +submit(session_id, quiz_id, browser_token, answers)
        +close(session_id, quiz_id)
        +results(quiz) dict
    }
    class TeachingRepository {
        +AttendanceRepository attendance
        +assignments(session_id) rows
        +add_assignment(session_id, title, rubric) int
        +add_task(session_id, owner, kind, title, prompt) int
        +submit_work(session_id, identity, assignment_id, body, share) int
        +tasks(session_id, owner, lecturer) rows
        +task(session_id, task_id) row
        +save_result(task_id, text, origin, shared)
        -_task(db, session_id, owner, kind, title, prompt) int
    }
    class AIService {
        -str key
        +str model
        +bool available
        +generate(prompt) str
    }
    AttendanceRepository "1" *-- "1" QuizRepository : initializes
    TeachingRepository --> AttendanceRepository : uses connections
    QuizRepository --> AttendanceRepository : uses connections
```

AIService is called by the teaching route layer, not by TeachingRepository. That separation allows manual composition and provider failures without coupling persistence to network access. Repositories do not authorize HTTP users: route decorators and ownership checks do that before repository methods run.

## Data records and constraints

```mermaid
erDiagram
    CLASS_SESSIONS ||--o{ ATTENDANCE : records
    CLASS_SESSIONS ||--o{ FEEDBACK : receives
    CLASS_SESSIONS ||--o{ QUIZZES : contains
    QUIZZES ||--o{ QUIZ_SUBMISSIONS : receives
    ATTENDANCE ||--o{ QUIZ_SUBMISSIONS : identifies
    CLASS_SESSIONS ||--o{ TEACHING_ASSIGNMENTS : defines
    TEACHING_ASSIGNMENTS ||--o{ TEACHING_WORK : receives
    ATTENDANCE ||--o{ TEACHING_WORK : owns
    CLASS_SESSIONS ||--o{ TEACHING_TASKS : contains
    CLASS_SESSIONS {
        int id PK
        string title
        string code UK
        bool is_open
        float latitude
        float longitude
        float accuracy
        float radius_m
    }
    ATTENDANCE {
        int id PK
        int session_id FK
        string student_id
        string name
        string browser_token
        string checked_in_at
        float latitude
        float longitude
        float accuracy
        string location_added_at
    }
    FEEDBACK {
        int id PK
        int session_id FK
        string name
        string kind
        string message
        string submitted_at
        string client_request_id
    }
    QUIZZES {
        int id PK
        int session_id FK
        string questions_json
        bool is_open
        string created_at
    }
    QUIZ_SUBMISSIONS {
        int id PK
        int quiz_id FK
        int attendance_id FK
        string browser_token
        string answers_json
        int score
        string submitted_at
    }
    TEACHING_ASSIGNMENTS {
        int id PK
        int session_id FK
        string title
        string rubric
    }
    TEACHING_WORK {
        int id PK
        int assignment_id FK
        int attendance_id FK
        string body
        bool share_comparison
    }
    TEACHING_TASKS {
        int id PK
        int session_id FK
        string owner_token
        string kind
        string title
        string prompt
        string result
        string origin
        bool is_shared
        string created_at
    }
```

Attendance has unique (session_id, student_id) and (session_id, browser_token). A partial unique index allows one open quiz per class. Quiz submissions have unique (quiz_id, attendance_id) and (quiz_id, browser_token). Feedback retries use unique (session_id, client_request_id); ordinary connected messages use NULL request IDs. Homework has unique (assignment_id, attendance_id), so resubmission updates the work while a new task preserves the review snapshot. Teaching tasks own prompt snapshots, not a live link to mutable work; old snapshots remain until class deletion.

## Sequence: attendance and export

```mermaid
sequenceDiagram
    actor S as Student
    actor L as Lecturer
    participant W as Flask routes
    participant R as AttendanceRepository
    participant D as SQLite
    S->>W: GET class link
    W-->>S: Form + signed browser cookie + CSRF
    S->>S: Grant location permission
    S->>W: POST identifier/name/location/CSRF
    W->>W: Validate fields and CSRF
    W->>R: check_in(...)
    R->>D: BEGIN IMMEDIATE; inspect class and duplicates
    alt class closed or duplicate
        D-->>R: Existing/closed state
        R-->>W: closed/duplicate/browser_used
    else valid
        R->>D: INSERT timestamped record; COMMIT
        R-->>W: recorded
    end
    W-->>S: Clear status
    L->>W: GET lecturer export
    W->>W: Verify lecturer session
    W->>R: records(session_id)
    R-->>W: Saved rows
    W-->>L: Formula-escaped UTF-8 CSV with Israel timestamps
```

## Sequence: live poll

```mermaid
sequenceDiagram
    actor L as Lecturer
    actor S as Student
    participant W as Quiz routes
    participant R as QuizRepository
    L->>W: POST custom question + choices + CSRF
    W->>W: Verify lecturer and CSRF
    W->>R: start_poll(session_id, text, options)
    R->>R: Validate; atomic save; enforce one live quiz
    R-->>W: quiz_id (correct=null)
    W-->>L: QR and live totals
    S->>W: POST chosen answer + CSRF
    W->>R: submit(... browser_token ...)
    R->>R: Check attendance, open state and uniqueness; save vote
    loop every five seconds
        L->>W: GET results
        W->>R: results(quiz)
        W-->>L: Counts and percentages
    end
    L->>W: POST close + CSRF
    W->>R: close(session_id, quiz_id)
    W-->>S: Ungraded response status on next poll
```

## Sequence: transcript summary and homework review

```mermaid
sequenceDiagram
    actor U as Student or lecturer
    participant W as Teaching routes
    participant R as TeachingRepository
    participant A as AIService
    participant P as External LLM
    U->>W: POST transcript (lecturer) or homework + assignment
    W->>W: Validate CSRF, role/identity and limits
    alt homework
        W->>R: submit_work(session, identity, assignment, text, consent)
        R->>R: Save work; select consenting peers from same assignment
    else transcript
        W->>R: add_task(session, owner, summary, title, prompt)
    end
    R-->>W: Persisted prompt snapshot and task ID
    W-->>U: Private task with prepared prompt
    alt manual composition
        U->>P: Copy prompt to chosen LLM
        P-->>U: Actual generated response
        U->>W: POST imported result + CSRF
    else configured automatic generation
        U->>W: POST generate + explicit external consent + CSRF
        W->>A: generate(saved_prompt)
        A->>P: HTTPS request (store=false; bounded timeout)
        alt completed response
            P-->>A: Output text
            A-->>W: Result
        else error or incomplete response
            A-->>W: Safe recoverable error
            W-->>U: Preserve earlier result; offer copy/paste/retry
        end
    end
    opt Successful provider output or explicit manual import
        W->>R: save_result(task, text, origin, shared)
        W-->>U: Reviewable saved summary/review
    end
    Note over U,W: Only lecturer can publish a summary; homework remains private
```

## Sequence: offline feedback and retry

```mermaid
sequenceDiagram
    actor S as Student
    participant B as Offline composer
    participant C as Browser cache/localStorage
    participant W as Flask sync routes
    participant R as AttendanceRepository
    S->>B: Open once while connected over HTTPS
    B->>C: Cache public composer/assets using service worker
    S->>B: Disconnect; reload; write and save draft
    B->>C: Save text + random request_id
    B-->>S: Saved locally, not sent
    S->>B: Reconnect; Send saved drafts
    B->>W: GET fresh CSRF token for class
    W-->>B: Token + session cookie
    B->>W: POST draft + request_id + CSRF
    W->>R: add_feedback(... browser-scoped request_id)
    R->>R: INSERT OR IGNORE; check existing acknowledged request
    alt successful acknowledgement
        W-->>B: saved=true
        B->>C: Remove acknowledged draft
    else timeout or validation failure
        B-->>S: Retain unsent drafts for retry
    end
```

## Design decisions and known tradeoffs

SQLite is sufficient for the demo and permits atomic constraints without a separate server. Functions and two repository extensions avoid an unnecessary domain class per database table. All external AI work occurs outside a database transaction. Custom polls use the existing quiz engine with a null correct answer; UI suppresses grading for these polls.

Public HTTPS is required for phone location and offline service workers. The Flask development server is a demonstration host, not a production service. No background synchronization is promised: students explicitly send stored drafts. AI excerpts and rubric prompts are bounded, source-labeled inputs; prompt instructions reduce unsupported answers but cannot guarantee model obedience or accuracy.
