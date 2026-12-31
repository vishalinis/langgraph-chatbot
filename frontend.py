import logging
import uuid

import streamlit as st
from backend import chatbot, delete_thread, retrieve_all_threads
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

st.set_page_config(page_title="LangGraph Chatbot", page_icon="💬")

AVATARS = {"user": ":material/person:", "assistant": ":material/smart_toy:"}

SUGGESTIONS = [
    "Explain LangGraph in simple terms",
    "Write a Python function to reverse a string",
    "Give me 3 project ideas for a beginner",
]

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
    .st-key-welcome { padding-top: 14vh; }
    </style>
    """)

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


def ask(prompt):
    # Remember the clicked suggestion so the next run sends it
    st.session_state["pending_prompt"] = prompt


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

# welcome screen for an empty chat
if not st.session_state["message_history"] and not user_input:
    with st.container(key="welcome"):
        st.header("How can I help you today?")
        st.caption("Type a message below, or start with one of these:")
        for suggestion in SUGGESTIONS:
            st.button(suggestion, on_click=ask, args=(suggestion,))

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

        def ai_only_stream(text: str):
            for message_chunk, metadata in chatbot.stream(
                {"messages": [HumanMessage(content=text)]},
                config=CONFIG,
                stream_mode="messages",
            ):
                if isinstance(message_chunk, AIMessage):
                    # yield only assistant tokens
                    yield message_chunk.content

        try:
            ai_message = st.write_stream(ai_only_stream(user_input))
        except Exception:
            # Full details go to the terminal; the user sees a short message
            logging.exception("Chatbot request failed")
            ai_message = "Sorry, something went wrong. Please try again."
            st.error(ai_message)

    st.session_state["message_history"].append(
        {"role": "assistant", "content": ai_message}
    )

    # The sidebar was drawn before this message, so rerun once to show the new title
    if len(st.session_state["message_history"]) == 2:
        st.rerun()
