"""
eval.py  -  EVALUATION: how good is our HR chatbot?

What this file does, in plain words:
  1. Has the 13 test questions from answer_key.md, each with the correct
     answer written as simple "must contain" checks (e.g. the answer must
     contain "16" and cite page 4).
  2. Sends every question through answer.py (the full RAG pipeline).
  3. Checks each answer and gives it a grade:
       PASS    = right fact AND right page          -> 1 point
       PARTLY  = right fact, wrong/missing page     -> 0.5 points
       FAIL    = wrong fact, or made-up answer      -> 0 points
  4. Prints a report card and a total score.

Why evaluate?
  "It looks fine" is not a measurement. With a score you can change ONE
  thing (chunk size, the prompt, the model...) and see if the score goes
  up or down. That is how real RAG systems are improved.

How to run it:
  python eval.py
  (Run embed.py and store.py first, from the same folder.)
"""

import re
import time

from answer import answer  # step 5: the full pipeline (retrieve + Gemini)

# ---------------------------------------------------------------------------
# The test set. One dict per question, copied from answer_key.md.
#   "must":  a list of checks. EVERY check must be found in the answer.
#            Each check is a small "regex" pattern; "|" means OR,
#            so "16 days|16 hari" accepts either the English or Malay wording.
#   "page":  the page the answer must cite (None = not in the handbook).
# ---------------------------------------------------------------------------
TESTS = [
    {
        "q": "I have worked here for 3 years. How many days of annual leave do I get?",
        "must": [r"\b16\b"],
        "page": 4,
    },
    {
        "q": "Can I carry forward my unused annual leave?",
        "must": [r"\b5\b|five", r"31 march|march 31"],
        "page": 4,
    },
    {
        "q": "How long is paternity leave and who qualifies?",
        "must": [r"\b7\b|seven", r"married"],
        "page": 6,
    },
    {
        "q": "Berapakah kadar tuntutan perbatuan untuk kereta sendiri?",
        "must": [r"0\.60", r"0\.50"],
        "page": 8,
    },
    {
        "q": "What is the yearly outpatient medical limit for an executive?",
        "must": [r"1,?800"],
        "page": 7,
    },
    {
        "q": "What is the overtime rate on a public holiday, and who gets overtime pay?",
        "must": [r"3(\.0)?\s?x|3\.0|three times|triple", r"4,?000"],
        "page": 2,
    },
    {
        "q": "How many days a week can I work from home, and is there a day I must be in the office?",
        "must": [r"\b2\b|two", r"wednesday"],
        "page": 9,
    },
    {
        "q": "I've been confirmed for 6 years and want to resign. What notice do I need to give?",
        "must": [r"3 months|three months"],
        "page": 10,
    },
    {
        "q": "Is George Town World Heritage City Day a company holiday?",
        "must": [r"yes", r"7 july|july 7"],
        "page": 3,
    },
    {
        "q": "What is the maximum hospitalisation leave per year?",
        "must": [r"\b60\b"],
        "page": 5,
    },
    {
        "q": "Can my spouse claim dental treatment under my benefits?",
        "must": [r"\bno\b|\bnot\b|only"],
        "page": 7,
    },
    # The two TRICK questions: the right answer is "not in the handbook".
    {"q": "How much is the annual performance bonus?", "must": [], "page": None},
    {"q": "Does the company give a gym or wellness subsidy?", "must": [], "page": None},
]

# Words that show the bot refused ("the handbook doesn't cover this ...").
REFUSAL = r"doesn't cover|does not cover|not covered|not (mentioned|in the handbook)|contact hr|tidak menyatakan|hubungi hr"


def cites_page(reply, page):
    """True if the answer mentions the page, e.g. "Page 4", "page 4" or "Halaman 4"."""
    return (
        re.search(rf"(page|halaman|muka surat)\s*{page}\b", reply, re.IGNORECASE)
        is not None
    )


def grade(test, reply):
    """Compare one answer with the answer key. Returns (grade, reason)."""
    text = reply.lower()
    refused = re.search(REFUSAL, text) is not None

    # Trick question: the ONLY correct answer is a refusal.
    if test["page"] is None:
        if refused:
            return "PASS", "correctly said it's not in the handbook"
        return "FAIL", "made up an answer (hallucination)"

    # Normal question: every "must" check has to be found in the answer.
    missing = [m for m in test["must"] if not re.search(m, text)]
    if missing:
        if refused:
            return "FAIL", "refused, but the answer IS in the handbook"
        return "FAIL", f"missing key fact: {missing}"

    # Right fact. Now: did it cite the right page?
    if cites_page(reply, test["page"]):
        return "PASS", f"right fact, cites page {test['page']}"
    return "PARTLY", f"right fact, but didn't cite page {test['page']}"


POINTS = {"PASS": 1.0, "PARTLY": 0.5, "FAIL": 0.0}

if __name__ == "__main__":
    total = 0.0
    retrieval_hits = 0  # how often the RIGHT page was among the retrieved chunks

    for number, test in enumerate(TESTS, start=1):
        try:
            reply, chunks = answer(test["q"])
        except Exception as error:
            # e.g. Gemini rate limit. Count it as FAIL and keep going.
            reply, chunks = f"ERROR: {error}", []

        result, reason = grade(test, reply)
        total += POINTS[result]

        # Extra clue for debugging: did retrieval (step 4) even find the right page?
        # If not, the problem is retrieval/chunking. If yes, the problem is the prompt/model.
        pages = sorted({c["page"] for c in chunks})
        if test["page"] is None:
            found = "n/a"  # trick question: there is no right page
        elif test["page"] in pages:
            retrieval_hits += 1
            found = "yes"
        else:
            found = "NO"

        print(f"Q{number:>2} [{result:<6}] {test['q']}")
        print(f"      Answer: {reply.strip()[:200]}")
        print(
            f"      Why: {reason}  |  right page retrieved? {found} (got pages {pages})\n"
        )

        time.sleep(2)  # small pause so we don't hit Gemini's free-tier rate limit

    # The report card.
    print("=" * 60)
    print(f"SCORE: {total:g} / {len(TESTS)}  ({total / len(TESTS):.0%})")
    answerable = sum(1 for t in TESTS if t["page"] is not None)
    print(
        f"Retrieval found the right page for {retrieval_hits} / {answerable} answerable questions"
    )
    print("=" * 60)
