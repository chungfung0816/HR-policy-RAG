"""
store.py  -  Step 3 of the RAG pipeline: STORING in ChromaDB

What this file does, in plain words:
  1. Opens chunks_with_embeddings.json (made by embed.py in step 2).
  2. Creates a ChromaDB database in a folder called "chroma_db".
  3. Puts every chunk inside it: its id, its text, its page number and its
     embedding (the 768 numbers Gemini made).
  4. Does a quick test search to prove the data is in there.

What is ChromaDB?
  A "vector database". A normal database finds rows by exact matches
  (e.g. page = 4). A vector database finds the embeddings that are CLOSEST
  to another embedding, which means "text with the most similar meaning".
  That is exactly what step 4 (retrieval) needs.

Why a folder on disk ("persistent")?
  So the data is still there after this script ends. Step 4 just opens the
  same folder; you don't need to run steps 1-3 again.

How to run it:
  pip install chromadb
  python store.py        (run embed.py first, so the JSON file exists)
"""

import json

import chromadb  # the vector database library

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
INPUT_FILE = "chunks_with_embeddings.json"  # made by embed.py
DB_FOLDER = "chroma_db"  # where ChromaDB saves its files
COLLECTION_NAME = "hr_handbook"  # a "collection" is like a table


def get_collection():
    """Open (or create) the ChromaDB collection. Step 4 will reuse this."""
    # PersistentClient = save to disk in DB_FOLDER (instead of only in memory).
    client = chromadb.PersistentClient(path=DB_FOLDER)

    # get_or_create: create it the first time, just open it every time after.
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        # We already made embeddings with Gemini, so we tell ChromaDB NOT to
        # use its own built-in embedding model.
        embedding_function=None,
        # "cosine" = measure closeness by the ANGLE between embeddings,
        # which is the usual choice for text embeddings like Gemini's.
        configuration={"hnsw": {"space": "cosine"}},
    )


def store_chunks(chunks, collection):
    """Put all chunks into the collection."""
    # ChromaDB wants 4 separate lists, all in the same order:
    # chunk number 0 is ids[0], documents[0], embeddings[0], metadatas[0], and so on.
    ids = [c["id"] for c in chunks]  # unique names, e.g. "page2_chunk1"
    documents = [c["text"] for c in chunks]  # the text itself
    embeddings = [c["embedding"] for c in chunks]  # the 768 numbers per chunk
    metadatas = [{"page": c["page"]} for c in chunks]  # extra info we want back later

    # upsert = "update or insert". If an id already exists it is replaced,
    # so running this script twice does NOT create duplicates.
    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas,
    )


def replace_all_chunks(chunks):
    """Throw away the OLD handbook and store the NEW chunks instead.

    Used by the admin upload (api.py /upload). Returns how many chunks are stored.
    """
    client = chromadb.PersistentClient(path=DB_FOLDER)
    # Delete the whole collection, so no chunks from the old handbook are left
    # behind (otherwise the bot could answer from an out-of-date policy!).
    if COLLECTION_NAME in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION_NAME)
    collection = get_collection()  # creates a fresh, empty one
    store_chunks(chunks, collection)
    return collection.count()


# Runs only when you type "python store.py".
if __name__ == "__main__":
    # 1. Load the chunks + embeddings that embed.py saved.
    with open(INPUT_FILE, encoding="utf-8") as f:
        chunks = json.load(f)
    print(f"Loaded {len(chunks)} chunks from {INPUT_FILE}")

    # 2. Open the database and store everything.
    collection = get_collection()
    store_chunks(chunks, collection)
    print(
        f"Collection '{COLLECTION_NAME}' now holds {collection.count()} chunks "
        f"(saved in the '{DB_FOLDER}' folder)"
    )

    # 3. Quick test: use the first chunk's own embedding as a search.
    #    The closest match should be that same chunk (distance close to 0).
    #    In step 4 we'll search with the embedding of a real question instead.
    results = collection.query(
        query_embeddings=[chunks[0]["embedding"]],
        n_results=3,  # give me the 3 closest chunks
    )
    print("\nTest search using the first chunk's embedding. Closest 3 chunks:")
    # results come back as lists inside lists (one inner list per query; we sent 1 query).
    for chunk_id, meta, distance in zip(
        results["ids"][0], results["metadatas"][0], results["distances"][0]
    ):
        print(f"  {chunk_id} (page {meta['page']}), distance {distance:.4f}")
