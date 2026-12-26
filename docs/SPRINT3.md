# Sprint 3 — what is done and how to check it

| Issue | Story | Where | By |
| --- | --- | --- | --- |
| #19 | Start an application, get the checklist | `applications/services.py: start_application`; "Start or continue my application" on the program page, "Start application" on each match card | Zaineb (D2, D3), match-card button Shayma |
| #20 | Tick documents, progress, countdown, status | `/applications/<id>/`: Mark done / Undo, progress bar, countdown for open cycles (`deadline_info`), status buttons | Zaineb (D3) |
| #21 | My applications sorted by deadline | `/applications/` (`dashboard_rows`): nearest deadline first, closed or unknown last | Zaineb (D4) |
| #22 | Email reminders | `python manage.py send_deadline_reminders --days 7 [--dry-run]`; only "Preparing" applications with an open cycle; one email per application per day (`reminder_sent_on`) | Shayma |
| #23 | Ask a question, answer with sources | `/assistant/`, `ChatMessage`; RAG pipeline in `ai/rag/` | Zaineb (D5, D6, A-tasks) |
| #24 | Clear "I don't know" + loading/error | `found=False` shows "I don't know based on the available sources." with no citation; spinner and disabled button while waiting; friendly message on timeout | Shayma (template), Zaineb (unavailable state) |
| #25 | Admin upload + indexing | Admin › Knowledge sources: PDF/TXT, max 10 MB, real-PDF check; indexing on save, "Re-index selected sources" action; deleting removes chunks and file (signal) | Zaineb (A9, D8) |

Evaluation (A10): 19 questions, scorer and results in `ai/rag/` and `ai/data/rag_questions.yaml`.

Deadline rule (`programs/services.py: next_deadline`): only an open cycle has a deadline to count down to;
it is the earliest of the funding and host deadlines, or the next round. The tracker, the dashboard order
and the reminders all use it.
