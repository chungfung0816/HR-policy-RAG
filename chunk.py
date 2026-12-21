"""
chunk.py  -  Step 1 of the RAG pipeline: CHUNKING

What this file does, in plain words:
  1. Opens the HR handbook PDF.
  2. Reads the text of each page.
  3. Cuts each page's text into small pieces ("chunks") of about 500 characters.
  4. Remembers which page every chunk came from.
  5. Prints every chunk so you can see what it looks like.

Why we chunk:
  An AI model can't search a whole book at once very well. Small pieces are
  easier to search: later we turn each chunk into numbers (embeddings), store
  them in ChromaDB, and fetch only the few chunks that answer a question.

How to run it:
  pip install pypdf
  python chunk.py
"""

from pathlib import Path  # builds file paths that work on any computer

from pypdf import PdfReader  # pypdf is the library that reads PDF files

# ---------------------------------------------------------------------------
# Settings (change these to experiment)
# ---------------------------------------------------------------------------
PDF_PATH = Path(__file__).with_name("hr_handbook.pdf")  # the PDF next to this file
CHUNK_SIZE = 500  # roughly how many characters go in one chunk
CHUNK_OVERLAP = (
    50  # how many characters the next chunk repeats from the end of the last one
)


def split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    """Cut one long string into a list of smaller strings (chunks)."""
    chunks = []
    start = 0  # where the current chunk begins

    while start < len(text):
        # Tentative end of this chunk: start + 500 characters.
        end = start + chunk_size

        # If we are not at the very end of the text, move "end" back to the
        # last space, so we don't cut a word in half (e.g. "overt" | "ime").
        if end < len(text):
            last_space = text.rfind(" ", start, end)
            if last_space > start:  # only if a space was actually found
                end = last_space

        # Take the slice and remove spaces at its edges.
        chunk = text[start:end].strip()
        if chunk:  # skip empty pieces
            chunks.append(chunk)

        # Stop once we have reached the end of the text.
        if end >= len(text):
            break

        # Start the next chunk a little BEFORE this one ended (the overlap).
        # This way a sentence that sits on the border appears in both chunks,
        # so its meaning isn't lost.
        next_start = end - overlap
        # Also move to the start of a word, not the middle of one.
        space_after = text.find(" ", next_start, end)
        if space_after != -1:
            next_start = space_after + 1
        # Safety check: always move forward, never get stuck in a loop.
        start = max(next_start, start + 1)

    return chunks


def chunk_pdf(pdf_path=PDF_PATH):
    """Read the PDF and return a list of chunks.

    Each chunk is a dictionary (dict) like:
        {"id": "page3_chunk1", "page": 3, "text": "Annual leave ..."}
    Later steps (embedding, ChromaDB) will import and reuse this function.
    """
    reader = PdfReader(pdf_path)  # open the PDF
    all_chunks = []

    # enumerate(..., start=1) gives us page numbers 1, 2, 3 ... instead of 0, 1, 2 ...
    for page_number, page in enumerate(reader.pages, start=1):
        raw_text = (
            page.extract_text() or ""
        )  # get the page's text ("" if the page is empty)

        # PDFs often have messy line breaks and double spaces.
        # split() breaks the text into words, " ".join puts them back with single spaces.
        clean_text = " ".join(raw_text.split())

        # Cut this page into chunks and label each one with its page number.
        for i, piece in enumerate(split_text(clean_text), start=1):
            all_chunks.append(
                {
                    "id": f"page{page_number}_chunk{i}",  # a unique name (ChromaDB needs one)
                    "page": page_number,  # where it came from, for citations
                    "text": piece,  # the chunk itself
                }
            )

    return all_chunks


# This block only runs when you start the file directly (python chunk.py),
# not when another file does "from chunk import chunk_pdf".
if __name__ == "__main__":
    chunks = chunk_pdf()

    for c in chunks:
        print(f"--- {c['id']} | page {c['page']} | {len(c['text'])} characters ---")
        print(c["text"])
        print()

    print(f"Total: {len(chunks)} chunks")
