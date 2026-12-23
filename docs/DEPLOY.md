# Deploying ELIGO (issue #31)

The app ships as one Docker image. On start, `scripts/start.sh` runs the migrations, loads the
5 programs, (re)creates the demo account, then starts gunicorn. Static files are collected at build
time and served by WhiteNoise.

## Option A: Render (recommended, free plan)
1. Push the repository to GitHub.
2. On https://dashboard.render.com: **New > Blueprint**, pick the repository. Render reads `render.yaml`
   and creates the PostgreSQL database `eligo-db` and the web service `eligo`.
3. Wait for the first deploy (about 5 minutes). The site is at `https://eligo-XXXX.onrender.com`.
4. In the `eligo` service > **Environment**, read the generated `DEMO_PASSWORD` (the demo account's password).
5. Create an admin: service > **Shell**: `python manage.py createsuperuser`.

What the blueprint sets: `DATABASE_URL`, a random `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, the AI
settings in stub mode. `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` are filled automatically from
`RENDER_EXTERNAL_HOSTNAME`.

To turn on the real assistant: set `LLM_API_KEY` and `RAG_MODE=live`, redeploy, then in the Shell run
`python -m ai.rag.build_index` once.

Free plan limits: the service sleeps after 15 minutes without traffic (first request then takes
~1 minute: open the site before the presentation), and the disk is wiped on each deploy. Uploaded
source files are lost then, but their indexed chunks stay in the database.

## Option B: Railway
1. https://railway.com: **New Project > Deploy from GitHub repo**. `railway.json` tells it to build
   the Dockerfile and run `scripts/start.sh`.
2. **New > Database > PostgreSQL** in the same project (for the live assistant, use the
   "pgvector" template instead).
3. In the web service > **Variables**: add `DATABASE_URL=${{Postgres.DATABASE_URL}}`,
   `DJANGO_SECRET_KEY` (a long random string), `DJANGO_DEBUG=False`,
   `ALLOWED_HOSTS=<your-app>.up.railway.app`, `CSRF_TRUSTED_ORIGINS=https://<your-app>.up.railway.app`,
   `DEMO_PASSWORD`.
4. **Settings > Networking > Generate Domain**.

## Checklist after deploying (the "full flow works" criterion)
- [ ] Home and Programs pages load with styles; the 5 programs are listed
- [ ] Log in as `demo@eligo.tn`; Matches shows eligible and not-eligible programs
- [ ] Applications: tick a document, the progress bar moves; change the status
- [ ] Assistant: ask a question, an answer with sources appears
- [ ] Letter & CV: generate a CV, edit a line, save, export PDF
- [ ] `/nothing-here/` shows the ELIGO 404 page; a student cannot open `/admin/`

## Production settings in short
| Variable | Production value |
| --- | --- |
| `DJANGO_DEBUG` | `False` (also the default when unset) |
| `DJANGO_SECRET_KEY` | long random value; the app refuses to start with a `django-insecure` key |
| `DATABASE_URL` | given by Render / Railway |
| `SECURE_SSL_REDIRECT` | `True` by default; HTTPS-only cookies, HSTS, nosniff, DENY framing are on |
| `SEED_DEMO` | `true` by default; set `false` to stop resetting the demo account on each start |
| `EMAIL_*` | SMTP settings for reminders and password reset (console output if unset) |

Reminders: add a daily cron job (Render "Cron Job" service, same image) with the command
`python manage.py send_deadline_reminders --days 7`.
