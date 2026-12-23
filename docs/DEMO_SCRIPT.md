# Demo script: final presentation (issue #32)

Duration: about 10 minutes. Two people: one drives the browser, one speaks.

## Before the presentation
- [ ] Open the deployed site 10 minutes before (the free server sleeps).
- [ ] Run `python manage.py seed_demo` (Render Shell) so the demo data is fresh.
- [ ] Log in once as `demo@eligo.tn` to check the password.
- [ ] Have a second tab logged in as the admin.
- [ ] Have one small PDF ready to upload (a page of an official call, with selectable text).
- [ ] Backup: run locally with `docker compose up` in case the network fails.

The demo student is **Yasmine**, 3rd-year engineering student in data science and AI (SDIA), GPA
14.6/20, French C1, English B2 (IELTS 6.5), 6 months of internship, consent to AI processing ticked.

## 1. The problem (1 min, no screen)
Scholarship rules are spread over long PDFs in several languages. Students do not know which programs
they can apply to, which documents they need, or when the deadlines are.

## 2. Catalogue (1 min), logged out
- **Programs**: filter by country, open *Machine Learning (M.Sc.)*.
- Show the requirements, the documents and the deadline status. Point out the "checked on" date
  and the link to the official source.

## 3. Profile and matches (2 min)
- Log in as `demo@eligo.tn`. Open **Profile**: structured fields (level, GPA, languages,
  certificates), the AI consent box.
- Open **Matches**: two programs eligible, one partially eligible, two not eligible.
- Open a "partially eligible" card: each reason says which rule it comes from, and **what is missing**.
  This is the rule engine (61 criteria), not a guess by an AI.

## 4. Application tracker (2 min)
- On *Machine Learning (M.Sc.)*, click **Start or continue my application**.
- Mark a document done: the progress bar moves. The checklist comes from the official call.
- Show the countdown, then **Applications**: sorted by deadline, the closed one at the bottom, the
  submitted one with its badge.
- Say: a daily command emails a reminder a week before each deadline.

## 5. Assistant (2 min)
- **Assistant**, choose a program, ask: *"What documents do I need for the DAAD scholarship?"*
- Show the sources under the answer (document, page, excerpt).
- Ask something off-topic: *"What is the weather in Tunis?"* The assistant says it does not know,
  with no source, instead of inventing.
- Admin tab: **Knowledge sources > Add**, upload the PDF, **Save**: it is indexed and the chunks are counted.

## 6. Letter and CV (1.5 min)
- **Letter & CV**: the prepared letter for *Machine Learning (M.Sc.)*. Every fact comes from the
  profile; what ELIGO does not know stays in [brackets] for the student.
- Generate a **CV** for another program, edit a line, **Save**, **Export PDF**, open the PDF.
- Untick consent in Profile and try again: generation is blocked with a clear message. Tick it again.

## 7. Privacy and quality (30 s)
- Open another student's application URL: 404. Students cannot open `/admin/`.
- Profile > **Delete my account** removes everything (show the confirmation page, do not confirm).
- Test suite: one command, all tests green (show the terminal or a screenshot).

## Likely questions
| Question | Short answer |
| --- | --- |
| Why not let the AI decide eligibility? | Rules must be exact and explainable; the AI only answers and drafts. |
| Is student data sent to Google? | The assistant sends only public text. Letter generation runs on templates by default; the live mode sends a whitelist of facts, never name, email, birth date or nationality, and only with consent. |
| What if the official rules change? | Admins edit programs and criteria in Django admin, and upload new sources. Every program shows when it was last checked. |
| How do you know the assistant is right? | Each answer cites its sources; below a similarity threshold it answers "I don't know". |
