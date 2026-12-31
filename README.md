# LangGraph Chatbot

A simple AI chatbot built with [LangGraph](https://langchain-ai.github.io/langgraph/), [Streamlit](https://streamlit.io/) and OpenAI.

**[Try the live app](https://v7i-langgraph-chatbot.streamlit.app/)**

![LangGraph Chatbot showing a conversation and the sidebar](docs/screenshot.png)

## Features

- Replies stream in as they are generated
- The bot remembers earlier messages in each conversation
- Multiple conversations, listed in the sidebar by their first message
- Example questions to start a new chat
- Custom theme

## Setup

You need Python 3.11 or newer and an [OpenAI API key](https://platform.openai.com/api-keys).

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

4. Create a file named `.env` in the project folder with your key:

   ```
   OPENAI_API_KEY=your-key-here
   ```

   Git ignores this file. Never commit your key.

## Run

```
streamlit run frontend.py
```

The app opens at http://localhost:8501.

## How it works

```
frontend.py  ->  LangGraph (START -> chat_node -> END)  ->  OpenAI
                        |
                  InMemorySaver (saves each conversation)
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
- **Colours:** edit `.streamlit/config.toml`

## Limitations

- Conversations are kept in memory, so they are lost when the app restarts.
- Refreshing the page starts a new session with an empty sidebar.
