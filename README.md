# HR Policy RAG: HR Handbook Assistant

A retrieval-augmented generation (RAG) chatbot that answers employees' questions about a company's employee handbook, in **English or Bahasa Malaysia**, with **page citations**. If the handbook doesn't cover a question, it says so and refers the employee to HR instead of guessing.

It ships as a FastAPI service (with separate employee and admin keys), a Streamlit chat page, and an evaluation script that scores the bot against an answer key.

**Live demo (Render):** https://hr-policy-rag-j7bu.onrender.com (interactive API docs at `/docs`)

> The sample handbook (`hr_handbook.pdf`) describes a **fictional** Penang company, Pelangi Nusantara Tech Sdn. Bhd. It is for training only and is not legal or HR advice.

---

## How it works

```
                    INDEXING (once per handbook)
  PDF ──► chunk.py ──► embed.py ──► store.py ──► ChromaDB (chroma_db/)
          ~500-char     Gemini        cosine
          chunks with   embeddings    vector index
          page numbers  (768 dims)

                    ANSWERING (every question)
  Question ──► retrieve.py ──► top 3 chunks ──► answer.py ──► answer + page citations
               embed query,                      Gemini, strict
               search ChromaDB                   system prompt
```

| Step | File | What it does |
|------|------|--------------|
| 1. Chunk | `chunk.py` | Reads the PDF with pypdf, splits each page into ~500-character chunks with 50-character overlap, and tags every chunk with its page number. |
| 2. Embed | `embed.py` | Turns each chunk into a 768-number vector with `gemini-embedding-2`, using separate document and query prefixes. Retries on rate limits. Saves `chunks_with_embeddings.json`. |
| 3. Store | `store.py` | Loads the vectors into a persistent ChromaDB collection (`hr_handbook`, cosine distance). Also provides `replace_all_chunks()` for swapping in a new handbook. |
| 4. Retrieve | `retrieve.py` | Embeds the question and returns the 3 closest chunks. Works across languages (an English question can find a Malay table). |
| 5. Answer | `answer.py` | Sends the question and retrieved chunks to Gemini (`temperature=0.1`) with rules: use only the excerpts, reply in the question's language, cite pages, refuse politely if the answer isn't there, and treat a clear "no" in the handbook as an answer. |

### Serving and UI

| File | What it does |
|------|--------------|
| `api.py` | FastAPI app: `GET /health`, `POST /ask` (employee key), `POST /upload` (admin key). |
| `client.py` | Streamlit chat page that calls the API over HTTP, with example questions and an API health check. It has no direct access to ChromaDB or Gemini. |
| `summary_table.py` | Answers a list of questions and prints them as a `Question \| Answer \| Page` table in the terminal. |

### Evaluation

| File | What it does |
|------|--------------|
| `hr_answer_key.md` | 13 test questions with correct answers and pages, including cross-language questions, a "no" that must not be refused, and 2 trick questions that are not in the handbook. |
| `eval.py` | Runs all 13 questions through the pipeline and grades each one PASS (right fact and page), PARTLY (right fact, wrong page) or FAIL. It also reports how often retrieval found the right page, so you can tell retrieval problems apart from prompt or model problems. |

---

## Project structure

```
HR-policy-RAG/
├── api.py                  # FastAPI service
├── client.py               # Streamlit chat page
├── summary_table.py        # question/answer/page table in the terminal
├── chunk.py                # step 1: chunking
├── embed.py                # step 2: embeddings (Gemini)
├── store.py                # step 3: ChromaDB
├── retrieve.py             # step 4: retrieval
├── answer.py               # step 5: answer generation (Gemini)
├── eval.py                 # evaluation against the answer key
├── hr_answer_key.md        # 13 test questions and answers
├── hr_handbook.pdf         # fictional 10-page handbook
├── requirements.txt
└── .env                    # your keys (not committed)
```

Generated at runtime and ignored by git: `chroma_db/`, `chunks_with_embeddings.json`, `__pycache__/`, `.env`.

---

## Setup

**Requirements:** Python 3.12 and a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/<your-username>/HR-policy-RAG.git
cd HR-policy-RAG

python -m venv venv
# Windows:      venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file in the project folder:

```env
GEMINI_API_KEY=your-gemini-key
APP_API_KEY=make-up-a-long-random-string
ADMIN_API_KEY=make-up-a-DIFFERENT-long-random-string

# Optional
GEMINI_MODEL=gemini-3.8-flash
API_URL=http://127.0.0.1:8001
```

A quick way to make a random key: `python -c "import secrets; print(secrets.token_urlsafe(32))"`

