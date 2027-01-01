import logging
import uuid

import streamlit as st
from backend import chatbot, delete_thread, model_available, retrieve_all_threads
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

st.set_page_config(page_title="LangGraph Chatbot", page_icon="💬")

AVATARS = {"user": ":material/person:", "assistant": ":material/smart_toy:"}

SUGGESTIONS = [
    "Explain LangGraph in simple terms, with one everyday example",
    "Write a Python function to reverse a string, and explain each line",
    "What day is it today, and what is 47 × 89?",  # uses both tools
]

REPO_URL = "https://github.com/vishalinis/langgraph-chatbot"

# Shown when Ollama can't be reached, which is always the case on the hosted demo
DEMO_NOTICE = (
    "**Demo preview: AI replies are turned off here.** This chatbot runs on Ollama, "
    "a local AI model, which isn't available on this server. OpenAI is not enabled "
    "for the demo. You can still explore the interface, or "
    f"[run it locally]({REPO_URL}#setup) to chat with the bot."
)
DEMO_REPLY = (
    "This is a demo preview, so I can't reply here. The chatbot runs on Ollama, a local "
    f"AI model. To chat with it, [run the project locally]({REPO_URL}#setup)."
)

TAGLINE = (
    "An AI chatbot built with LangGraph, Streamlit and Ollama, with tool calling, "
    "streaming replies and saved conversations."
)
ABOUT = f"""
- **Agent workflow:** LangGraph runs the chat, and the model decides when to use a tool
- **Model:** Llama 3.2, running locally through Ollama
- **Memory:** each conversation is saved in SQLite, so you can return to it later
- **Interface:** Streamlit, with streaming replies, multiple chats and dark and light themes

[View the code on GitHub]({REPO_URL})
"""

# Small tweaks the theme in .streamlit/config.toml can't do
st.html("""
    <style>
    .block-container { padding-top: 5rem; }
    .st-key-chat_list { gap: 0.25rem; }
    .st-key-chat_list button {
        justify-content: flex-start;
        text-align: left;
        padding: 0.4rem 0.75rem;
    }
    /* long titles stay on one line, with the delete button beside them */
    .st-key-chat_list [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 0.25rem; }
    .st-key-chat_list [data-testid="stColumn"] { min-width: 0; }
    .st-key-chat_list button > div { min-width: 0; }
    .st-key-chat_list button p { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .st-key-chat_list [class*="st-key-delete_"] button { justify-content: center; padding: 0.4rem 0; }
    /* dialogs in the centre of the page */
    [data-testid="stDialog"] > div { padding-block: 2rem; }
    [data-testid="stDialog"] [role="dialog"] { margin: auto; }
    /* text lines close together, with more space before the button */
    [data-testid="stDialog"] [data-testid="stVerticalBlock"] { gap: 0.25rem; }
    [data-testid="stDialog"] [data-testid="stCaptionContainer"] { margin-bottom: 0; }
    [data-testid="stDialog"] [data-testid="stCaptionContainer"] p { margin: 0; }
    .st-key-confirm_delete { margin-top: 1.25rem; }
    .st-key-welcome { padding-top: 4vh; }
    </style>
    """)

