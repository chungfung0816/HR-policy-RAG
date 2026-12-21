"""
client.py  -  a simple chat page for the HR chatbot (Streamlit)

What this file does, in plain words:
  It is a CLIENT, exactly like client.py, but with a web page instead of
  the terminal. You type a question in a chat box, the page sends it to
  your FastAPI server (api.py) over HTTP, and shows the answer + pages.

  This page knows NOTHING about ChromaDB or Gemini. It only talks to the
  API, which is exactly how a real client's website would work.

How to run it (two terminals, both in the hr-handbook folder):
  Terminal 1:  uvicorn api:app --port 8001          (the server)
  Terminal 2:  streamlit run client.py                 (this page)
  Your browser opens http://localhost:8501 automatically.

Needs in .env:
  APP_API_KEY=the-same-key-the-server-uses
  API_URL=http://127.0.0.1:8001        (optional, this is the default)
"""

import os

import requests
import streamlit as st  # Streamlit turns a Python script into a web page
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8001")  # where api.py is running
API_KEY = os.getenv("APP_API_KEY", "")  # the "password" for /ask

EXAMPLES = [
    "I have worked here for 3 years. How many days of annual leave do I get?",
    "Berapakah kadar tuntutan perbatuan untuk kereta sendiri?",
    "Can my spouse claim dental treatment under my benefits?",
    "How much is the annual performance bonus?",
]


def ask_api(question):
    """Send the question to POST /ask. Returns (answer, pages) or raises an error
    with a message that is friendly enough to show on the page."""
    try:
        response = requests.post(
            f"{API_URL}/ask",
            headers={"X-API-Key": API_KEY},
            json={"question": question},
            timeout=60,  # LLM calls can be slow. Always set a timeout.
        )
    except requests.exceptions.ConnectionError:
        raise RuntimeError(
            f"Can't reach the API at {API_URL}. Is uvicorn running in the other terminal?"
        )
    except requests.exceptions.Timeout:
        raise RuntimeError("The API took longer than 60 seconds. Try again.")

    # Turn each HTTP error code into a plain explanation.
    if response.status_code == 401:
        raise RuntimeError(
            "Wrong or missing API key. Check APP_API_KEY in .env (same value as the server)."
        )
    if response.status_code == 422:
        raise RuntimeError(
            "The question was rejected. It must be 3 to 1000 characters."
        )
    if response.status_code != 200:
        raise RuntimeError(
            f"API error {response.status_code}: {response.json().get('detail')}"
        )

    data = response.json()
    return data["answer"], data["pages"]


# ---------------------------------------------------------------------------
# The page. Streamlit runs this whole file from top to bottom EVERY time you
# click or type something. That's why we keep the chat history in
# st.session_state: it is a dict that survives those re-runs.
# ---------------------------------------------------------------------------
st.set_page_config(page_title="HR Handbook Assistant", page_icon="💬")
st.title("💬 HR Handbook Assistant")
st.caption("Ask about leave, claims, working hours... in English or Bahasa Malaysia.")

# Sidebar: connection status + example questions.
with st.sidebar:
    st.subheader("Connection")
    st.write(f"API: `{API_URL}`")
    try:
        ok = requests.get(f"{API_URL}/health", timeout=3).status_code == 200
    except requests.exceptions.RequestException:
        ok = False
    if ok:
        st.success("API is running")
    else:
        st.error("API is not reachable. Start it with: uvicorn api:app --port 8001")
    if not API_KEY:
        st.warning("APP_API_KEY is empty. Add it to .env")

    st.subheader("Try an example")
    clicked = None
    for example in EXAMPLES:
        if st.button(example, width="stretch"):
            clicked = example

    if st.button("Clear chat"):
        st.session_state.messages = []

# The chat history: a list of {"role": "user" or "assistant", "content": ..., "pages": ...}
if "messages" not in st.session_state:
    st.session_state.messages = []

# Show all earlier messages (because the page re-runs from the top each time).
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("pages"):
            st.caption(f"Pages searched: {msg['pages']}")

# New question: typed in the chat box, or an example button that was clicked.
question = st.chat_input("Type your question...") or clicked

if question:
    # 1. Show and remember the user's question.
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    # 2. Call the API and show the answer (or a clear error).
    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching the handbook..."):
                answer, pages = ask_api(question)
            st.markdown(answer)
            st.caption(f"Pages searched: {pages}")
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "pages": pages}
            )
        except RuntimeError as error:
            st.error(str(error))  # errors are shown but not saved to the history
