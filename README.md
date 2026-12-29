# ⚖ LexWarden — AI Contract Review

LexWarden reads a contract (PDF or Word), works out what kind of document it is and whose side you are on, then reviews it clause by clause. It flags risky wording, explains *why it matters in that specific document*, suggests replacement text, and tells you which party each clause favours. You can export the whole review as a PDF.

> **Important:** LexWarden is a first-pass screening tool. It is **not legal advice** and can be wrong or miss things. A qualified lawyer must review the contract and the report before anyone relies on them.

---

## Features

| Feature | What it does |
|---|---|
| **Document profiling** | Detects the document type (Terms of Service, vendor agreement, NDA, employment agreement or other), the parties, the governing law, key figures, and **protections that are missing**. |
| **Type-specific checklists** | Each document type is reviewed against its own lawyer-style checklist (for example residuals and standard exclusions for NDAs, liability carve-outs and SLAs for vendor agreements, notice periods, non-competes and recovery-of-pay clauses for employment agreements). |
| **Side-aware review** | Choose who you act for (customer, vendor, receiving party, disclosing party, employee, employer), or let it decide automatically. |
| **Clause-by-clause analysis** | Each clause gets a risk rating (🔴 RED / 🟡 YELLOW / 🟢 GREEN), an issue title, the exact wording that creates the risk (highlighted), a practical impact, and a ready-to-paste suggested revision. |
| **Who benefits? filter** | Filter clauses by the named party they favour, for example *Favour ApexForge (Provider)*, *Favour User (Customer)* or *Balanced*. |
| **Approved legal sources** | Looks up reference material **only on websites you approve** (no general web search) and cites the sources it used on each clause. |
| **Brief contract summary** | A neutral plain-English summary plus an "at a glance" list (purpose, obligations, money, duration, ending the contract, disputes). A **summary-only** mode is available for a quick read. |
| **PDF export** | Download a formatted report with the summary, overview, every clause, highlighted wording, revisions and sources. Works for new analyses and for reports reopened from History. |
| **Admin (developer) access** | An optional, separate admin login with a read-only view of every user's saved reviews and a record of every sign-in (time, account, result, IP address, browser). Every review the admin opens is written to an audit log. Off unless you configure it. |
| **Ask a question** | After a full review, ask plain-English questions such as "What happens if I resign in my second month?". Answers come only from the clauses of that contract, say so plainly when the contract does not cover the point, and link to the clauses they used. Follow-up questions are understood. |
| **Negotiation emails** | For red and yellow clauses, one click drafts a short, polite email asking the other side to change the clause, using the clause's own wording, the reason it matters and the suggested replacement. You can draft one email for a single clause or one email covering all the red clauses (up to 8), choose a polite or firm tone, edit the text, then copy it or open it in your mail app. |
| **Accounts and History** | Optional login with a user id and password. Logged-in users get every review saved to their account, visible to them and to the service administrator, and can reopen, delete or export them from any device. Guests can still use the tool; their last 20 reviews stay in their own browser. |

---

## How it works

```
Browser UI (frontend/index.html, served by the backend)
   │  POST /api/v1/analyze-contract   (file + document type + side + output mode)
   ▼
FastAPI backend
   ├─ 1. Extract text            PDF / DOCX (OCR fallback for scanned PDFs)
   ├─ 2. Split into clauses      (up to 40 clauses per document)
   ├─ 3. Profile the document    Gemini: type, parties, law, key terms, missing protections, summary
   │      └─ in parallel: Pinecone lookup of the closest generic safe clause for each clause
   ├─ 4. Load reference sources  approved websites only, via Tavily (cached in Turso for 7 days)
   ├─ 5. Review each clause      Gemini, with the profile, the checklist and the sources
   └─ 6. Save the report         Turso (libSQL), under the logged-in user's account (guests are not saved)
```

Two safeguards worth knowing about:

- If Gemini's main model is overloaded, the app retries and switches to a backup model automatically.
- The AI can only cite sources that were actually retrieved. Source ids it invents are discarded.

---

## Tech stack

