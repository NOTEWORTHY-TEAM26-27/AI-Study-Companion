# AI Study Companion

AI Study Companion is a Senior Design project focused on developing an AI-powered study tool that uses students' course materials to support personalized learning.

## Team

**NOTEWORTHY – Team 26-27**

| Member | Role |
|---|---|
| Fallou Samb | Product Owner / QA |
| David Huynh | Backend / Scrum Master |
| John Cobio | Backend |
| Sunil Thapa Magar | AI/ML |
| James Nguyen | Frontend |

## Project Goals

The AI Study Companion will explore features such as:

- Importing student study materials
- OneDrive and Canvas integration
- Retrieval-Augmented Generation (RAG)
- OCR for typed and handwritten notes
- AI-generated study questions and quizzes
- Quiz scoring and student progress tracking
- and more...

## Development Workflow

1. Do not develop directly on `main`; it only changes through a Pull Request.
2. Create a branch for your task named `<github-user>/SCRUM-<n>/<short-desc>`,
   for example `DavidHuynh01/SCRUM-62/readme-setup-deploy`.
3. Make and test your changes (see Checks and packaging).
4. Push your branch to GitHub.
5. Open a Pull Request into `main`.
6. Have another team member review the Pull Request (or do it yourself).
7. Merge the Pull Request after review. Staging then deploys on its own (see
   Staging and deploy).

## Project Status

