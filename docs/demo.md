# Ten-minute classroom demonstration

## Rehearsal setup

1. Install dependencies following README. Start `start-public.ps1` and keep the terminal open. Use the generated HTTPS address, not a previous temporary URL. On a fresh machine obtain Cloudflare's signed cloudflared executable using its official installation instructions and place it in `instance/cloudflared.exe`.
2. Sign in as lecturer with the password printed by the app (or set `LECTURER_PASSWORD` beforehand). Create a disposable rehearsal class and set a campus reference if useful.
3. Use a physical phone with location permission. Scan the fresh class QR; check in with synthetic details. Confirm the lecturer sees the record. This step has not been completed by automated browser tests.
4. In that phone's browser, open Offline feedback and wait for Offline composer ready. Keep the same origin and browser for the demo.
5. Bring a short transcript exported from an actual recording. The saved OOP summary library is an example, not evidence that a new recording was processed.
6. Bring two synthetic homework solutions for one assignment. Use two browser profiles, check in each, and submit the first solution with sharing explicitly enabled. Remove identifying information before sharing.
7. Open an actual LLM account for copy/paste, or configure both `OPENAI_API_KEY` and `OPENAI_MODEL` before starting the server. Choose a model available to that account. Never paste an API key into the UI or commit it. No paid provider request was performed during development.
8. Rehearse a real summary and review once, checking results against the transcript/rubric. Save those verified outputs as a backup if provider latency exceeds demo time. State clearly when showing a previously generated result.

## Timed script

| Time | Action | Observable outcome |
| --- | --- | --- |
| 0:00–0:45 | Explain the problem, primary attendance goal and composed design | README and design diagram show scope and components |
| 0:45–2:30 | Show class QR, phone check-in, lecturer table and Download CSV | One saved timestamped record; open CSV in spreadsheet software |
| 2:30–3:30 | Send a comment; show lecturer feedback. Disconnect prepared phone page, save draft, reconnect and send | Local draft is labeled unsent until acknowledged; one delivered message |
| 3:30–4:45 | Write a current-lesson question and two choices; student votes; close poll | Live counts, one vote, no artificial grade |
| 4:45–6:30 | Paste recording transcript; prepare prompt; use actual LLM or saved verified response; save/publish | New source-grounded summary is available to student readers |
| 6:30–8:30 | Submit second homework to prepared assignment; show rubric and consenting Peer 1 excerpt; generate/import actual review | Specific feedback and approach comparison; other students cannot read the review |
| 8:30–9:30 | Show SRS traceability, class/sequence diagrams and test outcomes | Design rationale and requirement coverage are reviewable |
| 9:30–10:00 | Close class and state limitations | Old attendance link is closed; results/limits are explicit |

## Sample homework for rehearsal

Create assignment “Counter” with rubric: “Keep state encapsulated; increment correctly; specify behavior for zero/negative changes; provide boundary tests.” Use these intentionally incomplete synthetic solutions; do not claim they are real student submissions.

Peer A (opt in to comparisons):

```python
class Counter:
    def __init__(self):
        self.value = 0
    def increment(self, amount=1):
        self.value += amount
```

Student B:

```python
class Counter:
    def __init__(self):
        self._value = 0
    def increment(self, amount=1):
        if amount > 0:
            self._value += amount
    def value(self):
        return self._value
```

After B's submission, verify its prompt includes the rubric, B's work and a pseudonymous Peer 1 excerpt from A. Request evidence-based improvements and differing input policies; do not accept a plagiarism claim or final mark.

## Evidence to record after the actual demonstration

- Physical device/browser and network used; whether location and offline reload worked.
- CSV opened in spreadsheet software, with identifiers preserved as text.
- Real recording source and transcript-export method.
- Actual AI tool/model, date and reviewed outputs; errors/corrections.
- Homework peer consent and same-assignment comparison result.
- Classroom demonstration date, duration and any failed steps.
- Course form submission confirmation and submitted commit/repository URL.

Keep personal records and credentials out of the repository. Update results.md only with observed outcomes.