| Layer | Technology |
|---|---|
| Backend | FastAPI (Python 3.11) |
| AI model | Google Gemini (`google-genai`) |
| Embeddings and vector search | Gemini embeddings + Pinecone (768 dimensions, cosine) |
| Database | Turso / libSQL (`libsql-client`) |
| Approved-site search | Tavily (restricted to a list of domains) |
| PDF reports | ReportLab |
| Document reading | `pypdf`, `python-docx`, Tesseract + Poppler for scanned PDFs |
| Frontend | Single-file HTML, CSS and JavaScript (no build step) |
| Hosting | Docker, designed for Render |

---

## Project structure

```
LexWarden/
├── app/
│   ├── main.py                     # App setup, CORS, startup tasks, /healthz, serves the UI
│   ├── config.py                   # Settings read from environment variables
│   ├── api/endpoints/
│   │   ├── uploads.py              # POST /analyze-contract (the review pipeline)
│   │   ├── reports.py              # A user's saved reports and POST /export-pdf
│   │   ├── ask.py                  # POST /ask (questions about a reviewed contract)
│   │   ├── negotiate.py            # POST /negotiate (draft a change-request email)
│   │   ├── auth.py                 # Sign up, log in, log out, delete account
│   │   └── admin.py                # Admin login and read-only admin views
│   ├── api/deps.py                 # Who is making this request? (login cookie check)
│   ├── api/events.py               # Records sign-in activity
│   ├── data/
│   │   ├── playbooks.py            # ✏️ Review checklists per document type (edit me)
│   │   ├── sources.py              # ✏️ Approved websites for references (edit me)
│   │   └── safe_clauses.py         # The 12 generic safe clauses stored in Pinecone
│   ├── db/
│   │   ├── turso.py                # Turso client, reports table, reference cache
│   │   └── models.py               # Data models for reports
│   └── services/
│       ├── llm_service.py          # Gemini prompts: profiling and clause review
│       ├── vector_service.py       # Embeddings and Pinecone lookup
│       ├── seed_service.py         # Creates and fills the Pinecone index on startup
│       ├── reference_service.py    # Approved-website lookup and caching
│       ├── auth_service.py         # Password hashing and session tokens
│       ├── ocr_service.py          # Text extraction and clause splitting
│       └── pdf_service.py          # PDF report builder
├── frontend/index.html             # The whole web UI
├── frontend/admin.html             # The admin page (at /admin)
├── seed_vectors.py                 # Optional manual seeding (not needed on Render)
├── Dockerfile
├── docker-compose.yaml
├── requirements.txt
└── .env.example
```

---

## Getting started

### 1. Accounts and keys you need