One app runs locally, in Docker, and
on staging at <https://143-244-212-41.sslip.io>. Prototype integration
([SCRUM-56](https://noteworthy-uta.atlassian.net/browse/SCRUM-56)) is still in
progress: the app now has embedding search from the Sprint 1 RAG test (see
Passage search) and the question generator from `research/question_generation`
(see Question generation). The knowledge graph research code is in `research/`
but not used by the app yet.

## Quiz grading and saved progress (SCRUM-81, SCRUM-83)

The page submits answers to the server and restores the last selected PDF and
its saved topic scores after a reload (falling back to the first available PDF
uploaded from that browser). Quizzes and attempts are saved in PostgreSQL when
`DATABASE_URL` is set (Docker Compose and staging; see Database), and otherwise as
JSON files under `DOCUMENTS_DIR/quizzes` and `DOCUMENTS_DIR/attempts`. Both survive
restarts and redeploys. One attempt per browser and issued quiz is
saved atomically. Retrying a submission returns that same result and does not
count it twice. Generate another quiz to make a new attempt.

## Lecture transcripts (SCRUM-217)

The existing upload picker also accepts UTF-8 `.vtt` and `.txt` transcripts, up to
12 MB. Select the uploaded lecture to ask questions or generate a quiz, just as
for a PDF. Answer sources and quiz feedback show the start of the source passage,
such as `lecture, 12:40`, instead of a page. Uploaded files and passage timestamps
survive restarts. The same account ownership checks apply to every file type.

VTT supports cue IDs, multiline captions, speaker/formatting tags and timestamps
with or without hours. Caption fragments are joined through a sentence boundary,
with at most 115 words per passage; the citation is the first cue's time. TXT can
use timestamps at the start of lines, for example `[12:40] Photosynthesis uses
sunlight.` or `1:12:40 Photosynthesis uses sunlight.` Untimed TXT remains usable,
but its source says `lecture, time unavailable`; the app never invents a time.

The recording/transcription task (SCRUM-216) can hand off a saved UTF-8 VTT through
the same `POST /api/upload` JSON contract: `{"name":"lecture.vtt","data":"<base64>"}`.
No audio is transcribed by this endpoint. `POST /api/ask` sources, public quiz
questions and submitted quiz results include `start_seconds` (number or null) and
`citation` for transcripts; they omit `page` and `source_page`. PDF responses keep
their page fields. The question model supplies a passage `source_id`; the server
copies the location from that verified passage, never from a model-supplied time.

### Quiz progress API

Progress uses an anonymous browser ID stored in localStorage, alongside document
IDs and the last selected PDF ID. Scores themselves are stored on the server.
Progress is separate for each browser, not an authenticated account; clearing browser storage loses
that browser's progress identifier. Existing browser-only scores are not
imported, since the server cannot verify them. With student accounts on (see
Student accounts), the session replaces the learner ID, so progress follows the
account instead of the browser. The file store supports one server process; the
PostgreSQL store also works with several.

For frontend and generator integration:

- `POST /api/quiz` with `{"document_id":"..."}` returns `quiz_id` and public
  `questions` (prompt, options/choices, type, topic, source ID/page where present).
  Answer keys and source text/excerpts stay on the server until submission.
- `POST /api/quiz/submit` with `{"quiz_id":"...","learner_id":"...","answers":[0,null,2,1,0]}`
  returns `correct`, `total`, `score` (percent), source-linked `results`, and
  `topic_scores`. IDs are 32 lowercase hexadecimal characters. Use `null` for
  unanswered questions and include one entry per question. Client-supplied keys
  and scores are ignored.
- `GET /api/progress?document_id=...` with the header `X-Learner-Id: ...` returns
  only aggregated `topic_scores`; omit `document_id` for all that browser's PDFs.
  The learner ID goes in the header, not the URL, so it stays out of request logs. It does not
  return attempt bodies or answer keys. It reads the saved attempts without
  blocking a submit; a concurrent new attempt may appear on the next read.
- `GET /api/quiz/<quiz_id>` returns an issued quiz again in the same shape as
  `POST /api/quiz` (`quiz_id`, `document_id`, public `questions`), so a page
  reload does not lose the quiz. Answer keys and excerpts stay on the server.
  No route finds a quiz by document, so keep the quiz ID in the page URL (for
  example `quiz.html?quiz=<quiz_id>`). On reload, a 200 from
  `GET /api/attempts/<quiz_id>` means the quiz was already submitted; a 404 means
  load it here and continue.
- `GET /api/attempts` with the header `X-Learner-Id: ...` returns that browser's
  `attempts`, newest first, each with `quiz_id`, `document_id`, `document_name`
  (`null` if the document is no longer stored), `correct`, `total`, `score` and
  `created_at`.
- `GET /api/attempts/<quiz_id>` with the same header returns one saved attempt,
  exactly as `POST /api/quiz/submit` returned it. Each item in `results` has
  `question_index`, `answer` (as submitted: an option index, a label such as
  `A`, text, or `null`), `correct`, `expected_answer` (text, or a list for
  several blanks), `topic`, `page`, `source_id` and `source_text`. It has no
  question text: also load `GET /api/quiz/<quiz_id>`, match
  `results[i].question_index` to `questions[i]`, and show `answer` through that
  question's `options` (index) or `choices` (label).

The grading function accepts current `options`/`answer_index` questions and the
shared four-format schema in `research/question_generation/validate_questions.py`.
For that schema, submit multiple-choice labels (`A`–`D`), `True`/`False` strings,
and text for blanks and short answers (a list for multiple blanks). Text matching
normalizes Unicode, curly quotes, hyphen and minus characters, case and whitespace,
then compares exactly, so a phone's smart punctuation matches plain typing. Blanks
and short answers also ignore paired surrounding quotes and trailing sentence
punctuation (`. , : ; ?`).
Signs, leading decimal points, internal punctuation, primes and factorial `!` stay
significant: `-1` differs from `1`, `.5` differs from `5`, and `5!` differs from `5`.
This does not award semantic or partial credit or make model calls.

## Student accounts (SCRUM-144, SCRUM-145)

Accounts are off unless `CLASS_CODE` is set. Without it, the app works as described
above, with the anonymous learner ID. With it, students sign up with the class code,
log in, and see only their own documents, quizzes, attempts and scores. The class
code keeps people outside the class from using model credit. This is the API only;
the login and sign-up screens come with SCRUM-146. Until they are merged, leave
`CLASS_CODE` unset on staging: the current page has no login, so with accounts on
every API call returns 401.

Settings, read when the app starts (Compose passes them through from `.env`):

- `CLASS_CODE`: turns accounts on when set and not empty. It must be at least 16
  characters, or startup stops, because wrong codes are cheap to try. Make a random
  one with `python -c "import secrets; print(secrets.token_urlsafe(12))"` (16
  characters). Spaces around it, and around the code a student types, are ignored.
  Keep it commented out in `.env`: the tests expect accounts off, so a shell that
  exports it makes the existing server tests fail.
- `COOKIE_SECURE=1`: adds `Secure` to the login cookie, so browsers send it only over
  HTTPS, and names it `__Host-noteworthy_session` (see Security choices). Set it on
  staging.
- `SESSION_DAYS`: how long a login lasts, in whole days (default 7). Any other value
  stops startup.

Routes (accounts on). Request bodies are JSON, and a POST without
`Content-Type: application/json` returns 415.

- `POST /api/signup` with `{"email":"...","password":"...","class_code":"..."}` returns
  201 `{"email":"..."}` and sets the login cookie, so the student is logged in. The
  email is trimmed and lowercased. It returns 400 for a missing or non-text field, an
  invalid email, or a password shorter than 8 or longer than 1024 characters; 403 for
  a wrong class code (checked first); 409 if the email already has an account; and 413
  for a body over 16 KiB.
- `POST /api/login` with `{"email":"...","password":"..."}` returns 200
  `{"email":"..."}` and sets the cookie. An unknown email and a wrong password both
  return 401 `{"error":"Email or password is not correct."}`. After 5 tries at one
  email within 15 minutes, more tries return 429
  `{"error":"Too many attempts. Try again later."}`, even with the right password,
  until 15 minutes after the first try. A successful login clears the count.
- `POST /api/logout` needs no body (an empty one is fine), but it still needs
  `Content-Type: application/json`; without it the reply is 415 and the session stays.
  It deletes the session and returns 200 `{"status":"logged out"}` with a cookie that
  clears the browser's copy. It also works without a session, so calling it twice is
  fine.
- `GET /api/me` returns 200 `{"email":"..."}` for the logged-in student. Without a
  session it returns 401 `{"error":"Log in to continue."}`, and with accounts off it
  returns 404, so a page can tell whether to show the login screen.

Every other `/api/` route needs the login cookie and returns 401
`{"error":"Log in to continue."}` without it; `X-Learner-Id` alone is not enough. With
a session, the routes return the same shapes as above. The account replaces the
learner ID: `X-Learner-Id` and a submitted `learner_id` are ignored, and the
`learner_id` in a submit response is the account ID. Another student's document,
quiz or attempt returns 404, the same as one that does not exist, and asking about
another student's document never calls the model. The browser sends the cookie with
each same-site request on its own; pages cannot read it. `GET /`, the static pages and
`/health` need no login, so a login page can load.

The current page lists only the `/api/documents` rows whose IDs are saved in the
browser's local storage, and restores the selected PDF from there. With accounts on,
the login screens (SCRUM-146) should show the full list, since the server already
returns only the student's documents. Otherwise a student on a second device, or after
clearing browser storage, sees no documents or scores.

Security choices (for the SCRUM-147 review):

- Passwords are hashed with scrypt (N=16384, r=8, p=5, a random 16-byte salt for each
  account, a 32-byte key). OWASP lists this as equal in cost to its minimum of
  N=2^17, r=8, p=1, with less memory. The parameters are saved with each hash
  (`scrypt$16384$8$5$<salt>$<key>`), so they can be raised later without breaking
  older hashes (hashes made earlier with p=1 still work). One hash takes about 0.2
  seconds and 16 MiB. At most two hashes run at once and other logins and sign-ups
  wait their turn, so hashing never holds more than 32 MiB on the 2 GB Droplet, however
  many requests arrive.
- Login allows 5 tries per email in 15 minutes and returns 429 after that. A try is
  counted before any hashing, so parallel requests cannot get past the limit and
  refused ones cost almost nothing. Unknown emails are counted the same way, so a 429
  does not show which emails have accounts. The counts are in memory (by SHA-256 of
  the email), so a restart clears them.
- Passwords and the class code are compared with `hmac.compare_digest`, as bytes.
- Login gives one message for an unknown email and a wrong password, and an unknown
  email is still checked against a stand-in hash, so the reply time does not show
  which emails have accounts. Sign-up checks the class code before the email, so
  without the code it shows nothing about which emails exist.
- A session is a 256-bit random token from `secrets`. The server stores only its
  SHA-256, so a copy of the session files cannot be used to log in.
- The cookie is `HttpOnly`, `SameSite=Lax` and `Path=/`. It is `noteworthy_session`,
  or with `COOKIE_SECURE=1` it is `__Host-noteworthy_session` and also `Secure`.
  Browsers accept a `__Host-` cookie only from this exact host over HTTPS, so another
  `*.sslip.io` site (anyone can run one) cannot set a cookie for staging that logs a
  student into the other site's account. A request with two session cookies is treated
  as logged out. The cookie lasts `SESSION_DAYS` (7 by default) from login, and using
  it does not extend it. Logout deletes the session on the server.
- POSTs must be JSON. A page on another site cannot send JSON here without a CORS
  preflight, which this server refuses (it answers `OPTIONS` with 501), so it cannot
  make a logged-in student's browser upload, ask, submit, or log in or out. This is
  the main guard, because `SameSite` may count other `*.sslip.io` hosts as the same
  site.

Storage:

- With `DATABASE_URL` set (see Database), accounts and sessions are rows in the
  `accounts` and `sessions` tables. The email column is unique, so each email has one
  account even with several app processes. A session row is keyed by the SHA-256 of
  its token and is deleted with its account.
- Without it, accounts are `DOCUMENTS_DIR/accounts/users/<SHA-256 of the email>.json`
  (account ID, email, password hash and creation time), so an email never becomes a
  file path. Sessions are `DOCUMENTS_DIR/accounts/sessions/<SHA-256 of the token>.json`.
  Writes are atomic, and a lock keeps each email to one account.
- Uploaded documents and issued quizzes save the account ID as `owner`, and attempts
  are saved under the account ID (in `attempts/<account ID>/` without a database).
  With accounts on, a document's ID comes from the account ID and the PDF, so two
  students with the same PDF get separate IDs and files, and a student's re-upload
  keeps its ID.
- Documents and quizzes from before accounts have no owner. Students do not see them;
  they are listed only while accounts are off. To give one to a student, add
  `"owner": "<account ID>"` to its `.json` file and restart the app (for a quiz in
  the database, set its `owner` column). Records with an owner are hidden while
  accounts are off.
- Accounts and sessions sit behind a small store interface (`AccountStore` in
  `noteworthy_app/accounts.py`) with a file version and a PostgreSQL version
  (`noteworthy_app/database.py`). Its docstring lists the record shapes and which
  errors a store must raise. Quizzes and attempts also have a file store and a
  PostgreSQL store with the same methods. Documents are still files.

Limits:

- Login tries are limited per email, not per client: the app sees every request as
  coming from Caddy. So someone who knows a student's email can keep that student from
  logging in by failing 5 logins every 15 minutes.
- Sign-up has no rate limit. A wrong class code is cheap to check, so the code must be
  long and random (see `CLASS_CODE` above).
- No password reset, email check, or way to delete an account.
- Without a database, a lock in the app process keeps emails unique, so run one
  process. With `DATABASE_URL`, the unique email column does this for any number.
- Expired sessions are deleted when they are next used or at logout. In the database,
  each new login also deletes all expired sessions; as files, unused ones stay. Database
  backups and backups of `/data/documents` include password hashes and token hashes,
  but no plain passwords or tokens.
- Turning accounts off after students used them hides their documents, quizzes,
  attempts and topic scores. An anonymous `X-Learner-Id` cannot read or replay an
  account-owned attempt. Turning accounts back on restores access after login.
  Ownership comes from the issued quiz, so keep quiz records with their attempts;
  attempts whose original quiz is missing are hidden because ownership cannot be verified.
- A PDF uploaded by several students is embedded and kept in memory once per student,
  because embedding search keeps vectors by document ID.

## Question generation (SCRUM-84)

`POST /api/quiz` asks the configured model once for three questions of each format
(multiple choice, true/false, fill-in-the-blank, short answer) from up to eight
passages, spread over as many pages as possible, and keeps up to two of each. If
fewer than eight pass, spare questions of any format fill the gap. Passages with a
full statement are sent first; title slides, tables and figure labels only fill the
slots that are left. The generator was adapted from `research/question_generation`.
The server keeps a model question only if:

- its excerpt is copied from a passage it was given, on the page it names (case,
  punctuation, quote style, spacing and words split at a line end are ignored, but
  numbers must keep the PDF's signs and decimal points);
- no earlier question in the quiz uses the same sentence or slide bullet point, and
  no question shows another question's typed answer in its text or options;
- a multiple-choice question has four different options A to D and a letter key;
- a fill-in-the-blank question has at least five words, and a short answer is one
  to four whole words; neither key appears elsewhere in its own question;
- every typed answer (blank or short answer) appears in the PDF sentence exactly as
  grading reads it, so signs and decimal points match the PDF (`-1` is not `1`, and
  `1` is not the `1` in `1.5`).

Questions, options and keys keep the model's text, so symbols such as `10⁻⁶` are
shown as written. Control characters, symbol-font bullets and a leading bullet are
removed, and a question with any other unmapped font symbol is left out.
Multiple-choice options are shuffled so the key is not always the same letter. If the model is unavailable, or
fewer than eight questions pass, the quiz is topped up with up to five cloze
questions from `quiz.py` on sentences the model questions did not use, and no cloze
question shows a fill-in-the-blank or short-answer key, so quizzes still work
without a model. Cloze questions use only full statements: a
sentence or slide bullet point that starts and ends like one, with no link, unmapped
font glyph, unmatched bracket, slide number or cut-off end, and that is not mostly
capitalized words (titles, names) or numbers (tables). A slide label such as `Note:`
is never the key, but a defined term such as `Kernel:` can be. Each quiz costs one
model call; tests use a fake model.

## Local setup

Requires **Python 3.11 or newer**. Check `python3 --version` first; on macOS,
use a newer installed Python if the system version is older than 3.11.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
cp .env.example .env
set -a; source .env; set +a
make run PYTHON=python
```

On Windows, use Git Bash (installed with Git for Windows). The steps are the same
except for the activate path, and `make` is not included, so start the app
directly:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
cp .env.example .env
set -a; source .env; set +a
python -m noteworthy_app.server
```

Open <http://127.0.0.1:8000>. Upload a typed PDF to extract its text and generate
a practice quiz. Answer generation additionally requires Ollama
running at `OLLAMA_URL` with the model named by `OLLAMA_MODEL` available. The
defaults match the existing prototype. Set `AI_PROVIDER=digitalocean` and
`DIGITALOCEAN_API_KEY` to use the hosted model instead (staging does this). An
unavailable model returns HTTP 503; startup, health checks, extraction, quizzes,
and automated tests do not require Ollama, cloud credentials, or student files.

The `.env` file is loaded by the shell commands above, not automatically by the
application. `HOST` and `PORT` control the bind address. The installed command
`noteworthy-app` and `python -m noteworthy_app.server` are equivalent entry points.

## Passage search

Before answering, the app picks the three passages that best match the question
and sends only those to the model. `RETRIEVAL` selects how:

- `keyword` (default for the local app): ranks passages by shared words.
- `embedding` (default in Docker and on staging): ranks passages by meaning with
  the all-MiniLM-L6-v2 model from the Sprint 1 RAG test (`research/rag/`), run
  through `fastembed` on the CPU. It also finds passages that use different
  words than the question. Passage vectors are computed at upload, or on the
  first question after a restart, and kept in memory. On one CPU core this
  takes about 0.08 seconds per passage (115 words), so a 200-passage PDF adds
  about 15 seconds to the upload. Uploading the same PDF again reuses the
  vectors. In our tests memory peaked near 260 MB, plus about 60 MB for each
  other upload running at the same time.

Passages that score below 0.25 are dropped. If none are left, keyword search
picks the passages as before: a question that shares a word with the PDF can
still reach the model, and one that shares no words returns "The PDF does not
say." without a model call. On the 10 questions from Sunil's Sprint 1 RAG test
(Week1_B.pdf, report on Jira under PBI 3), the right page came first for 10 of
10 with embedding search and 6 of 10 with keyword search.

The Docker image includes the search model, so containers never download it.
The local app downloads it (about 90 MB) the first time `RETRIEVAL=embedding` is
used; set `FASTEMBED_CACHE_PATH` to choose where it is kept. If the search model
cannot load, uploads are still saved and questions return HTTP 503.

## Uploaded document storage

`DOCUMENTS_DIR` selects the storage directory, defaulting to `data/documents`
relative to the directory where you start the app. Each successful upload saves
the original `<document-id>.pdf` and a `<document-id>.json` file containing its
display name and extracted passages. The ID is derived from the PDF content;
the uploaded filename is never used as a disk path. Uploading the same PDF again
keeps the same ID and updates its display name. With student accounts on, the ID
also depends on the student's account, so each student has their own copy.
Without a database, account and session files are kept in `accounts/` in the same
directory (see Student accounts). Documents stay files even when `DATABASE_URL` is
set (see Database).

On startup the app restores saved passages into memory, so the document list,
answer, and quiz APIs work after restarting without another upload or text
extraction. Invalid PDFs are rejected before saving. Storage failures return
HTTP 500 without publishing a new document; unreadable or incomplete stored
records are skipped on startup with a warning. Writes replace each file
atomically, with metadata saved last so an interrupted first upload is not
listed as complete. The default `data/` directory is excluded from Git.

This is file storage for one application process. In a container,
`DOCUMENTS_DIR` must point to a writable persistent volume; files in a
disposable container's temporary filesystem will not survive its replacement.
Compose sets it to `/data/documents`, backed by the `documents` volume, so on
the staging Droplet uploads stay in that volume (see `deploy/STAGING.md`).

## Database (SCRUM-225)

When `DATABASE_URL` is set, the app keeps accounts, login sessions, issued quizzes
and quiz attempts in PostgreSQL. Docker Compose and staging set it. Without it (the
local app and `make test`), they stay as files in `DOCUMENTS_DIR`, as before.
Uploaded PDFs and their extracted passages stay as files in `DOCUMENTS_DIR` either
way, on the `documents` Docker volume; moving them is later work.

| Data | With `DATABASE_URL` | Without it |
|---|---|---|
| Accounts and login sessions | `accounts` and `sessions` tables | `DOCUMENTS_DIR/accounts/` |
| Issued quizzes | `quizzes` table | `DOCUMENTS_DIR/quizzes/` |
| Quiz attempts | `attempts` table | `DOCUMENTS_DIR/attempts/` |
| Uploaded PDFs and passages | files in `DOCUMENTS_DIR` | files in `DOCUMENTS_DIR` |

- Compose runs PostgreSQL 16 as the `db` service, keeps its data in the `database`
  volume, and gives the app
  `DATABASE_URL=postgresql://noteworthy:<POSTGRES_PASSWORD>@db:5432/noteworthy`. The
  app starts after the database passes its health check. No database port is
  published, so only the app and `docker compose exec` can reach it.
- `POSTGRES_PASSWORD` is the database password. On laptops it defaults to
  `noteworthy-local` (also in `.env.example`). Staging has no default:
  `scripts/deploy_staging.sh` adds a random one to the server's `.env` on the first
  deploy. Use only letters, digits and hyphens, since it is part of the URL.
  PostgreSQL takes the password only when the `database` volume is created, so
  changing it in `.env` later does not change the database's password (see
  `deploy/STAGING.md`).
- The app creates its tables when it starts (`CREATE TABLE IF NOT EXISTS`); there is
  no separate migration step yet. If the database cannot be reached at startup, the
  app stops with an error. Later database errors return 503 and the app keeps running.
- Each store call opens a short connection, runs one transaction and closes it, with
  at most 10 open at once in each app process. The primary key on learner and quiz
  keeps one attempt per learner and quiz, even when two submits arrive together or
  several app processes run, and the unique email column does the same for accounts.
  Each new login also deletes expired sessions.
- A request waits at most 5 seconds for a free connection, and each query at most 5
  seconds for a lock and 10 seconds in all. Past that the request gets a 503 instead of
  hanging, for example while a `psql` session holds a table lock.
- Existing files are not moved into the database. The quiz attempts saved as files on
  staging before this change were test data; they stay in the `documents` volume,
  unused.
- psycopg (the PostgreSQL driver) is in `requirements.txt`, but the app imports it only
  when `DATABASE_URL` is set.

Local use with Docker Compose (see Docker and Compose):

```bash
docker compose up --build -d --wait
docker compose exec db psql -U noteworthy -d noteworthy -c '\dt'
```

`docker compose down` keeps the database; `docker compose down --volumes` deletes it
along with the uploads.

`make test` needs no database. The PostgreSQL tests run only when `TEST_DATABASE_URL`
is set and psycopg is installed, and are skipped otherwise. Each test class creates its
own schema in that database and drops it at the end. CI runs them against a PostgreSQL
service. To run them on your computer with Docker:

```bash
docker run -d --name noteworthy-test-db -e POSTGRES_PASSWORD=test \
  -p 127.0.0.1:55432:5432 postgres:16-alpine
# The first start runs a setup server that takes no TCP connections; wait for the real one.
until docker exec noteworthy-test-db pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1; do sleep 1; done
TEST_DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/postgres make test PYTHON=python
docker rm -f noteworthy-test-db
```

## Docker and Compose

Requires a running Docker engine and Docker Compose v2 or newer. From the
repository root:

```bash
docker compose up --build -d --wait
docker compose logs -f app
```

Open <http://127.0.0.1:8000>. The app runs as a non-root user, binds to all
interfaces inside the container, and is published only on your computer's
loopback interface. The image checks `/health` without calling Ollama. PDF
extraction and quizzes work without a model service.

Compose mounts the named `documents` volume at `/data/documents`. Uploaded PDFs
and extracted passages survive container recreation and `docker compose down`.
This volume is separate from the local app's `data/documents` directory. Compose
does not copy existing local uploads into it. Compose also starts PostgreSQL (the
`db` service, with its data in the `database` volume), and the app waits until it is
healthy; see Database.

```bash
docker compose up -d --force-recreate --wait   # replace the app, keeping documents
docker compose down                          # stop/remove containers, keeping documents
```

`docker compose down --volumes` deletes the stored uploads and the database. Use
that option only when you intend to reset the data. A Docker volume stays on its
Docker host, so the staging Droplet has its own `documents` and `database` volumes,
separate from the ones on your computer.

Compose automatically reads `.env` for variable substitution. `COMPOSE_PORT`
changes the host port (for example, `COMPOSE_PORT=8080 docker compose up -d`).
The container's internal port remains 8000. `COMPOSE_OLLAMA_URL` controls the
container's model endpoint separately from the local app's `OLLAMA_URL`:

```bash
COMPOSE_OLLAMA_URL=http://host.docker.internal:11434/api/generate docker compose up -d
```

The default reaches Ollama running on the host. Ollama must accept connections
from the Docker network; a service bound only to host loopback may need its
listen address configured. `OLLAMA_MODEL` selects the model as before. No Ollama
container or model download is added by this setup. The host alias is configured
for Docker Desktop and Linux Docker Engine using `host-gateway`.

To build only the runtime image (also usable by SCRUM-59's CI work):

```bash
docker build -t noteworthy-app .
```

The build context includes only application source and required package metadata;
Git history, `.env`, uploads, tests, and development tooling are excluded.

## Staging and deploy

Staging runs at <https://143-244-212-41.sslip.io> on one DigitalOcean Droplet,
using `compose.yaml` plus `compose.staging.yaml` (the app, PostgreSQL, and Caddy
for HTTPS).
`GET /health` should return `{"status": "ok"}`.

- **Automatic:** every merge to `main` deploys staging after CI passes
  (`.github/workflows/deploy-staging.yml`). The "Deploy to staging" run shows in
  the Actions tab, and it can also be started there with Run workflow.
- **By hand:** connect as the `deploy` user and run the deploy script, which
  pulls `main`, rebuilds, restarts, and waits for `/health`:

  ```bash
  ssh deploy@143.244.212.41
  cd ~/noteworthy && ./scripts/deploy_staging.sh
  ```

- **Settings:** the server's `~/noteworthy/.env` (never committed) holds
  `STAGING_HOST`, the model settings (`AI_PROVIDER=digitalocean` and
  `DIGITALOCEAN_API_KEY`), and `POSTGRES_PASSWORD`, which the deploy script adds on
  the first deploy. Staging uses embedding search unless `.env` sets
  `RETRIEVAL=keyword`. Run the deploy script after changing it.
- **Database:** accounts, quizzes and attempts are in the `db` container and its
  `database` volume, so they survive redeploys. The deploy script also installs a
  nightly backup (`scripts/backup_db.sh`, the newest 7 kept in `~/backups`).
- **Logs:** `docker compose -f compose.yaml -f compose.staging.yaml logs --tail=100 app`
  on the server.

First-time server setup, the key for automatic deploys, how to turn automatic
deploys off, and database backups and restores are in `deploy/STAGING.md`.

## Checks and packaging

After setup, these commands work locally and can be used by CI:

```bash
make check PYTHON=python          # Ruff lint/format check and offline unittest suite
make test PYTHON=python           # tests only
make build PYTHON=python          # wheel and source distribution in dist/
```

Without `make` (for example in Git Bash on Windows), run the same checks
directly:

```bash
python -m ruff check . && python -m ruff format --check .
python -m unittest discover -s tests -v
```

Use `make format PYTHON=python` to apply formatting and import fixes. An optional
browser-logic regression test runs with Node.js when installed, and is explicitly
skipped otherwise; Node is not required to run the application. Tests use
synthetic PDFs and a local test model server; they never call Ollama or a hosted
model. The PostgreSQL tests are skipped unless `TEST_DATABASE_URL` is set (see
Database). The wheel includes the HTML, CSS, JavaScript and SVG files in
`noteworthy_app/static/`, so an installed app can run
outside the source checkout. Runtime dependencies are pinned in
`requirements.txt`, and developer tools are pinned in `requirements-dev.txt`.

## Application structure

| Module | Responsibility |
|---|---|
| `noteworthy_app/core.py` | Typed PDF extraction, keyword retrieval, and cited answer prompts |
| `noteworthy_app/search.py` | Passage search setting: keyword or embedding search |
| `noteworthy_app/question_generator.py` | Model questions in four formats, checked against the PDF, with cloze fallback |
| `noteworthy_app/quiz.py` | Five source-traceable multiple-choice cloze questions (fallback) |
| `noteworthy_app/grading.py` | Server-side grading for the current and shared four-format question schemas |
| `noteworthy_app/accounts.py` | Student accounts: class-code sign-up, scrypt password hashes, login sessions, and the account store |
| `noteworthy_app/attempts.py` | Persist and reload issued quizzes and attempts as files; list attempts; summarize saved topic scores |
| `noteworthy_app/database.py` | PostgreSQL versions of the account store and the attempt store, used when `DATABASE_URL` is set |
| `noteworthy_app/models.py` | Ollama and DigitalOcean adapter exposing `generate_answer(prompt) -> str` |
| `noteworthy_app/server.py` | HTTP routes, validation, and in-memory document lookup |
| `noteworthy_app/storage.py` | Save original PDFs and passages; restore documents on startup; report upload time |
| `noteworthy_app/static/` | Pages, styles, scripts and images served by name; `index.html` is the upload, answer, quiz submission, and restored server-score interface |
| `tests/` | Offline extraction, quiz, model adapter, HTTP behavior, and store checks (the PostgreSQL ones need `TEST_DATABASE_URL`) |
| `research/` | Question generation, knowledge graph, and RAG search research scripts (not run by the app) |
| `deploy/`, `scripts/` | Staging server files, the deploy script, backups, and the deploy key setup |

The server accepts an answer generator through `create_server(...)`, so the
model adapter can be swapped. `noteworthy_app/models.py` picks the provider from
`AI_PROVIDER`: `ollama` (default, local) or `digitalocean` (serverless inference,
`DIGITALOCEAN_API_KEY`, optional `DIGITALOCEAN_BASE_URL`, `DIGITALOCEAN_MODEL`,
`DIGITALOCEAN_MAX_TOKENS`, `DIGITALOCEAN_TEMPERATURE` and `DIGITALOCEAN_REASONING_EFFORT`).

With student accounts on, every `/api/` route needs the login cookie (see Student
accounts).

| Route | Behavior |
|---|---|
| `GET /` | Serve the study interface |
| `GET /<name>.html`, `.css`, `.js`, `.svg` | Serve that file from `noteworthy_app/static/`; names use lower-case letters, digits and hyphens only, up to 64 before the extension, and any other path returns 404 |
| `GET /health` | Return `{"status":"ok"}` without calling external services |
| `POST /api/signup` | Accounts on only: accept `email`, `password` and `class_code`; create the account, log in, and return `email` (201) |
| `POST /api/login` | Accounts on only: accept `email` and `password`; log in and return `email` |
| `POST /api/logout` | Accounts on only: delete the session and clear the cookie |
| `GET /api/me` | Accounts on only: return the logged-in student's `email` |
| `GET /api/documents` | List current and restored documents (ID, name, passage count, status, and `uploaded_at`, the time the PDF was last saved as ISO 8601 UTC, or `null` if the PDF is missing) from the configured storage directory |
| `POST /api/upload` | Accept `name` and base64 PDF `data`; return document ID, name, passage count, status, and `uploaded_at` |
| `POST /api/ask` | Accept `document_id` and `question`; return answer and source passages |
| `POST /api/quiz` | Accept `document_id`; return `quiz_id` and up to eight public questions (type, prompt, options or choices, source IDs/pages), without answer keys or excerpts |
| `POST /api/quiz/submit` | Accept `quiz_id`, `learner_id` (the session when accounts are on), and `answers`; grade and persist one attempt, then return scores and source-linked feedback |
| `GET /api/progress` | Accept the `X-Learner-Id` header (the session when accounts are on) and an optional `document_id` query parameter; return only aggregated `topic_scores` |
| `GET /api/quiz/<quiz_id>` | Return an issued quiz again (`quiz_id`, `document_id`, public questions), without answer keys or excerpts |
| `GET /api/attempts` | Accept the `X-Learner-Id` header (the session when accounts are on); list that learner's attempts, newest first, with quiz and document IDs, document name, score, and date |
| `GET /api/attempts/<quiz_id>` | Accept the `X-Learner-Id` header (the session when accounts are on); return one saved attempt, the same as the submit response |

The PDF limit is 12 MiB. Invalid JSON and fields return 400, missing routes,
documents, quizzes or attempts return 404, oversized uploads return 413, storage
failures return 500, and model failures or unreadable saved quizzes and attempts
return 503. With student accounts on, a missing or expired session returns 401, a
wrong class code 403, an email that already has an account 409, a POST without a
JSON content type 415, and too many login tries 429; another student's documents,
quizzes and attempts return 404.

## Prototype limits

This is a development baseline. Without student accounts, documents are shared
within one server instance and persist in its configured storage directory, along
with quiz attempts and scores. Browser local storage contains identifiers and selection metadata.
When the page opens it lists that browser's uploaded documents (Ready), restores
the selected PDF, and loads its server-side scores. An upload in progress shows
Processing, and a failed upload shows Failed
with the reason until the page is reloaded. The page checks the file type and
the 12 MB limit before uploading. Without `CLASS_CODE` the API is shared by
everyone who can reach it; with it, each student logs in and sees only their own
data (see Student accounts). The login screens, OCR, and OneDrive/Canvas import
are not built yet, and uploaded PDFs are not in the database yet. The app has embedding search and four-format model questions, with
the cloze quiz as fallback; the knowledge graph research is not in the app yet.

Sprint 2 work under SCRUM-11:

- Done: DigitalOcean account (SCRUM-57), Docker and Compose (SCRUM-58), CI
  (SCRUM-59), staging (SCRUM-61), setup and deploy docs (SCRUM-62), and deploy on
  merge (SCRUM-79).
- In review: hosted model switching (SCRUM-60), merged; confirmed once the model
  key is set on staging.
- Open: remaining prototype integration (SCRUM-56, John).

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request. Its
`repository-check` job installs the pinned dependencies, checks Ruff lint and
formatting, runs the unittest suite, and builds the Docker image. The suite runs with
`TEST_DATABASE_URL` pointing at a `postgres:16-alpine` service container that lives
only for the job, so the PostgreSQL tests run too. Python
3.14.7 matches the runtime image; Node 24 is installed so the browser-logic test
runs in CI rather than being skipped. Pip downloads are cached using both
requirements files as the cache key inputs.

The workflow needs no cloud credentials or running Ollama service. It builds the
image locally on the runner without publishing it or deploying anything. To
require CI before merging, select `repository-check` as a required status check
in the ruleset for `main`.

`.github/workflows/deploy-staging.yml` deploys staging after CI passes on a push
to `main` (SCRUM-79); see Staging and deploy.
