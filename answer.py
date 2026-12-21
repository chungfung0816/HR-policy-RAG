"""
answer.py  -  Step 5 of the RAG pipeline: ANSWERING with Gemini

What this file does, in plain words:
  1. Takes an employee's question.
  2. Uses retrieve() from step 4 to find the 3 most relevant handbook chunks.
  3. Gives Gemini the question AND those chunks, with strict rules:
       - answer ONLY from the chunks (no guessing),
       - answer in the same language as the question (English or Malay),
       - cite the page number(s),
       - if the chunks don't contain the answer, say so and refer to HR.
  4. Prints Gemini's answer and the pages it was given.

This is the "G" in RAG: Retrieval-Augmented GENERATION.
Retrieval (step 4) finds the facts; generation (this step) writes the answer.

How to run it:
  python answer.py                          (runs three example questions)
  python answer.py "Your own question?"     (asks your own question)
  (Run embed.py and store.py first, from the same folder.)
"""

import os
import sys
import time

from google.genai import errors, types

from embed import client  # reuse the Gemini client from step 2 (already has your key)
from retrieve import retrieve  # step 4: find the closest chunks

# Same setting name as your invoice project, so you can switch models in .env.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# ---------------------------------------------------------------------------
# The SYSTEM INSTRUCTION: the rules Gemini must always follow.
# This is the most important part of the file. Each rule is there for a reason
# (see the notes on the right).
# ---------------------------------------------------------------------------

SYSTEM_INSTRUCTION = """You are the HR help desk assistant for a company.
You answer employees' questions about the company's employee handbook.


Rules:
1. Use ONLY the handbook excerpts given to you. Do not use outside knowledge,
   Malaysian law, or guesses.
2. Reply in the same language as the question: English questions get English
   answers, Bahasa Malaysia questions get Bahasa Malaysia answers. The
   excerpts may be in either language; translate when needed.
3. After the answer, cite the page number(s) you used, like: (Page 4).
4. If the excerpts do not contain the answer, do not invent one. Say:
   "The handbook doesn't cover this, please contact HR." (in Bahasa Malaysia:
   "Buku panduan tidak menyatakan perkara ini, sila hubungi HR.")
5. If the handbook clearly says "no" (for example, something is not
   covered), that IS an answer: give it with the page number.
6. Keep answers short and clear: 1 to 4 sentences."""
# Why these rules?
#  1 -> stops "hallucination" (the model making up numbers that sound right).
#  2 -> the handbook mixes English and Malay; employees should get their own language.
#  3 -> page numbers let the employee check the source themselves.
#  4 -> a polite "I don't know" is much safer than a wrong HR answer.
#  5 -> without it, models sometimes refuse when the real answer is "no".
#  6 -> an HR help desk answer should be quick to read.


def build_prompt(question, chunks):
    """Put the retrieved chunks and the question together into one message."""
    # Label every chunk with its page, so Gemini knows what page to cite.
    excerpts = "\n\n".join(f"[Page {c['page']}]\n{c['text']}" for c in chunks)
    return f"""Handbook excerpts:
{excerpts}

Employee question: {question}"""


def answer(question):
    """Retrieve chunks, ask Gemini, and return (answer_text, chunks_used)."""
    # 1. Find the 3 most relevant chunks (step 4).
    chunks = retrieve(question)

    # 2. Ask Gemini, giving it the rules + the chunks + the question.
    for attempt in range(1, 5):  # try up to 4 times
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=build_prompt(question, chunks),
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,  # the rules above
                    temperature=0.1,  # low = stick to the facts, less "creative"
                ),
            )
            return response.text, chunks
        except errors.ServerError as error:  # e.g. 503 "high demand": Google's side
            if attempt == 4:
                raise  # still failing, so show the real error
            wait = 5 * 2 ** (attempt - 1)  # wait 5, then 10, then 20 seconds
            print(f"Gemini is busy ({error.code}). Retrying in {wait} seconds...")
            time.sleep(wait)


def show(question):
    """Answer one question and print it nicely."""
    reply, chunks = answer(question)
    print("=" * 70)
    print(f"QUESTION: {question}")
    print("-" * 70)
    print(reply)
    pages = sorted({c["page"] for c in chunks})
    print(f"\n(Retrieved chunks came from pages: {pages})\n")


# Runs only when you type "python answer.py".
if __name__ == "__main__":
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
    else:
        # English question, answer is in a Malay table (expect: 16 days, page 4).
        show("I have worked here for 3 years. How many days of annual leave do I get?")
        # Malay question, answer is in English (expect: RM0.60/km first 500 km, page 8).
        show("Berapakah kadar tuntutan perbatuan untuk kereta sendiri?")
        # NOT in the handbook (expect: "doesn't cover this, please contact HR").
        show("How much is the annual performance bonus?")