| Service | Needed for | Required? |
|---|---|---|
| [Google AI Studio](https://aistudio.google.com/apikey) | Gemini API key (starts with `AIza`) | **Yes** |
| [Pinecone](https://www.pinecone.io) | Vector search API key | **Yes** |
| [Turso](https://turso.tech) | Database URL and auth token | **Yes** |
| [Tavily](https://tavily.com) | Search restricted to approved websites | Optional (without it, sources are simply left out) |

Get your Turso details with the Turso CLI:

```bash
turso db create lexwarden
turso db show lexwarden --url          # -> TURSO_DATABASE_URL
turso db tokens create lexwarden       # -> TURSO_AUTH_TOKEN
```

### 2. Environment variables

Copy `.env.example` to `.env` (local use) or enter these as environment variables on your host.

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | Yes | Gemini API key |
| `PINECONE_API_KEY` | Yes | Pinecone API key |
| `TURSO_DATABASE_URL` | Yes | Looks like `libsql://your-db-name-yourname.turso.io` |
| `TURSO_AUTH_TOKEN` | Yes | Turso database token |
| `TAVILY_API_KEY` | No | Turns on the approved-websites search |
| `REQUIRE_LOGIN` | No | `true` = nobody can analyse or export without logging in (default `false`: guests allowed) |
| `INVITE_CODE` | No | If set, creating an account requires this code. Share it only with people who should have access. |
| `SESSION_DAYS` | No | How long a login lasts (default `30`) |
| `ADMIN_USER` | No | Admin login id. Admin access is **off** unless this and `ADMIN_PASSWORD` are both set. |
| `ADMIN_PASSWORD` | No | Admin password, **at least 12 characters** (shorter keeps admin switched off). Use a long, unique one and never reuse it. |
| `ADMIN_SESSION_HOURS` | No | How long an admin login lasts (default `8`) |
| `LOGIN_HISTORY_DAYS` | No | Sign-in records older than this are deleted automatically (default `90`) |
| `CLAUSES_PER_REQUEST` | No | How many clauses are reviewed together in one Gemini request (default `6`). Higher uses fewer requests but gives each clause a little less attention. |
| `GEMINI_RPM` | No | Most Gemini requests the app sends per minute to one model (default `12`; the free plan allows 15). Raise it if you are on a paid plan. |
| `PINECONE_INDEX_NAME` | No | Default `lexwarden-safe-clauses` |
| `GEMINI_MODEL` | No | Main Gemini model (use a model name your account supports) |
| `GEMINI_FALLBACK_MODEL` | No | Backup model used when the main one is busy (default `gemini-2.5-flash`) |
| `EMBEDDING_MODEL` | No | Embedding model (default `gemini-embedding-2`) |
| `PORT` | No | Set to `8000` on Render to match the Dockerfile |

> Never commit your `.env` file. It is already listed in `.gitignore`.

### 3. Run locally

```bash
python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt

uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000**. The same server provides the web page and the API.

On first start the app **sets itself up automatically**: it creates the Pinecone index, loads the 12 safe clauses, creates the database tables, and (if `TAVILY_API_KEY` is set) fetches the reference sources. No manual seeding is needed.

For scanned PDFs locally, also install **Tesseract OCR** and **Poppler**. The Docker image already includes both.

### 4. Check that it is healthy

Open `/healthz`. A healthy system looks like this:

```json
{
  "status": "online",
  "database_connected": true,
  "vector_store_ready": true,
  "vector_store_message": "Seeded 12 safe clauses into 'lexwarden-safe-clauses'.",
  "references": { "enabled": true, "message": "ready", "loaded": { "...": 12 } }
}
```

If something is wrong, the message fields say what.

---

## Deploy on Render

1. Push this repository to GitHub.
2. On Render choose **New → Web Service**, connect the repository, and set the runtime to **Docker**. Leave the build and start commands empty (the `Dockerfile` handles both).
3. Add the environment variables from the table above, including `PORT=8000`.
4. Deploy. When the logs show `Application startup complete`, open `https://your-service.onrender.com/healthz`.

The page and the API share one address, so no CORS or address changes are needed.

> **Free plan note:** Render's free tier goes to sleep after about 15 minutes of inactivity. The first request afterwards can take up to a minute. The page shows "API waking up…" and retries on its own.

---

## Using LexWarden

1. **Drop a PDF or DOCX** onto the upload area.
2. Choose the options (all default to automatic):
   - **Document type**: auto-detect, Terms of Service, Vendor / Service agreement, NDA, Employment agreement, or other.
   - **Reviewing on behalf of**: auto, customer / user, vendor / provider, receiving party, disclosing party, employee, or employer.
   - **What do you need?**: *Full review + summary*, *Full review only*, or *Summary only (fastest)*.
3. Click **Analyze**.
4. Read the results:
   - The **summary card** and **document overview** (parties, governing law, key terms, missing protections).
   - The **WHO BENEFITS?** buttons to filter clauses by the party they favour.
   - **Clause cards**, red first. Click a card to see the flagged wording, why it matters, the practical impact, the suggested revision and the sources consulted.
5. Use **💬 Ask a question about this contract** (under the overview) to query the contract. Click one of the suggested questions or type your own. Each answer lists the clauses it is based on, and clicking one jumps to that clause. Questions are not saved with the review.
6. To negotiate, click **✉ Draft one email about all red clauses** above the clause list, or open a red or yellow clause and click **✉ Draft an email asking for this change**. Edit the draft, replace `[Recipient name]` and `[Your name]`, then **Copy email** or **Open in email app**. Use **Write it again** or change the tone for a different version.
7. Click **⬇ Download PDF** for a formatted report. Past reviews can be reopened from the **History** tab and exported too.

**Typical timing:** a few pages usually take 20 to 60 seconds for a full review. *Summary only* is much faster because it skips the per-clause checks.

---

## Accounts and login

Login is optional by default. It gives each person a private History that follows them across devices.

| | Guest (not logged in) | Logged in |
|---|---|---|
| Analyse documents, download PDFs | Yes | Yes |
| Where reviews are kept | Only in that browser (last 20) | In the database, under the account |
| Who can see them | Whoever uses that browser | That account, and the service administrator (see below) |

**How it works**

- Create an account on the page with a **user id** (3 to 32 letters, numbers, `.`, `-` or `_`; not case sensitive) and a **password** (8 to 128 characters).
- The History tab lists the account's saved reviews. Click one to reopen it, use the 🗑 button to delete it, or use **Delete my account** to remove the account and every saved review.
- Other users cannot list, open or delete your reviews, even if they know a review's id. The only exception is the service administrator (see **Admin access**).

**Security measures**

- Passwords are never stored. Only a salted `scrypt` hash is kept.
- The login is a random token in an `HttpOnly`, `SameSite=Lax` cookie (also `Secure` on https). The database stores only a hash of the token, so logging out or deleting an account ends access immediately.
- After 5 wrong passwords an account is locked for 10 minutes. A wrong user id and a wrong password give the same message.
- For a firm: set `REQUIRE_LOGIN=true` and an `INVITE_CODE` so only people you invite can sign up and use the tool.

**Things to know**

- There is **no password reset by email**. An administrator can remove a forgotten account directly in the database. Run all three statements together, otherwise a new account with the same user id would inherit the old reviews:
  ```sql
  DELETE FROM reports  WHERE user_id = 'alice';
  DELETE FROM sessions WHERE user_id = 'alice';
  DELETE FROM users    WHERE user_id = 'alice';
  ```
- Reviews saved **before** accounts existed have no owner and cannot be opened by anyone. To remove them: `DELETE FROM reports WHERE user_id IS NULL;`
- There is no two-factor login and no sharing between accounts. Anyone with database access can read saved reviews, so protect your Turso credentials.

---

## Admin (developer) access

An optional admin area at **`/admin`** lets the person running the service see activity across all users.

**Turn it on** by setting two environment variables on your host (for example Render):

```
ADMIN_USER=your-admin-id
ADMIN_PASSWORD=a-long-unique-password-of-12-or-more-characters
```

Without both (and a password of at least 12 characters), the admin area does not exist: its pages and endpoints answer "not found". Then open `https://your-site/admin` and sign in.

**What the admin can see**

| Tab | Contents |
|---|---|
| Summary numbers | Users, saved reviews, sign-ins and failed logins in the last 24 hours |
| **Users** | Every account: user id, join date, last sign-in, number of reviews, lock status. Buttons jump to that user's reviews or sign-ins. |
| **Reviews** | Every user's saved reviews with the owner. Click one to read it in full (read-only) or download it as a PDF. |
| **Login history** | Every sign-up, login, failed login, lock-out, logout and account deletion with time, account, IP address and browser. Filter by user, event and period. |
| **Admin audit log** | Every admin sign-in and every review the admin has opened, with time, user and IP address. |

**What the admin cannot do:** change or delete anyone's reviews or accounts, or see passwords (only salted hashes exist, and they are never sent to the admin page).

**Safeguards**

- The admin login is completely separate from user accounts. A normal login never gives admin access, and the admin id cannot be registered as a normal user.
- 5 wrong admin passwords lock admin login for 10 minutes. The admin session lasts 8 hours and uses an `HttpOnly`, `SameSite=Strict` cookie.
- Opening a review is recorded in the audit log, which the admin can read. Anyone with database access can also read it.
- Login records are kept for 90 days (`LOGIN_HISTORY_DAYS`). When someone deletes their account, their login records are deleted too, leaving a single "account deleted" line.
- A failed login for a name that is **not** an existing account is recorded without the name that was typed, so a password typed into the id box is never stored.
- Users are told on the sign-up window and in their History tab that the administrator can open stored reviews and see sign-in records.

**Responsible use:** saved reviews contain the full text of contracts, which may be confidential or privileged. Only open a review when you have a real need (support or security), keep the admin password to as few people as possible, and make sure your users' expectations and any legal duties of confidentiality or data protection allow this access.

---

## Customising it for your firm

### Review checklists: `app/data/playbooks.py`

Plain-English lines such as `"Limitation of liability: ..."`. Reword, add or delete lines to match your firm's positions. This is the most effective way to make the output less generic.

### Approved websites: `app/data/sources.py`

The **only** sites the reference search may use. Add or remove domains, and add country-specific legal sites if your contracts fall under another jurisdiction (examples are listed in the file). Saved results refresh weekly, or straight away after you change the list.

### Safe-clause library: `app/data/safe_clauses.py`

The 12 generic reference clauses stored in Pinecone. If you change the embedding model, re-seed so stored and queried vectors match (`python seed_vectors.py`).

### Tuning knobs

| Setting | File | Default |
|---|---|---|
| `MAX_CLAUSES` (clauses reviewed per document; the report shows a notice if more were found) | `app/api/endpoints/uploads.py` | 40 |
| `CONCURRENCY` (Gemini requests running at once) | `app/api/endpoints/uploads.py` | 4 |
| Request limit | `app/api/endpoints/uploads.py` | 10 per minute per client |
| `REFRESH_DAYS`, `RESULTS_PER_TOPIC` | `app/data/sources.py` | 7 days, 2 sources |
| `MAX_PROFILE_CHARS` (text read for profile and summary) | `app/services/llm_service.py` | 150,000 characters |

---

## API reference

Interactive documentation is available at `/docs` when the app is running.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/analyze-contract` | Upload a file (`file`) with optional form fields `doc_type`, `perspective` and `output` (`review_and_summary`, `review` or `summary`). Returns the report. |
| `GET` | `/api/v1/reports` | The logged-in user's saved reviews (latest 100, as short summaries). Login required. |
| `GET` | `/api/v1/reports/{id}` | Open one of your own reviews. Login required. |
| `DELETE` | `/api/v1/reports/{id}` | Delete one of your own reviews. Login required. |
| `POST` | `/api/v1/ask` | Send a report, a `question` and optional recent `history`. Returns an answer, whether the contract covers it, the clause numbers used and a short caveat. Limited to 30 questions per hour per address (login required only if `REQUIRE_LOGIN=true`). |
| `POST` | `/api/v1/negotiate` | Send a report, `clause_numbers` (counted from 1, in document order, red or yellow only, at most 8) and a `tone` (`polite` or `firm`). Returns a `subject` and `body` for one email. Limited to 30 per hour per address (login required only if `REQUIRE_LOGIN=true`). |
| `POST` | `/api/v1/export-pdf` | Send a report as JSON, receive a PDF (login required only if `REQUIRE_LOGIN=true`). |
| `GET` | `/api/v1/auth/me` | Who is logged in, plus what the login screen needs. |
| `POST` | `/api/v1/auth/register` | Create an account (`user_id`, `password`, optional `invite_code`) and log in. |
| `POST` | `/api/v1/auth/login` | Log in with `user_id` and `password`. |
| `POST` | `/api/v1/auth/logout` | Log out. |
| `POST` | `/api/v1/auth/delete-account` | Delete the account and all its reviews (needs the password). |
| `POST` | `/api/v1/admin/login`, `/admin/logout` | Admin sign-in and sign-out (separate from user accounts). |
| `GET` | `/api/v1/admin/stats`, `/users`, `/reviews`, `/reviews/{id}`, `/logins`, `/audit` | Read-only admin views. Admin login required. Opening a review is audited. |
| `GET` | `/healthz` | Health of the database, vector store and reference sources. |

---

## Privacy and data handling

- **Contract text is sent to Google Gemini** for analysis. When you ask a question, or draft an email, the question or the chosen clauses, the reviewed clauses and the document's parties are sent to Gemini too. Questions, answers and email drafts are not stored by the app. Check Google's current terms for the plan you use. For confidential client contracts, use a plan whose data terms allow it.
- **Pinecone** stores the 12 generic safe clauses. For each clause reviewed it receives a numeric embedding vector for lookup, not the clause text.
- **Tavily** receives only fixed topic phrases from the checklists, for example *"Limitation of liability - Vendor / Services / Supply agreement standard contract clause"*. No contract text is ever sent to the search service, and results are limited to the approved domains.
- **Turso** stores user accounts (password hashes only) and, for logged-in users, each finished report, which includes clause text and the analysis. Through the app a report is readable by its owner and by the service administrator (if admin access is switched on), and anyone with access to the database itself can read it, so treat the database as confidential. Reviews run by guests are **not** saved on the server.
- The browser keeps the last 20 reviews of a **guest** in local storage. On a shared computer, log in and use your account instead, and log out when you finish.
- **Sign-in records** (time, account, result, IP address, browser) are stored for `LOGIN_HISTORY_DAYS` days (default 90) and are visible to the administrator. They are deleted with the account.
- The app does not learn from, or train on, the documents you upload.

---

## Limitations

- It is an AI first pass. Always have a lawyer check the contract and the report.
- It does not cite statutes or case law, by design, to avoid invented citations.
- Email drafts are starting points. The AI is told to use only facts from the clause, to leave names as placeholders, and never to mention AI, risk ratings, legal conclusions or threats, but you must read and edit every email before it is sent. They are not legal advice.
- Answers to questions use only the clauses that were reviewed (at most the first 40 of a long document). Annexures and policies a contract refers to but does not include cannot be read, and the answer will say so.
- Only the first 40 clauses of a very long document are reviewed. The summary reads up to about 35 to 40 pages and notes when a document was cut short.
- Reference sources depend on what the approved websites make available and on the search service. Excerpts may not match your jurisdiction, so check each cited source.
- Accounts have no password-reset email, no two-factor login and no sharing between users.
- The PDF uses a standard font. Emoji and non-Latin scripts appear as `?`.
- Scanned documents need OCR and are slower and less accurate than text-based files.

---

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `Pinecone setup problem ... 404 ... not found` | The index does not exist yet. Check `/healthz` (`vector_store_message`). Confirm `PINECONE_API_KEY`, and that `GEMINI_API_KEY` works (seeding needs embeddings). |
| `401 UNAUTHENTICATED / API key not valid` | The Gemini key is wrong or is a different kind of credential. Create a fresh key in Google AI Studio (starts with `AIza`) and make sure the Pinecone key was not pasted into the Gemini field. |
| `503 UNAVAILABLE ... high demand` | Gemini is overloaded. The app retries and uses the backup model. If it persists, wait a few minutes or set a different `GEMINI_MODEL`. |
| `429 ... per minute` | Too many Gemini requests in one minute. The app now batches clauses and holds itself under `GEMINI_RPM`, so this should be rare. Wait a minute and retry, or lower `GEMINI_RPM` / raise `CLAUSES_PER_REQUEST`. |
| `429 ... per day` | The free plan's daily request allowance for that model is used up. Switch `GEMINI_MODEL` to a model with a bigger allowance (see aistudio.google.com/rate-limit), or enable billing. |
| `model not found` | Set `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` or `EMBEDDING_MODEL` to names your account supports. If you change `EMBEDDING_MODEL`, re-seed the index. |
| "API waking up…" then "API unreachable" | Render's free plan is asleep or redeploying. Open `/healthz`, wait up to a minute, and try again. If it never loads, check the Render logs. |
| Page shows `Unexpected token '<' ... is not valid JSON` | An error page came back instead of the result (usually a gateway timeout or a restart). Wait for the deploy to finish and retry with a shorter document. |
| `database_connected: false` | Check `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`. Accounts also stop working (the Log in button is hidden) while the database is offline. |
| "Too many failed attempts. Try again in N minutes" | The account was locked after 5 wrong passwords. Wait for the time shown. |
| Logged out again straight after logging in | The browser is blocking cookies for the site, or the login expired (`SESSION_DAYS`). Allow cookies and log in again. |
| `/admin` says "Admin access is not enabled" | `ADMIN_USER` is not set, or `ADMIN_PASSWORD` is shorter than 12 characters. Set both on the server and redeploy. |
| "Too many failed admin logins" | 5 wrong admin passwords in 10 minutes. Wait 10 minutes. |
| "A valid invite code is required" | `INVITE_CODE` is set. Ask whoever runs the service for the code. |
| `references` shows `off` | `TAVILY_API_KEY` is not set. The review still works, without sources. |
| `references` says searches returned nothing | Check the Tavily key and that the domains in `sources.py` are spelled correctly. |

---

## Disclaimer

LexWarden provides automated, general analysis for screening purposes only. It does not create a lawyer-client relationship and is not a substitute for professional legal advice.
