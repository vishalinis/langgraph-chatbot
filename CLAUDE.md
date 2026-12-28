# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```
python -m venv .venv
.venv\Scripts\activate            # Windows; elsewhere: source .venv/bin/activate
pip install -r requirements.txt   # needs Python 3.11+
streamlit run frontend.py         # serves http://localhost:8501
```

`OPENAI_API_KEY` must be set in `.env`. `backend.py` builds the `ChatOpenAI` client at import time, so importing it without a key fails.

There is no test suite, linter or build step. To exercise the app without calling OpenAI, run `frontend.py` through `streamlit.testing.v1.AppTest` after replacing `backend.llm` with a fake such as `GenericFakeChatModel`. `chat_node` looks up `llm` as a module global on each call, so the replacement takes effect without recompiling the graph.

## Architecture

`backend.py` compiles a one-node LangGraph graph (`START -> chat_node -> END`) with an `InMemorySaver` checkpointer and exports it as `chatbot`. `frontend.py` is the Streamlit UI and talks to the backend only through `chatbot.stream` and `chatbot.get_state`.

**Conversation state lives in two places:**

- The LangGraph checkpointer, keyed by `thread_id`, is what the model sees. The frontend sends only the new `HumanMessage`; the `add_messages` reducer appends it to the history. For the same reason, nodes should return only new messages and not mutate `state["messages"]`.
- `st.session_state["message_history"]` holds `{"role", "content"}` dicts and is only for display. `open_chat` rebuilds it from the checkpointer when switching conversations.

They can differ: after a failed request, the error text exists only in `message_history`, while the user's message stays in the checkpointer.

**Lifetimes differ too.** The checkpointer lasts as long as the server process, but `chat_threads` (the sidebar list) and `thread_id` last only for the browser session. Moving to a persistent checkpointer such as `SqliteSaver` therefore also requires loading the thread list from it.

**Streamlit rerun order matters in `frontend.py`:**

- The script reruns top to bottom on each interaction, and the sidebar is drawn before a new message is processed. This is why there is an `st.rerun()` after the first exchange: the sidebar title comes from the first user message.
- Buttons use `on_click` callbacks, not `if st.button(...)`, so state changes before the page is redrawn.
- Suggestion buttons pass their text to the next run through `st.session_state["pending_prompt"]`.
- Threads with no messages are hidden from the sidebar, and `reset_chat` reuses an empty thread instead of creating another.

Theme colours are in `.streamlit/config.toml`. The inline CSS in `frontend.py` targets `st-key-*` classes, which Streamlit generates from container `key=` values, so renaming a key means updating the CSS.
