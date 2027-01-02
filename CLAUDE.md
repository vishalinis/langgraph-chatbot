# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```
python -m venv .venv
.venv\Scripts\activate            # Windows; elsewhere: source .venv/bin/activate
pip install -r requirements.txt   # needs Python 3.11+
streamlit run frontend.py         # serves http://localhost:8501
```

Restart the server after changing `backend.py`, `.env` or `.streamlit/config.toml`.

There is no test suite, linter or build step. To exercise the app without calling a model, run `frontend.py` through `streamlit.testing.v1.AppTest` after replacing `backend.llm` with a fake such as `GenericFakeChatModel`, subclassed so that `bind_tools` returns `self`. To fake a tool call, also override `_stream` to yield `tool_call_chunks`, because the stock class can't stream them. `chat_node` looks up `llm` as a module global on each call, so the replacement takes effect without recompiling the graph.

**Test on a copy.** `backend.py` always opens the `chatbot.db` next to itself, which holds the user's real conversations. Copy `backend.py`, `frontend.py` and `.streamlit/` to a temporary folder and run there, otherwise test chats and deletions go into the real database.

## Model configuration

`backend.py` builds the `ChatOpenAI` client at import time, so importing it fails if the key it needs is missing from `.env`. There are two alternative `llm` blocks; the unused one is kept commented out on purpose, so don't remove it:

- OpenAI, using `OPENAI_API_KEY`.
- Hugging Face's OpenAI-compatible router (`https://router.huggingface.co/v1`), using `HUGGINGFACEAPI_TOKEN`. The token needs the "Make calls to Inference Providers" permission (otherwise 403) and the account needs credit (otherwise 402). Only models served by an inference provider work; GGUF repositories generally don't.

Any model failure shows only "Sorry, something went wrong" in the UI. The real error is in the Streamlit terminal, not the browser's network tab, because model calls are made by the server.

## Architecture

`backend.py` compiles a small LangGraph agent (`START -> chat_node`, then `tools -> chat_node` while the model asks for tools, otherwise `END`) with a `SqliteSaver` checkpointer and exports it as `chatbot`. `frontend.py` is the Streamlit UI and uses the backend only through `chatbot.stream`, `chatbot.get_state`, `retrieve_all_threads` and `delete_thread`.

**Conversation state lives in two places:**

- The LangGraph checkpointer, keyed by `thread_id`, is what the model sees. The frontend sends only the new `HumanMessage`; the `add_messages` reducer appends it to the history. For the same reason, nodes should return only new messages and not mutate `state["messages"]`.
- `st.session_state["message_history"]` holds `{"role", "content"}` dicts (user messages also have an `"id"`, the same one as in the checkpointer) and is only for display. `open_chat` rebuilds it from the checkpointer when switching conversations.

They can differ: after a failed request, the error text exists only in `message_history`, while the user's message stays in the checkpointer and is sent again with the next one.

**Editing a message:** `submit_edit` cuts `message_history` at the edited message and sets `st.session_state["replace_from"]`. The next run sends `RemoveMessage`s for that message and everything after it (including tool messages) together with the new `HumanMessage`, so the checkpointer changes in one step. There is no branching: the old messages are gone from the conversation.

**Threads:** conversations persist in `chatbot.db`. The sidebar list, `st.session_state["chat_threads"]`, is loaded from it once per browser session by `retrieve_all_threads` and then kept up to date by `add_thread` and `delete_chat`. It is ordered oldest first and the sidebar reverses it. Thread ids must be strings, as the database returns them, not `UUID` objects. There are no user accounts: every visitor sees all conversations.

**Tools:** add a `@tool` function to the `tools` list in `backend.py`; both the model and the `ToolNode` use that list. Tool calls and results are saved in the checkpointer, and `open_chat` filters them out of the display.

**Streaming:** `ai_only_stream` streams two modes: `messages` for the reply text and `updates` for the live step shown until the reply starts ("Thinking...", "Using ..."). The step labels depend on the node names `chat_node` and `tools`. It yields every AI message chunk from any node. If you add another node that calls a model, filter on `metadata["langgraph_node"]`, or its output will appear in the reply.

**Streamlit rerun order matters in `frontend.py`:**

- The script reruns top to bottom on each interaction, and the sidebar is drawn before a new message is processed. This is why there is an `st.rerun()` after the first exchange: the sidebar title comes from the first user message.
- Buttons that change state use `on_click` callbacks, not `if st.button(...)`, so state changes before the page is redrawn. The trash icons are the exception: they only record `chat_to_delete`, and the `confirm_delete` dialog is opened after the sidebar is drawn.
- Deletion uses a dialog rather than `st.popover` because a popover stays open after the rerun and then points at the next chat.
- Suggestion buttons pass their text to the next run through `st.session_state["pending_prompt"]`.
- Threads with no messages are hidden from the sidebar, and `reset_chat` reuses an empty thread instead of creating another.

Theme colours are in `.streamlit/config.toml`. The inline CSS in `frontend.py` targets `st-key-*` classes, which Streamlit generates from `key=` values, so renaming a key means updating the CSS. It also relies on Streamlit's internal `data-testid` names, so check the sidebar and dialog after upgrading Streamlit. The `stDialog` rules apply to every dialog.
