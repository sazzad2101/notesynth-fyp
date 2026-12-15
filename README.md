# NoteSynth

**Large-language-model-based multi-document synthesis for collaborative student note sharing.**

Final Year Project, Asia Pacific University (APU) — Sazzad Bin Azhar (TP080218)
Supervisor: Ts. Dr. Maythem Kamal Abbas Al-Adilee
Second Marker: Dr. Anitha Anandhan

Students in a class share their lecture notes (typed, pasted, or photographed handwriting). NoteSynth merges
everyone's notes for a week into one set of class notes. It keeps every point that any student wrote, **does not
silently "fix" disagreements** (both versions are shown, with how many students support each), keeps private remarks
out of the shared notes, and cites which notes each sentence came from.

## How the synthesis works

```
notes (text / photo / PDF)
   -> normalise -> split into claim units -> remove personal remarks
   -> embed + NLI to find overlap and possible contradictions -> LLM confirms the real disagreements
   -> cite-then-generate: the LLM writes only from numbered claim units
   -> verify: NLI + a second LLM check every sentence; unsupported sentences are withheld
```

The code for this is in `notesynth/pipeline/` (`normalise`, `segment`, `personal`, `embed`, `nli`, `conflict`,
`synthesise`, `verify`). Pipeline code imports nothing from the web layer, so it can be evaluated on its own.
The only files that name an outside AI provider are in `notesynth/adapters/` (DeepSeek by default, Gemini optional).

## What the platform does

- **Roles:** students, class representatives, lecturers (approved per university), and an administrator.
- **Classes by teaching week or by topic.** Notes are shared by default; a student can mark any sentence "Don't share".
- **Disagreement view:** conflicting versions are shown side by side with support counts, never merged silently.
- **Handwriting and figures:** photographed notes are read by an OCR adapter; figures in photos are detected and kept.
- **Lecturer tools:** aggregate class dashboard only (lecturers never read notes), anonymous student questions, live
  questions and check-ins, a topic briefing.
- **Study aids:** NoteGenie, an assistant over the class notes, and downloads as PDF, Word or Markdown files.
- **Accounts and safety:** email confirmation codes, captcha, passkeys, device/session list, manual student
  verification, data export and account deletion, rate limits, a moderation filter for inappropriate questions.
- **Administration:** an admin portal for lecturer approvals, universities, failed emails and bug reports.

## Evaluation (held-out corpus, run 17 Oct 2026)

Plain DeepSeek (one prompt) compared with the NoteSynth pipeline, on a corpus built after the design was frozen:
Computer Networks, 4 weeks, 8 simulated students, 76 facts, 12 planted disagreements, 3 runs per week.

| Measure | Plain DeepSeek | NoteSynth |
|---|---|---|
| Coverage of the 76 facts | 97% | **100%** |
| Sentences adding content no student wrote | 5% | **1%** |
| Personal remarks leaked into class notes | 10% | **0%** |
| Disagreements with both versions kept (of 12) | 0 | **12** |

The corpus is synthetic, so real-note behaviour is checked separately in user testing. The experiments, their outputs
and the frozen corpora are in `Archive/research/` and are written up in `docs/RESEARCH-LOG.md`.

## Tech stack

Python (developed on 3.14), FastAPI + Uvicorn (API), Streamlit (interface), SQLAlchemy (SQLite locally, PostgreSQL on
the server), spaCy, sentence-transformers and a Hugging Face NLI model (inference only), DeepSeek and Gemini behind
adapters, pytest. All libraries are in `requirements.txt`.

## Run it locally (macOS)

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

Create a `.env` file in the project root (it is git-ignored; **never commit it**). Settings used by the app:

| Variable | Purpose |
|---|---|
| `JWT_SECRET` | signing key for logins (any long random string) |
| `DEEPSEEK_API_KEY` / `GEMINI_API_KEY` | key for the LLM that writes and checks the synthesis |
| `LLM_PROVIDER`, `LLM_MODEL`, `GEMINI_MODEL` | which model to use (`deepseek` is the default) |
| `DATABASE_URL` | database; for a local run use `sqlite:///<project>/data/notesynth.db` |
| `MAIL_MODE`, `SMTP_*`, `UI_URL` | optional email sending (otherwise emails are written to `data/outbox`) |
| `CAPTCHA_PROVIDER`, `CAPTCHA_SITE_KEY`, `CAPTCHA_SECRET_KEY` | optional captcha |

Then create the demo class and start both servers:

```bash
python scripts/seed_demo.py                     # demo class: Computer Networks, 8 students
uvicorn notesynth.api.main:app --port 8000 &    # API
streamlit run notesynth/ui/app.py --server.port 8501   # interface -> http://localhost:8501
```

On a Mac, double-clicking `START-NOTESYNTH.command` does all of this (and creates the login key for you).
`SETUP.md` is the full first-time macOS setup guide.

## Tests

```bash
python -m pytest -q tests/        # 431 tests, no AI calls, no cost
```

(`RUN-TESTS.command` does the same by double-click.)

## Repository layout

```
notesynth/pipeline/   the synthesis pipeline (no web imports)
notesynth/adapters/   the only code that names an outside AI provider
notesynth/api/        FastAPI routes
notesynth/services/   accounts, classes, notes, limits, email, moderation, admin, downloads ...
notesynth/ui/         Streamlit interface
scripts/              demo data and utility scripts
tests/                pytest suite
docs/                 research log, feature backlog, email setup notes, pilot test guides
Archive/research/     evaluation corpora, experiments 1-5, final evaluation, technical spikes (evidence for the report)
```

To re-run an experiment from `Archive/research/`, copy its `eval/` or `spikes/` folder back to the project root first
(the scripts expect to sit next to `notesynth/`). Evaluation data and outputs are plain files and can be read as they are.

`.env`, the database, uploads and API keys are never part of this repository.
