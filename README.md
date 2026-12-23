# ELIGO

ELIGO helps Tunisian students find study and research opportunities abroad (DAAD, Campus France Eiffel,
Stipendium Hungaricum), check their eligibility, prepare their application and ask questions about the
official documents.

| Feature | Where |
| --- | --- |
| Account, profile, AI consent, account deletion | `accounts/`, `profiles/` |
| Program catalogue (5 programs, 61 criteria, 39 documents) | `programs/`, `python manage.py load_programs` |
| Eligibility matches with reasons and missing items | `matching/`, `ai/matching/` |
| Applications: checklist, progress, deadline countdown, status, reminders | `applications/` |
| Assistant: answers with sources (RAG, pgvector) | `assistant/`, `ai/rag/` |
| Motivation letter and CV, editable, PDF export | `generation/`, `ai/generation.py` |

Stack: Django 6.1, PostgreSQL 16 + pgvector, Bootstrap 5 + HTMX, Gemini (embeddings and LLM), WeasyPrint.

## Run locally (Docker)
```
cp .env.example .env
docker compose up --build                  # http://localhost:8000
docker compose exec web python manage.py load_programs
docker compose exec web python manage.py seed_demo          # demo@eligo.tn / Eligo-demo-2026
docker compose exec web python manage.py createsuperuser
```

## Run locally (without Docker)
PostgreSQL 16 with pgvector must be running. In `.env`, set `DB_HOST=localhost`.
WeasyPrint needs Pango (`apt install libpango-1.0-0 libpangoft2-1.0-0`, on macOS `brew install pango`).
```
pip install -r requirements-dev.txt
python manage.py migrate && python manage.py load_programs && python manage.py seed_demo
python manage.py runserver
```

## Tests
```
docker compose run --rm test        # whole suite in Docker, one command
pytest                              # same, without Docker
```

## Useful commands
| Command | What it does |
| --- | --- |
| `python manage.py load_programs` | Loads the 5 programs, criteria and documents (safe to re-run) |
| `python manage.py seed_demo` | Creates or resets the demo student |
| `python manage.py send_deadline_reminders --days 7` | Emails students whose deadline is close (run daily) |
| `python -m ai.rag.build_index` | Indexes the prepared sources (needs `RAG_MODE=live` and `LLM_API_KEY`) |

## AI modes
Everything works without an API key: `RAG_MODE=stub` and `GENERATION_MODE=stub` are the defaults.
- `RAG_MODE=live`: real answers from the indexed documents (only public text goes to Gemini).
- `GENERATION_MODE=live`: the LLM writes the letter. It sends profile facts (never name, email, birth
  date or nationality), only for students who ticked the consent box. Use it only with a paid key.

## Docs
- [Deployment](docs/DEPLOY.md) · [Demo script](docs/DEMO_SCRIPT.md)
- [Sprint 3](docs/SPRINT3.md) · [Sprint 4](docs/SPRINT4.md)
- [Report: development chapters](docs/report/development_chapters.md)
- [AI package](docs/ai/README.md) · [Data dictionary](docs/ELIGO_data_dictionary_v0_6%20(1).yaml)
