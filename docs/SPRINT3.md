# Sprint 3 — what is done and how to check it

Branch `sprint3`, built on `zaineb/sprint3-rag` (which already contains `sprint3-v1`).

| Issue | Story | Where |
| --- | --- | --- |
| #19 | Start an application, get the checklist | `applications/services.py: start_application`; "Start application" button on the program page and on each match card; "Open my application" once started |
| #20 | Tick documents, progress, countdown, status | `/applications/<id>/`: HTMX tick (falls back to a normal POST), progress bar, "N days left" / "Deadline today" / "Closed", Preparing / Submitted / Result received buttons |
| #21 | My applications sorted by deadline | `/applications/`: nearest deadline first, then unknown, then closed; status, progress bar, days left; own applications only |
| #22 | Email reminders | `python manage.py send_deadline_reminders --days 7 [--dry-run]`; only "Preparing" applications, one email per application per day (`reminder_sent_on`) |
| #23 | Ask a question, answer with sources | `/assistant/` (Zaineb, D5/D6); citations link to the source with page and excerpt; messages stored in `ChatMessage` |
| #24 | Clear "I don't know" + loading/error | `found=False` shows "I don't know based on the available sources." with no citation; spinner and disabled button while waiting; friendly message on timeout or provider error |
| #25 | Admin upload + indexing | Admin › Knowledge sources: PDF/TXT/MD only, max 10 MB, real-PDF check; "Save and index" button and "Index selected sources" action; deleting a source removes its chunks and file; `ai/rag/indexing.py: index_source()` |

Deadline used everywhere: `Program.next_deadline()` — next round still ahead, otherwise the earliest of the funding and host deadlines (same rule as `cycle_status()`).

## Run
```
cp .env.example .env          # set DB_HOST=localhost if Postgres is not in Docker
docker compose up --build     # or: python manage.py migrate && python manage.py runserver
python manage.py load_programs
python manage.py createsuperuser
pytest                        # 408 tests, pytest.ini sets DJANGO_SETTINGS_MODULE
```

## Still needs a live check (G4 / G5)
The stub mode is the default, so the whole flow works without an API key. To pass G4 and G5:
1. Set `RAG_MODE=live` and `LLM_API_KEY` in `.env`.
2. `python -m ai.rag.build_index` to index the prepared sources.
3. Ask the 5 sample questions from `ai/data/rag_questions.yaml` on `/assistant/`.
4. Upload one PDF in the admin, click "Save and index", and ask a question it answers.
