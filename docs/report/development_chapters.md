# ELIGO — Development chapters

*Draft for the project report. Figures are those of the code at the end of Sprint 4.*

---

## Chapter 4 — Architecture and technical choices

### 4.1 Overall architecture
ELIGO is a server-rendered Django web application. The code is split in two poles that meet at a
fixed contract agreed at gate G1:

- The **Development pole** owns the Django apps (accounts, profiles, programs, matching, applications,
  assistant, generation): models, views, templates, permissions.
- The **Data & AI pole** owns the `ai/` package: the eligibility engine, the RAG assistant and the
  letter/CV generator. Django views call it and never re-implement its logic.

The contract is four functions with frozen signatures and output shapes (`ai/types.py`):

| Function | Returns | Used by |
| --- | --- | --- |
| `evaluate_match(profile, program)` | status, score 0–100, reasons, missing items | Matches page |
| `answer_question(question, program_id)` | answer, citations, found | Assistant |
| `generate_letter(profile, program)` | text | Letter page |
| `generate_cv(profile, program)` | sections (title, lines) | CV page |

Profiles and programs cross the boundary as plain dictionaries (`profile_to_dict`,
`build_program_dict`), so the `ai/` package can be tested without a database. A contract test
(`ai/tests/test_contract.py`) fails if a signature or a shape changes.

### 4.2 Technology stack
| Layer | Choice | Reason |
| --- | --- | --- |
| Web framework | Django 6.1 | Admin, auth, ORM and forms out of the box; the admin covers the back office |
| Database | PostgreSQL 16 + pgvector | One database for relational data and embeddings |
| Front end | Bootstrap 5, HTMX | Server-rendered pages, no JavaScript framework |
| Embeddings / LLM | Gemini `gemini-embedding-001`, `gemini-3.5-flash-lite` | Multilingual (FR/EN), free tier, no local GPU |
| PDF | WeasyPrint | HTML/CSS templates to PDF, same styling as the site |
| Deployment | Docker, gunicorn, WhiteNoise, Render | One image for development, tests and production |

### 4.3 Data model
The main entities are:

- `User` (email login, role student/admin) and `Profile` (one per user) with `Education` and
  `LanguageSkill` rows. Profile fields follow the data dictionary v0.6; "unknown" (`None`) is kept
  distinct from "no" (`False`), because the engine must not treat a missing answer as a negative one.
- `FundingScheme` → `Program` → `EligibilityCriterion` and `RequiredDocument`. Criteria can apply to a
  whole scheme or to one program; documents too.
- `Application` (user × program, status) with `ChecklistItem` rows copied from the required documents
  when the application starts, so later catalogue edits do not change a student's checklist.
- `ChatMessage` (question, answer, citations), `KnowledgeSource` (uploaded file, indexing status)
  and the `rag_chunk` table (text, page, embedding vector).
- `GeneratedDocument` (letter text or CV sections, editable).

---

## Chapter 5 — Implementation

### 5.1 Sprint 1 — Accounts and profile
Email-based registration and login replace Django's username. The profile form is grouped in
sections (identity, studies, degrees, marks, experience, goals) with formsets for education and
languages. The AI-consent box is unticked by default and can be changed at any time.

### 5.2 Sprint 2 — Catalogue and eligibility
`load_programs` imports the Data & AI pole's files (5 schemes, 5 programs, 61 criteria, 39 required documents taken from the official sources) and can be
re-run safely. The matches page evaluates every program for the student and groups them by scheme.

The eligibility engine (`ai/matching/`) evaluates each criterion with an operator (`eq`, `neq`,
`in`, `not_in`, `gte`, `lte`, `between`, `contains`…), with ordered scales for degree levels and CEFR
levels. Each criterion has a strength, *hard*, *as a rule* or *soft* (weights 3, 2 and 1 in the
score): a failed *hard* criterion makes the program not eligible, a failed *as a rule* criterion
makes it partially eligible, and a failed *soft* criterion only lowers the score.
A criterion that cannot be evaluated because a profile field is empty produces a **missing item**
("we need your … to check this requirement") instead of a failure. The result is one of
*eligible*, *partially eligible* or *not eligible*, with the reasons and their source (scheme or
program rule). The G3 test suite fixes 46 profile/program cases with their expected status.

### 5.3 Sprint 3 — Applications and assistant
**Application tracker.** "Start or continue my application" creates the application and copies the
scheme and program documents into its checklist in one transaction; calling it again reuses the
application and only adds documents created since, without touching ticked items. On the tracker the
student marks documents done or undoes them, sees the progress bar and changes the status. The
deadline comes from one function, `next_deadline()`: only an open cycle has one, the earliest of the
funding and host deadlines or the next round; otherwise the cycle message is shown instead of a
countdown. The applications dashboard is sorted by that deadline, closed and unknown ones last.

**Reminders.** `send_deadline_reminders --days N` emails students whose deadline falls within N
days. Only applications in *Preparing* are reminded, and `reminder_sent_on` prevents a second email
the same day, so the command can safely run from a daily cron job.