# Dark colours, added on top of the light theme unless the visitor picks light mode.
# Streamlit's own theme setting is shared by every visitor, so it can't be used here.
DARK_CSS = """
    <style>
    .stApp { color-scheme: dark; }
    .stApp, [data-testid="stHeader"], [data-testid="stBottom"] > div { background: #0A0A0A; }
    [data-testid="stSidebar"] { background: #141414; }
    .stApp, [data-testid="stSidebar"], [data-testid="stDialog"] [role="dialog"],
    .stApp :is(h1, h2, h3, h4, h5, h6), [data-testid="stText"],
    [data-testid="stHeader"] button, [data-testid="stSidebar"] button,
    [data-testid="stChatInput"] textarea, [data-testid="stDialog"] button { color: #F2F2F2; }
    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #A8A8A8 !important; }
    [data-testid="stMarkdownContainer"] a { color: #FF6B6B; }
    [data-testid="stDialog"] [role="dialog"] { background: #141414; border: 1px solid #3A3A3A; }
    [data-testid="stDialog"] [role="dialog"] > div:first-child,
    [data-testid="stDialog"] [data-testid="stText"] * { color: #F2F2F2; }
    [data-testid="stBaseButton-secondary"] {
        background: #1F1F1F; border-color: #3A3A3A; color: #F2F2F2;
    }
    [data-testid="stBaseButton-secondary"]:hover { border-color: #FF6B6B; color: #FF6B6B; }
    [data-testid="stBaseButton-tertiary"]:hover { color: #FF6B6B !important; }
    [data-testid="stChatInput"] > div, [data-testid="stChatInput"] [data-baseweb] {
        background: #1F1F1F;
    }
    [data-testid="stChatInput"] textarea { caret-color: #F2F2F2; }
    [data-testid="stChatInput"] textarea::placeholder { color: #A8A8A8; }
    [data-testid="stChatInputSubmitButton"] { color: #A8A8A8; }
    [data-testid="stChatMessage"] :is([data-testid="stMarkdownContainer"], th, td) { color: #F2F2F2; }
    [data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) { background: #1A1A1A; }
    [data-testid="stChatMessageAvatarCustom"] { background: #1F1F1F; border-color: #3A3A3A; }
    [data-testid="stChatMessageAvatarCustom"] * { color: #F2F2F2; }
    [data-testid="stMarkdownContainer"] code { background: #1F1F1F; color: #FF8A8A; }
    [data-testid="stCode"] pre, [data-testid="stCode"] code { background: #141414; color: #F2F2F2; }
    [data-testid="stCode"] .token:is(.keyword, .boolean, .builtin) { color: #FF6B6B; }
    [data-testid="stCode"] .token:is(.string, .triple-quoted-string) { color: #F5C08A; }
    [data-testid="stCode"] .token:is(.function, .class-name) { color: #FFFFFF; }
    [data-testid="stCode"] .token:is(.number, .decorator) { color: #FFB86B; }
    [data-testid="stCode"] .token:is(.operator, .punctuation) { color: #CCCCCC; }
    [data-testid="stCode"] .token.comment { color: #8F8F8F; }
    [data-testid="stMarkdownContainer"] :is(th, td, hr) { border-color: #3A3A3A; }
    [data-testid="stExpander"] details { background: #141414; border-color: #3A3A3A; }
    [data-testid="stExpander"] summary { color: #F2F2F2; }
    [data-testid="stExpander"] summary:hover { color: #FF6B6B; }
    [data-testid="stAlertContentInfo"] [data-testid="stMarkdownContainer"] { color: #F2F2F2; }
    [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {
        background: #1F1212; border: 1px solid #7F1D1D;
    }
    [data-testid="stAlertContentError"] [data-testid="stMarkdownContainer"] { color: #FFB4B4; }
    </style>
    """

# **************************************** utility functions *************************


def generate_thread_id():
    # A string, because that's how the database returns thread ids
    return str(uuid.uuid4())


def reset_chat():
    # Reuse an empty chat if there is one, so they don't pile up in the sidebar
    for thread_id in st.session_state["chat_threads"]:
        if not load_conversation(thread_id):
            break
    else:
        thread_id = generate_thread_id()
        add_thread(thread_id)

    st.session_state["thread_id"] = thread_id
    st.session_state["message_history"] = []


def add_thread(thread_id):
    if thread_id not in st.session_state["chat_threads"]:
        st.session_state["chat_threads"].append(thread_id)


def load_conversation(thread_id):
    state = chatbot.get_state(config={"configurable": {"thread_id": thread_id}})
    # Check if messages key exists in state values, return empty list if not
    return state.values.get("messages", [])


def get_thread_title(thread_id, max_length=22):
    # Use the first user message as the title
    for msg in load_conversation(thread_id):
        if isinstance(msg, HumanMessage):
            title = " ".join(str(msg.content).split())
            return (
                title
                if len(title) <= max_length
                else title[:max_length].rstrip() + "..."
            )
    return None  # empty chat


def open_chat(thread_id):
    st.session_state["thread_id"] = thread_id
    st.session_state["message_history"] = [
        {
            "role": "user" if isinstance(msg, HumanMessage) else "assistant",
            "content": msg.content,
        }
        for msg in load_conversation(thread_id)
        # Hide the agent's tool calls and tool results
        if isinstance(msg, (HumanMessage, AIMessage)) and msg.content
    ]


def delete_chat(thread_id):
    delete_thread(thread_id)
    if thread_id in st.session_state["chat_threads"]:
        st.session_state["chat_threads"].remove(thread_id)
    # If the deleted chat was open, show an empty one instead
    if thread_id == st.session_state["thread_id"]:
        reset_chat()


@st.dialog("Delete chat?")
def confirm_delete(thread_id, title):
    st.caption("This can't be undone.")
    st.text(title)
    if st.button(
        "Delete chat",
        key="confirm_delete",
        type="primary",
        on_click=delete_chat,
        args=(thread_id,),
    ):
        st.rerun()  # closes the dialog


def toggle_theme():
    # Kept in the page address, so the choice survives a refresh
    st.query_params["theme"] = "light" if is_dark() else "dark"


def is_dark():
    # Dark unless the visitor has chosen light
    return st.query_params.get("theme") != "light"


@st.cache_data(ttl=30, show_spinner=False)
def is_model_available():
    # Cached so the check doesn't run on every click
    return model_available()


def ask(prompt):
    # Remember the clicked suggestion so the next run sends it
    st.session_state["pending_prompt"] = prompt


