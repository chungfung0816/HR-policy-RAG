"""
summary_table.py  -  Show answers as a table: Question | Answer | Page

It reuses answer() from answer.py, so your other files stay unchanged.

How to run it:
  python summary_table.py                                (three example questions)
  python summary_table.py "Question 1?" "Question 2?"    (your own, one per quote pair)
"""

import re
import sys
import textwrap

from answer import answer  # step 5: returns (answer_text, chunks_used)

EXAMPLE_QUESTIONS = [
    "I have worked here for 3 years. How many days of annual leave do I get?",
    "Berapakah kadar tuntutan perbatuan untuk kereta sendiri?",
    "How much is the annual performance bonus?",
]

HEADERS = ["Question", "Answer", "Page"]
WIDTHS = [30, 56, 8]  # characters per column (change to fit your screen)

# Matches citations such as (Page 4), (Pages 7, 8) or (Muka surat 8).
CITATION = re.compile(r"\((?:pages?|muka surat|halaman)\s*([^)]*)\)", re.IGNORECASE)


def cited_pages(reply):
    """Return the page numbers Gemini cited in its answer, or "-" if none."""
    pages = set()
    for group in CITATION.findall(reply):
        pages.update(int(number) for number in re.findall(r"\d+", group))
    return ", ".join(str(page) for page in sorted(pages)) or "-"


def border():
    """A horizontal line such as +------+------+."""
    return "+" + "+".join("-" * (width + 2) for width in WIDTHS) + "+"


def print_row(cells):
    """Print one row, wrapping long text onto several lines."""
    columns = [textwrap.wrap(cell, width) or [""] for cell, width in zip(cells, WIDTHS)]
    for i in range(max(len(column) for column in columns)):
        parts = [
            (column[i] if i < len(column) else "").ljust(width)
            for column, width in zip(columns, WIDTHS)
        ]
        print("| " + " | ".join(parts) + " |")
    print(border())


if __name__ == "__main__":
    questions = sys.argv[1:] or EXAMPLE_QUESTIONS

    rows = []
    for number, question in enumerate(questions, start=1):
        print(f"Answering {number}/{len(questions)}...")
        reply, _ = answer(question)
        # The page has its own column, so take the citation out of the answer text.
        text = CITATION.sub("", reply).strip()
        rows.append([question, text, cited_pages(reply)])

    print()
    print(border())
    print_row(HEADERS)
    for row in rows:
        print_row(row)