**RAG assistant.** Official sources (PDFs and pages) are split into 900-character chunks with
150 characters of overlap, embedded and stored in pgvector. A question is embedded, the closest
chunks are retrieved (top 5, optionally filtered by program), and the LLM answers only from them,
citing document, page and URL. Below a similarity threshold, or when the model finds no answer in the
context, the page shows "I don't know based on the available sources" with no citation. Only
public text and the question are sent to the LLM.

**Admin upload.** Admins upload a PDF or TXT file (checked by extension, size ≤ 10 MB and file
signature); saving it indexes it: `index_source()` extracts the pages, chunks and embeds them, and
re-indexing replaces the chunks. A "Re-index" action covers several sources, and deleting a source
removes its chunks and its file through a signal. Errors (scanned PDF without text, provider
failure) are stored on the source and shown to the admin.

**Evaluation.** An evaluation set of 19 questions with a scorer measures the assistant; the prompt
rules were adjusted in three rounds (scope notes, document labels, group-specific rules) and the
results are kept with the code.

### 5.4 Sprint 4 — Generation, privacy, quality, deployment
**Letter and CV.** The CV is built only from profile facts (education, marks, languages with
certificates, experience, awards, interests). The line for the program's language of instruction is
marked, and the summary names the target program. The letter follows a fixed structure (who I am,
what I studied, experience, why this program, closing). Whatever the profile does not contain stays
as a **[bracketed placeholder]**, so the generator never invents a project or an employer. Both
documents are editable (one text area per CV section), saved as `GeneratedDocument`, and exported to
PDF with WeasyPrint. Generation is refused with a clear message when the consent box is unticked.

A *live* mode lets the LLM write the letter body and the CV summary from the same facts. Only
a whitelist of fields can reach it (`GENERATION_INPUT`); name, email, birth date, nationality,
residence and past rejections never do. Live generation is a separate switch (`GENERATION_MODE`),
off by default, because free-tier prompts may be used by the provider.

**Account deletion.** A confirmation page lists what will be deleted and asks for the password; the
account, profile, applications, chat history and documents are removed (database cascade) and the
user is logged out.

**Error handling.** AI calls show a loading state; a timeout or provider error shows a friendly
message, never a stack trace. 403, 404 and 500 pages use the site layout (the 500 page is rendered
without database access so it cannot fail again).

---

## Chapter 6 — Security and privacy

| Measure | Implementation |
| --- | --- |
| Authentication on every personal page | `@login_required` on profile, matches, applications, assistant, documents, account deletion |
| Ownership | Every object is fetched with `user=request.user`; another student's object returns 404 (not 403, which would reveal that it exists) |
| Admin | Requires `is_staff`; students are redirected to the admin login |
| Uploads | Extension whitelist (PDF, TXT), 10 MB limit, PDF signature check, binary check for text files |
| Secrets | Read from environment variables; the app refuses to start in production with a development key |
| Production | `DEBUG` off by default; HTTPS redirect, secure cookies, HSTS, `nosniff`, `X-Frame-Options: DENY` |
| Personal data and AI | Consent required for generation; field whitelist; the assistant never receives profile data |
| Right to erasure | Self-service account deletion |

A configuration bug was found during the Sprint 4 audit: `DEBUG` was read as the text `"False"`,
which Python treats as true, so setting `DJANGO_DEBUG=False` would have left debug pages on in
production. It is now parsed as a boolean and covered by a test that loads the production settings
in a separate process.

---

## Chapter 7 — Testing

The suite runs with one command (`pytest`, or `docker compose run --rm test` in Docker) and contains
**499 tests**, all passing.

| Area | What is tested |
| --- | --- |
| AI contract | Signatures and output shapes of the four functions |
| Eligibility engine | Operators, scoring, missing items, the 46 G3 cases |
| RAG | Extraction, chunking, retrieval filters, prompt rules, citations, "I don't know" state, indexing, evaluation scorer |
| Generation | Facts used, placeholders, identity data never sent, live mode mocked, consent |
| Authentication | Register, duplicate email, weak password, login, logout (POST only), password reset |
| Matches | Login required, incomplete-profile message, statuses, isolation between students |
| Tracker | Start twice, tick/untick, ownership, countdown, closed state, status change, dashboard order, reminders |
| Permissions | Every personal URL without login; every owned object as another student (404); admin as student |
| Security | 404/500 pages, production settings, upload validation |
| Demo | The demo account is complete and every page opens |

External services are never called in tests: the LLM and embeddings are replaced by fakes, and the
assistant runs in stub mode.

---

## Chapter 8 — Deployment

The same Docker image runs in development, tests and production. The production start script
applies the migrations, loads the programs, recreates the demo account and starts gunicorn; static
files are collected at build time and served by WhiteNoise. A Render Blueprint (`render.yaml`)
creates the PostgreSQL database and the web service with a generated secret key; a Railway
configuration is provided as an alternative. The procedure and the post-deployment checklist are in
`docs/DEPLOY.md`.

### Limits and future work
- The live assistant and live generation need a paid API key for production use with real students.
- The catalogue has 5 programs and few required documents per program; the Data & AI pole's
  pipeline can add more without code changes.
- On the free hosting plan, uploaded files are lost on redeploy (their indexed chunks are kept).
- Possible next steps: French interface, email verification at sign-up, more schemes, a mobile layout
  for the tracker.
