"""
retrieve.py  -  Step 4 of the RAG pipeline: RETRIEVAL

What this file does, in plain words:
  1. Takes a question, e.g. "How many days of annual leave do I get?"
  2. Turns the question into an embedding (768 numbers) with Gemini,
     using embed_query() from embed.py.
  3. Asks ChromaDB: "which stored chunks have the closest embeddings?"
  4. Prints the 3 closest chunks with their page number and distance.

These 3 chunks are what we'll hand to Gemini in step 5, so it can write an
answer based on the handbook instead of guessing.

How to run it:
  python retrieve.py                         (runs the two example questions)
  python retrieve.py "Your own question?"    (asks your own question)
  (Run embed.py and store.py first, from the same folder.)
"""

import sys

from embed import embed_query  # step 2: turns a question into numbers
from store import get_collection  # step 3: opens our ChromaDB collection

TOP_K = 3  # how many chunks to bring back ("top 3 closest")


def retrieve(question, top_k=TOP_K):
    """Find the chunks closest in meaning to the question.

    Returns a list of dicts, closest first, e.g.
        [{"id": "page4_chunk2", "page": 4, "distance": 0.31, "text": "..."}, ...]
    Step 5 will import and reuse this function.
    """
    # 1. Question -> 768 numbers. embed_query() adds the special "query" label
    #    that matches the "document" label we used on the chunks in step 2.
    question_embedding = embed_query(question)

    # 2. Ask ChromaDB for the top_k nearest chunks.
    collection = get_collection()
    results = collection.query(
        query_embeddings=[
            question_embedding
        ],  # a list, because you can search many at once
        n_results=top_k,
    )

    # 3. ChromaDB returns lists inside lists: one inner list per question.
    #    We asked one question, so we take [0] from each and zip them together.
    found = []
    for chunk_id, text, meta, distance in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        found.append(
            {
                "id": chunk_id,
                "page": meta["page"],  # the page number we saved as metadata in step 3
                "distance": distance,  # smaller = closer in meaning (0 = identical)
                "text": text,
            }
        )
    return found


def show(question):
    """Retrieve chunks for one question and print them nicely."""
    print("=" * 70)
    print(f"QUESTION: {question}")
    print("=" * 70)
    for rank, chunk in enumerate(retrieve(question), start=1):
        print(
            f"\n#{rank}  page {chunk['page']}  |  distance {chunk['distance']:.3f}  |  {chunk['id']}"
        )
        print(chunk["text"])
    print()


# Runs only when you type "python retrieve.py".
if __name__ == "__main__":
    if len(sys.argv) > 1:
        # You typed your own question after the file name.
        show(" ".join(sys.argv[1:]))
    else:
        # Example 1 (English). The answer is in a Bahasa Malaysia table on page 4,
        # so this checks that search works ACROSS languages.
        show("I have worked here for 3 years. How many days of annual leave do I get?")

        # Example 2 (Bahasa Malaysia): "What is the mileage claim rate for my own car?"
        # The answer is in an English section on page 8.
        show("Berapakah kadar tuntutan perbatuan untuk kereta sendiri?")
