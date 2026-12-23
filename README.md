# ⚖ LexWarden — AI Contract Review

LexWarden reads a contract (PDF or Word), works out what kind of document it is and whose side you are on, then reviews it clause by clause. It flags risky wording, explains *why it matters in that specific document*, suggests replacement text, and tells you which party each clause favours. You can export the whole review as a PDF.

> **Important:** LexWarden is a first-pass screening tool. It is **not legal advice** and can be wrong or miss things. A qualified lawyer must review the contract and the report before anyone relies on them.

---

## Features

| Feature | What it does |
|---|---|
| **Document profiling** | Detects the document type (Terms of Service, vendor agreement, NDA or other), the parties, the governing law, key figures, and **protections that are missing**. |
| **Type-specific checklists** | Each document type is reviewed against its own lawyer-style checklist (for example residuals and standard exclusions for NDAs, liability carve-outs and SLAs for vendor agreements). |
| **Side-aware review** | Choose who you act for (customer, vendor, receiving party, disclosing party), or let it decide automatically. |
| **Clause-by-clause analysis** | Each clause gets a risk rating (🔴 RED / 🟡 YELLOW / 🟢 GREEN), an issue title, the exact wording that creates the risk (highlighted), a practical impact, and a ready-to-paste suggested revision. |
| **Who benefits? filter** | Filter clauses by the named party they favour, for example *Favour ApexForge (Provider)*, *Favour User (Customer)* or *Balanced*. |
| **Approved legal sources** | Looks up reference material **only on websites you approve** (no general web search) and cites the sources it used on each clause. |
| **Brief contract summary** | A neutral plain-English summary plus an "at a glance" list (purpose, obligations, money, duration, ending the contract, disputes). A **summary-only** mode is available for a quick read. |
| **PDF export** | Download a formatted report with the summary, overview, every clause, highlighted wording, revisions and sources. Works for new analyses and for reports reopened from History. |
| **History** | The last 20 reviews are kept in the browser; every report is also saved in Turso. |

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
   └─ 6. Save the report         Turso (libSQL)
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
│   │   └── reports.py              # Saved reports and POST /export-pdf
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
│       ├── ocr_service.py          # Text extraction and clause splitting
│       └── pdf_service.py          # PDF report builder
├── frontend/index.html             # The whole web UI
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
   - **Document type**: auto-detect, Terms of Service, Vendor / Service agreement, NDA, or other.
   - **Reviewing on behalf of**: auto, customer / user, vendor / provider, receiving party, or disclosing party.
   - **What do you need?**: *Full review + summary*, *Full review only*, or *Summary only (fastest)*.
3. Click **Analyze**.
4. Read the results:
   - The **summary card** and **document overview** (parties, governing law, key terms, missing protections).
   - The **WHO BENEFITS?** buttons to filter clauses by the party they favour.
   - **Clause cards**, red first. Click a card to see the flagged wording, why it matters, the practical impact, the suggested revision and the sources consulted.
5. Click **⬇ Download PDF** for a formatted report. Past reviews can be reopened from the **History** tab and exported too.

**Typical timing:** a few pages usually take 20 to 60 seconds for a full review. *Summary only* is much faster because it skips the per-clause checks.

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
| `MAX_CLAUSES` (clauses reviewed per document) | `app/api/endpoints/uploads.py` | 40 |
| `CONCURRENCY` (clauses reviewed at once) | `app/api/endpoints/uploads.py` | 4 |
| Request limit | `app/api/endpoints/uploads.py` | 10 per minute per client |
| `REFRESH_DAYS`, `RESULTS_PER_TOPIC` | `app/data/sources.py` | 7 days, 2 sources |
| `MAX_PROFILE_CHARS` (text read for profile and summary) | `app/services/llm_service.py` | 150,000 characters |

---

## API reference

Interactive documentation is available at `/docs` when the app is running.

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/v1/analyze-contract` | Upload a file (`file`) with optional form fields `doc_type`, `perspective` and `output` (`review_and_summary`, `review` or `summary`). Returns the report. |
| `GET` | `/api/v1/reports` | List saved reports (latest 100). |
| `GET` | `/api/v1/reports/{id}` | Fetch one report. |
| `DELETE` | `/api/v1/reports/{id}` | Delete a report. |
| `POST` | `/api/v1/export-pdf` | Send a report as JSON, receive a PDF. |
| `GET` | `/healthz` | Health of the database, vector store and reference sources. |

---

## Privacy and data handling

- **Contract text is sent to Google Gemini** for analysis. Check Google's current terms for the plan you use. For confidential client contracts, use a plan whose data terms allow it.
- **Pinecone** stores the 12 generic safe clauses. For each clause reviewed it receives a numeric embedding vector for lookup, not the clause text.
- **Tavily** receives only fixed topic phrases from the checklists, for example *"Limitation of liability - Vendor / Services / Supply agreement standard contract clause"*. No contract text is ever sent to the search service, and results are limited to the approved domains.
- **Turso** stores each finished report, which includes clause text and the analysis. The browser also keeps the last 20 reports in local storage. Delete reports you do not want kept (`DELETE /api/v1/reports/{id}`), and treat the database as confidential.
- The app does not learn from, or train on, the documents you upload.

---

## Limitations

- It is an AI first pass. Always have a lawyer check the contract and the report.
- It does not cite statutes or case law, by design, to avoid invented citations.
- Only the first 40 clauses of a very long document are reviewed. The summary reads up to about 35 to 40 pages and notes when a document was cut short.
- Reference sources depend on what the approved websites make available and on the search service. Excerpts may not match your jurisdiction, so check each cited source.
- The PDF uses a standard font. Emoji and non-Latin scripts appear as `?`.
- Scanned documents need OCR and are slower and less accurate than text-based files.

---

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| `Pinecone setup problem ... 404 ... not found` | The index does not exist yet. Check `/healthz` (`vector_store_message`). Confirm `PINECONE_API_KEY`, and that `GEMINI_API_KEY` works (seeding needs embeddings). |
| `401 UNAUTHENTICATED / API key not valid` | The Gemini key is wrong or is a different kind of credential. Create a fresh key in Google AI Studio (starts with `AIza`) and make sure the Pinecone key was not pasted into the Gemini field. |
| `503 UNAVAILABLE ... high demand` | Gemini is overloaded. The app retries and uses the backup model. If it persists, wait a few minutes or set a different `GEMINI_MODEL`. |
| `429` or quota messages | The free Gemini plan's per-minute limit. Try a shorter document or lower `CONCURRENCY`. |
| `model not found` | Set `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` or `EMBEDDING_MODEL` to names your account supports. If you change `EMBEDDING_MODEL`, re-seed the index. |
| "API waking up…" then "API unreachable" | Render's free plan is asleep or redeploying. Open `/healthz`, wait up to a minute, and try again. If it never loads, check the Render logs. |
| Page shows `Unexpected token '<' ... is not valid JSON` | An error page came back instead of the result (usually a gateway timeout or a restart). Wait for the deploy to finish and retry with a shorter document. |
| `database_connected: false` | Check `TURSO_DATABASE_URL` and `TURSO_AUTH_TOKEN`. |
| `references` shows `off` | `TAVILY_API_KEY` is not set. The review still works, without sources. |
| `references` says searches returned nothing | Check the Tavily key and that the domains in `sources.py` are spelled correctly. |

---

## Disclaimer

LexWarden provides automated, general analysis for screening purposes only. It does not create a lawyer-client relationship and is not a substitute for professional legal advice.
