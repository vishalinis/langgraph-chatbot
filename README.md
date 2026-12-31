# LangGraph Chatbot

A simple AI chatbot built with [LangGraph](https://langchain-ai.github.io/langgraph/), [Streamlit](https://streamlit.io/) and [Ollama](https://ollama.com/).

**[Try the live app](https://v7i-langgraph-chatbot.streamlit.app/)**

> **Note:** This project runs on Ollama with the `llama3.2:3b` model. OpenAI is not enabled for the demo.
> Ollama runs on your own computer, so the live app shows the interface but can't generate replies. To chat with the bot, run the project locally using the steps below.

![LangGraph Chatbot showing a conversation and the sidebar](docs/screenshot.png)

## Features

- Replies stream in as they are generated
- The bot remembers earlier messages in each conversation
- Multiple conversations, listed in the sidebar by their first message
- Example questions to start a new chat
- Black and red theme, with a light mode button

## Setup

You need Python 3.11 or newer and [Ollama](https://ollama.com/download).

1. Clone the project:

   ```
   git clone https://github.com/vishalinis/langgraph-chatbot.git
   cd langgraph-chatbot
   ```

2. Create and activate a virtual environment:

   ```
   python -m venv .venv
   .venv\Scripts\activate
   ```

   On macOS or Linux, activate it with `source .venv/bin/activate`.

3. Install the packages:

   ```
   pip install -r requirements.txt
   ```

4. Download the model, and keep Ollama running while you use the app:

   ```
   ollama pull llama3.2:3b
   ```

## Run

```
python -m streamlit run frontend.py
```

The app opens at http://localhost:8501.

## How it works

```
frontend.py  ->  LangGraph (chat_node <-> tools)  ->  Ollama
                        |
                  SqliteSaver (saves each conversation in chatbot.db)
```

Each conversation has its own `thread_id`. The app sends only the new message, and LangGraph's checkpointer adds the earlier ones.

| File | Purpose |
|---|---|
| `backend.py` | The LangGraph graph, the model and the chat memory |
| `frontend.py` | The Streamlit chat page and sidebar |
| `.streamlit/config.toml` | Theme colours |
| `requirements.txt` | Python packages |

## Customise

- **Model:** change `ChatOpenAI(model=...)` in `backend.py`
- **Example questions:** edit `SUGGESTIONS` in `frontend.py`
- **Colours:** edit `.streamlit/config.toml`, and `DARK_CSS` in `frontend.py` for dark mode

## Limitations

- There are no user accounts, so everyone who opens the same app can see and delete all conversations.
- On the live app, conversations can be lost when it restarts.
