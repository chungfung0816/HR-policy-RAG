"""
api.py  -  the HR chatbot as a web API (FastAPI)

What this file does, in plain words:
  It puts our RAG pipeline (answer.py) "on the internet", so a client's
  website, HR portal or mobile app can ask questions over HTTP, without
  knowing anything about Python, ChromaDB or Gemini.

Endpoints:
  GET  /health   -> {"status": "ok"}                     (no key needed)
  POST /ask      -> send {"question": "..."}
                    get  {"answer": "...", "pages": [4]}  (needs the X-API-Key header)
  POST /upload   -> send a handbook PDF file
                    get  {"filename": ..., "pages": 10, "chunks": 37}
                    (needs the X-Admin-Key header: ADMIN only!)

Two different keys, on purpose:
  APP_API_KEY   = for employees / the chat page. They can only ASK.
  ADMIN_API_KEY = for the client's HR admin. Can REPLACE the handbook.
  If an employee's key leaks, nobody can swap your handbook for a fake one.

Run it:
  pip install fastapi uvicorn python-multipart
  Add to .env:   APP_API_KEY=make-up-a-long-random-password
                 ADMIN_API_KEY=make-up-a-DIFFERENT-long-random-password
  uvicorn api:app --port 8001
  Then open http://127.0.0.1:8001/docs  (FastAPI makes a test page for you)
"""

import io
import os
import secrets

from dotenv import load_dotenv

load_dotenv()  # read .env BEFORE importing answer.py, which needs GEMINI_API_KEY

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402
from pypdf import PdfReader  # noqa: E402

from answer import answer  # noqa: E402            step 5: retrieve + Gemini
from chunk import chunk_pdf  # noqa: E402           step 1
from embed import embed_chunks  # noqa: E402        step 2
from store import replace_all_chunks  # noqa: E402  step 3

MAX_FILE_MB = 20
MAX_FILE_BYTES = MAX_FILE_MB * 1024 * 1024

app = FastAPI(title="HR Handbook Assistant")


# ---------------------------------------------------------------------------
# The SHAPE of the data going in and out.
# Pydantic checks incoming JSON for us: if "question" is missing, empty or too
# long, FastAPI automatically replies with a clear 422 error. No code needed.
# ---------------------------------------------------------------------------
class AskRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=1000,
        examples=["How many days of annual leave do I get?"],
    )


class AskResponse(BaseModel):
    answer: str  # Gemini's answer, with page citations
    pages: list[int]  # pages of the chunks that were retrieved


class UploadResponse(BaseModel):
    filename: str
    pages: int  # pages in the PDF
    chunks: int  # chunks now stored in ChromaDB


def key_is_correct(given, env_name):
    """Compare the key the caller sent with the one in .env."""
    expected = os.getenv(env_name)
    if not expected:
        raise HTTPException(500, f"Server is missing {env_name}. Add it to .env")
    # compare_digest is a safe way to compare passwords (it takes the same
    # time whether the first letter or the last letter is wrong, so attackers
    # can't guess the key letter by letter by timing the replies).
    return given is not None and secrets.compare_digest(given, expected)


def check_api_key(x_api_key: str | None = Header(default=None)):
    """Password check for /ask. FastAPI turns x_api_key into the X-API-Key header."""
    if not key_is_correct(x_api_key, "APP_API_KEY"):
        raise HTTPException(401, "Missing or wrong X-API-Key header")


def check_admin_key(x_admin_key: str | None = Header(default=None)):
    """Password check for /upload. Uses a DIFFERENT header and key: X-Admin-Key."""
    if not key_is_correct(x_admin_key, "ADMIN_API_KEY"):
        raise HTTPException(401, "Missing or wrong X-Admin-Key header")


@app.get("/health")
def health():
    """No key needed. Used to check "is the server alive?"."""
    return {"status": "ok"}


# Plain "def" (not "async def") on purpose: the Gemini call BLOCKS while it
# waits. FastAPI runs plain "def" endpoints in a separate thread, so one slow
# question doesn't freeze the whole server for everyone else.
@app.post("/ask", response_model=AskResponse, dependencies=[Depends(check_api_key)])
def ask(request: AskRequest):
    try:
        reply, chunks = answer(request.question.strip())
    except Exception as error:
        # 502 = "a service we depend on (Gemini or ChromaDB) failed".
        # We log the details on the server but don't show them to the caller.
        print(f"ERROR while answering: {error}")
        raise HTTPException(502, "Could not get an answer right now. Please try again.")

    pages = sorted({c["page"] for c in chunks})
    return AskResponse(answer=reply, pages=pages)


@app.post(
    "/upload", response_model=UploadResponse, dependencies=[Depends(check_admin_key)]
)
def upload(file: UploadFile = File(...)):
    """Replace the handbook: PDF -> chunk -> embed -> store (steps 1, 2 and 3)."""
    pdf_bytes = file.file.read()

    # 1. Cheap checks first: size, then "is it really a PDF?".
    #    Every PDF starts with the bytes %PDF. We don't trust the file name:
    #    anyone can rename cat.jpg to cat.pdf.
    if len(pdf_bytes) > MAX_FILE_BYTES:
        raise HTTPException(413, f"File too big. Max {MAX_FILE_MB} MB")
    if not pdf_bytes.startswith(b"%PDF"):
        raise HTTPException(400, "This is not a PDF file")

    # 2. Step 1: chunk. PdfReader can read from memory (BytesIO), so we don't
    #    need to save the upload to disk first.
    try:
        page_count = len(PdfReader(io.BytesIO(pdf_bytes)).pages)
        chunks = chunk_pdf(io.BytesIO(pdf_bytes))
    except Exception as error:
        raise HTTPException(400, f"Could not read this PDF: {error}")

    # A scanned PDF is just pictures of text, so pypdf finds no words in it.
    if not chunks:
        raise HTTPException(
            400,
            "No text found in this PDF. Is it a scanned image? "
            "Use a PDF with real (selectable) text.",
        )

    # 3. Step 2: embed. We do this BEFORE deleting the old handbook, so if
    #    Gemini fails halfway, the old handbook is still there and still works.
    try:
        chunks = embed_chunks(chunks)
    except Exception as error:
        print(f"ERROR while embedding: {error}")
        raise HTTPException(
            502, "Gemini embedding failed. The old handbook was kept. Try again."
        )

    # 4. Step 3: swap the old chunks for the new ones in ChromaDB.
    stored = replace_all_chunks(chunks)

    return UploadResponse(
        filename=file.filename or "handbook.pdf", pages=page_count, chunks=stored
    )