if is_dark():
    st.html(DARK_CSS)

# **************************************** Session Setup ******************************

if "message_history" not in st.session_state:
    st.session_state["message_history"] = []

if "thread_id" not in st.session_state:
    st.session_state["thread_id"] = generate_thread_id()

if "chat_threads" not in st.session_state:
    st.session_state["chat_threads"] = retrieve_all_threads()

add_thread(st.session_state["thread_id"])

# **************************************** Sidebar UI *********************************

chat_to_delete = None

with st.sidebar:
    st.subheader("💬 LangGraph Chatbot")

    # on_click callbacks run before the page is redrawn, so the list is always up to date
    st.button(
        "New chat",
        icon=":material/add:",
        type="primary",
        use_container_width=True,
        on_click=reset_chat,
    )

    st.button(
        "Light mode" if is_dark() else "Dark mode",
        key="toggle_theme",
        icon=":material/light_mode:" if is_dark() else ":material/dark_mode:",
        use_container_width=True,
        on_click=toggle_theme,
    )

    st.caption("My conversations")

    # Skip empty chats: they have no title yet
    chats = [
        (t, get_thread_title(t)) for t in reversed(st.session_state["chat_threads"])
    ]
    chats = [(thread_id, title) for thread_id, title in chats if title]

    if not chats:
        st.caption("Your chats will appear here.")

    with st.container(key="chat_list"):
        for thread_id, title in chats:
            is_open = thread_id == st.session_state["thread_id"]
            title_col, delete_col = st.columns([5, 1], vertical_alignment="center")
            title_col.button(
                title,
                key=str(thread_id),
                type="secondary" if is_open else "tertiary",
                use_container_width=True,
                on_click=open_chat,
                args=(thread_id,),
            )
            if delete_col.button(
                "",
                key=f"delete_{thread_id}",
                icon=":material/delete:",
                type="tertiary",
                help="Delete chat",
                use_container_width=True,
            ):
                chat_to_delete = (thread_id, title)

if chat_to_delete:
    confirm_delete(*chat_to_delete)

# **************************************** Main UI ************************************

typed_input = st.chat_input("Ask me anything...")
user_input = typed_input or st.session_state.pop("pending_prompt", None)

if not is_model_available():
    st.info(DEMO_NOTICE, icon=":material/info:")

# welcome screen for an empty chat
if not st.session_state["message_history"] and not user_input:
    with st.container(key="welcome"):
        st.header("How can I help you today?")
        st.markdown(TAGLINE)
        st.caption("Type a message below, or start with one of these:")
        for suggestion in SUGGESTIONS:
            st.button(suggestion, on_click=ask, args=(suggestion,))
        with st.expander("About this project", icon=":material/info:"):
            st.markdown(ABOUT)

# loading the conversation history
for message in st.session_state["message_history"]:
    with st.chat_message(message["role"], avatar=AVATARS[message["role"]]):
        st.markdown(message["content"])

if user_input:

    # first add the message to message_history
    st.session_state["message_history"].append({"role": "user", "content": user_input})
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(user_input)

    CONFIG: RunnableConfig = {
        "configurable": {"thread_id": st.session_state["thread_id"]}
    }

    # stream the assistant's reply
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):

        # Shows what the agent is doing until the reply starts
        step = st.empty()
        step.status("Thinking...")

        def ai_only_stream(text: str):
            for mode, data in chatbot.stream(
                {"messages": [HumanMessage(content=text)]},
                config=CONFIG,
                stream_mode=["messages", "updates"],
            ):
                if mode == "messages":
                    message_chunk, metadata = data
                    # yield only assistant text (tool-call chunks have no content)
                    if isinstance(message_chunk, AIMessage) and message_chunk.content:
                        step.empty()
                        yield message_chunk.content
                elif "tools" in data:  # the tools have finished
                    step.status("Writing the answer...")
                elif "chat_node" in data:  # the model has finished a turn
                    calls = data["chat_node"]["messages"][-1].tool_calls
                    if calls:
                        names = ", ".join(dict.fromkeys(c["name"] for c in calls))
                        step.status(f"Using `{names}`...")

        try:
            ai_message = st.write_stream(ai_only_stream(user_input))
        except Exception:
            # Full details go to the terminal; the user sees a short message
            logging.exception("Chatbot request failed")
            if model_available():
                ai_message = "Sorry, something went wrong. Please try again."
                st.error(ai_message)
            else:
                ai_message = DEMO_REPLY
                st.markdown(ai_message)

    step.empty()  # in case the request failed or the reply had no text
    st.session_state["message_history"].append(
        {"role": "assistant", "content": ai_message}
    )

    # The sidebar was drawn before this message, so rerun once to show the new title
    if len(st.session_state["message_history"]) == 2:
        st.rerun()