> Never commit `.env`. The two keys are separate on purpose: `APP_API_KEY` can only ask questions, while `ADMIN_API_KEY` can replace the handbook. A leaked employee key can't be used to swap in a fake handbook.

---

## Running locally

### 1. Build the index

```bash
python embed.py    # chunk + embed the PDF, writes chunks_with_embeddings.json
python store.py    # load into ChromaDB (chroma_db/)
```

`chunk.py` reads `hr_handbook.pdf` from the project folder. You can also skip this step and upload any handbook PDF through `POST /upload` instead (see the API reference).

### 2. Try the pipeline in the terminal

```bash
python retrieve.py "How many days of annual leave do I get?"
python answer.py                       # runs 3 example questions
python answer.py "Your own question?"
python summary_table.py                # answers as a Question | Answer | Page table
python eval.py                         # full 13-question report card
```

### 3. Run the API and the chat page

```bash
# Terminal 1
uvicorn api:app --port 8001

# Terminal 2
streamlit run client.py
```

- API docs: http://127.0.0.1:8001/docs (you can also test `/ask` and `/upload` here)
- Chat page: http://localhost:8501

---

## API reference

| Method | Path | Header | Body | Response |
|--------|------|--------|------|----------|
| GET | `/health` | none | none | `{"status": "ok"}` |
| POST | `/ask` | `X-API-Key` | `{"question": "..."}` (3 to 1000 characters) | `{"answer": "...", "pages": [4]}` |
| POST | `/upload` | `X-Admin-Key` | multipart form field `file` (PDF, max 20 MB) | `{"filename": "...", "pages": 10, "chunks": 37}` |

**Errors:** `401` wrong or missing key, `422` invalid question, `400` not a PDF or no selectable text (for example a scanned PDF), `413` file too large, `502` Gemini or ChromaDB failed.

`/upload` embeds the new PDF **before** deleting the old index, so if Gemini fails halfway, the old handbook keeps working.

### Examples

```bash
curl -X POST https://hr-policy-rag-j7bu.onrender.com/ask \
  -H "X-API-Key: $APP_API_KEY" -H "Content-Type: application/json" \
  -d '{"question": "Berapakah kadar tuntutan perbatuan untuk kereta sendiri?"}'

curl -X POST https://hr-policy-rag-j7bu.onrender.com/upload \
  -H "X-Admin-Key: $ADMIN_API_KEY" \
  -F "file=@hr_handbook.pdf"
```

---

## Deployment (Render)

The API is deployed as a Render Web Service on the free plan.

| Setting | Value |
|---------|-------|
| Build command | `pip install -r requirements.txt` |
| Start command | `uvicorn api:app --host 0.0.0.0 --port $PORT` |
| Environment variables | `PYTHON_VERSION=3.12.8`, `GEMINI_API_KEY`, `APP_API_KEY`, `ADMIN_API_KEY` |

**Free plan notes**

- The service sleeps after about 15 minutes without traffic, so the first request after that can take up to a minute.
- The free plan has no persistent disk, so **`chroma_db/` is wiped on every restart or redeploy**. Re-upload the handbook through `POST /upload` (curl above, or the `/docs` page) after each restart. For a permanent index, use a paid plan with a persistent disk or a hosted vector database.

To use the Streamlit page against the live API, set `API_URL=https://hr-policy-rag-j7bu.onrender.com` and the matching `APP_API_KEY` in your local `.env`, then run `streamlit run client.py`.

---

## Evaluation

`python eval.py` prints each question's grade and a summary such as:

```
SCORE: x / 13  (xx%)
Retrieval found the right page for y / 11 answerable questions
```

Change one setting at a time (`CHUNK_SIZE`, `CHUNK_OVERLAP`, `TOP_K`, the system prompt, `GEMINI_MODEL`) and re-run to see whether the score goes up or down. If the right page was retrieved but the answer is wrong, look at the prompt or model. If the right page wasn't retrieved, look at chunking and retrieval.

## Ideas for improvement

- Strip the repeated header and footer text from each page before chunking.
- Chunk by section heading instead of fixed length, so sections that share a page (Sections 9 and 10) stay apart.
- Add hybrid search (keyword plus vector) and a reranker.
- Embed chunks in batches to cut upload time.
- Store the index somewhere persistent so it survives Render restarts.

## Tech stack

Python 3.12 · Google Gemini (`google-genai`: `gemini-embedding-2` for embeddings, `gemini-3.8-flash` for answers) · ChromaDB · FastAPI + Uvicorn · Streamlit · pypdf · Render
