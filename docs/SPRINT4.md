# Sprint 4 — what is done and how to check it

Branch `sprint4`, built on `main` as of Dec 19 (Zaineb's Sprint 3 + A10 evaluation).

| Issue | Story | Where |
| --- | --- | --- |
| #26 | Motivation letter | **Letter & CV** page: choose a program, "Generate motivation letter", edit, save (`GeneratedDocument`), export PDF |
| #27 | CV + PDF | Same page, "Generate CV": one editable box per section, add/remove sections, PDF with WeasyPrint |
| #9 | Consent blocks generation | Without the profile's AI-consent box: buttons disabled, a clear message, and the server refuses too |
| #11 | Delete my account | Profile > "Delete my account": list of what goes, password + tick to confirm, everything deleted, logged out |
| #28 | Privacy | Login + ownership on every personal view (404 for others' items), admin staff-only, upload checks, `DEBUG` bug fixed, HTTPS/cookie/HSTS settings |
| #29 | Loading and errors | Spinners on the assistant and the generator; friendly timeout message; 403/404/500 pages in the site layout |
| #30 | Tests | Auth, matches, tracker, permissions, security, generation, demo; `docker compose run --rm test` |
| #31 | Deployment | `Dockerfile`, `scripts/start.sh`, `render.yaml`, `railway.json`, WhiteNoise, gunicorn, `DATABASE_URL` — see `docs/DEPLOY.md` |
| #32 | Demo | `python manage.py seed_demo` (demo@eligo.tn), `docs/DEMO_SCRIPT.md`, `docs/report/development_chapters.md` |

G6 ("editable output for the 5 programs") is covered by `generation/tests.py::test_g6_editable_output_for_every_program`.

## Left for the team (cannot be done from the code)
1. **Deploy**: Render > New > Blueprint > this repo (10 minutes, see `docs/DEPLOY.md`), then tick the checklist there.
2. **Live AI checks** (G4, G5, optional live G6): add `LLM_API_KEY`, set `RAG_MODE=live`, run
   `python -m ai.rag.build_index`, ask the sample questions. Keep `GENERATION_MODE=stub` on a free key.
3. **Report**: the development chapters are in English in `docs/report/`; copy them into the team's report.
4. Close issues #9, #11, #19–#32 on GitHub once the pull requests are merged.
