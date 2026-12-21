"""
embed.py  -  Step 2 of the RAG pipeline: EMBEDDING

What this file does, in plain words:
  1. Gets the chunks from chunk.py (step 1).
  2. Sends each chunk's text to Gemini's embedding model.
  3. Gemini sends back an "embedding": a list of 768 numbers that captures
     the MEANING of the text. Texts with similar meaning get similar numbers,
     even if they use different words (or different languages!).
  4. Adds the numbers to each chunk and saves everything to a JSON file,
     so step 3 (ChromaDB) can load it without paying Gemini again.

Example of one chunk after this step:
    {"id": "page2_chunk1", "page": 2, "text": "Section 1: Working Hours...",
     "embedding": [0.0123, -0.0456, 0.0789, ...]}   <- 768 numbers

How to run it:
  pip install pypdf google-genai python-dotenv
  Put your key in a file called .env next to this file:
      GEMINI_API_KEY=your-key-here
  python embed.py
"""

import json
import os
import time

from dotenv import load_dotenv  # reads the .env file into environment variables
from google import genai  # Google's official Gemini library
from google.genai import types

from chunk import chunk_pdf  # our own function from step 1

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = "gemini-embedding-2"  # Gemini's current embedding model
DIMENSIONS = 768  # how many numbers per embedding (768 is small, cheap and good enough)
OUTPUT_FILE = "chunks_with_embeddings.json"

# Load GEMINI_API_KEY from .env and create the Gemini client once.
load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def get_embedding(text):
    """Send ONE piece of text to Gemini and get back a list of 768 numbers."""
    for attempt in range(3):  # try up to 3 times
        try:
            result = client.models.embed_content(
                model=EMBEDDING_MODEL,
                contents=text,
                config=types.EmbedContentConfig(output_dimensionality=DIMENSIONS),
            )
            # result.embeddings is a list (one item per input). We sent one input,
            # so we take item [0] and its .values (the actual numbers).
            return result.embeddings[0].values
        except Exception as error:
            # The free tier limits how many requests you can send per minute.
            # If we hit that limit (or the network blips), wait and try again.
            print(f"  Gemini error: {error}. Waiting 20 seconds, then retrying...")
            time.sleep(20)
    raise RuntimeError("Gemini failed 3 times in a row. Check your key and internet.")


def embed_document(text):
    """Embed a chunk from the handbook (a DOCUMENT that will be searched).

    gemini-embedding-2 works best when you tell it what the text is for,
    by putting a small label in front of the text. For documents the label is
    "title: ... | text: ...". We have no title, so we write "none".
    """
    return get_embedding(f"title: none | text: {text}")


def embed_query(question):
    """Embed a user's QUESTION (we'll use this in step 4, retrieval).

    Questions get a different label: "task: search result | query: ...".
    Documents and questions must use these matching labels, or search gets worse.
    """
    return get_embedding(f"task: search result | query: {question}")


def embed_chunks(chunks):
    """Add an "embedding" to every chunk dict and return the same list."""
    for number, chunk in enumerate(chunks, start=1):
        print(f"Embedding {number}/{len(chunks)}: {chunk['id']}")
        chunk["embedding"] = embed_document(chunk["text"])
    return chunks


# Runs only when you type "python embed.py" (not when another file imports it).
if __name__ == "__main__":
    # 1. Get the chunks from step 1.
    chunks = chunk_pdf()
    print(f"Got {len(chunks)} chunks from chunk.py\n")

    # 2. Turn every chunk into numbers.
    chunks = embed_chunks(chunks)

    # 3. Show a peek at the first one, so you can see what an embedding looks like.
    first = chunks[0]
    print(f"\nFirst chunk: {first['id']} (page {first['page']})")
    print(f"Text: {first['text'][:80]}...")
    print(f"Embedding has {len(first['embedding'])} numbers. The first 5 are:")
    print(first["embedding"][:5])

    # 4. Save everything to a JSON file for step 3 (ChromaDB).
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False)
    print(f"\nSaved {len(chunks)} chunks with embeddings to {OUTPUT_FILE}")
