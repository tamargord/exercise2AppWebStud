# Results and conclusion

Revision: 14 November 2026. Status: locally verified prototype and design package; external acceptance remains open.

The project now provides a coherent design for all five requested teaching capabilities. Attendance remains the primary feature, with persistent records and a spreadsheet-compatible CSV. Students can send comments during or after class and prepare disconnected drafts. Lecturers can write lesson-specific polls. Recording transcripts and homework submissions produce saved LLM prompts, with optional automatic generation and manual prompt/result composition. Homework comparisons are limited to consenting peers in the same assignment.

The design package includes a Statement of Work, SRS, use cases/client stories, component and class/data diagrams, sequence diagrams and a testing strategy tied to implemented classes. This addresses the assignment's emphasis on design rather than only code.

## Observed local results

| Check | Outcome |
| --- | --- |
| Behavior suite | 47 tests passed (39 baseline tests plus 8 new integration tests) |
| Attendance Edge workflow | Passed login, session creation, location, check-in, duplicates, table/export, closure and class management |
| Random quiz Edge workflow | Passed live waiting room, shared questions, single submission, live totals and score reveal |
| Saved-summary Edge workflow | Passed navigation, source/video/timestamps, self-check content and mobile widths |
| New teaching Edge workflow | Passed custom ungraded poll, new transcript prompt, result import/publication, private homework review and mobile widths |
| Disconnected feedback | With browser network actually disabled, cached composer reloaded, saved draft survived reload and failed delivery, then sent once on reconnection |
| Visual review | Mobile homework/offline and desktop review screenshots inspected; no document-level overflow at checked 320px/390px widths |
| AI provider adapter | Fake HTTP responses tested; real account/model access and output quality not established |

All verification used temporary databases and synthetic input. Imported summary/review fixtures were labeled as test fixtures. No real students' work was sent to an external provider during this change. No classroom demonstration or course submission has been performed by the coding agent.

## Limitations and remaining acceptance

- Rehearse a physical smartphone over the actual HTTPS classroom connection, including location permission and airplane-mode recovery.
- Open the downloaded CSV in the intended spreadsheet program and preserve identifiers as text.
- Evaluate an actual LLM with a representative recording transcript and two consenting homework samples; compare output with the source and rubric and record corrections.
- Perform the ten-minute in-class demonstration and submit the repository through the course form.
- Attendance is self-reported; browser/GPS checks do not establish identity or physical presence. The app is a demonstration server, not production hosting.
- New recording summaries use exported transcripts, not raw video ingestion. Peer sharing uses bounded excerpts and saved snapshots; sharing changes cannot erase earlier prompts or external copies.

The main engineering result is a small composed application whose requirements, classes, workflows and verification can be inspected together. Final assignment completion depends on the real-service, device and classroom evidence above. Add observed dates and outcomes here after performing them; do not mark them complete based on local tests.
