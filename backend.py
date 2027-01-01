from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage, SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from datetime import datetime
from dotenv import load_dotenv
from pathlib import Path
from pydantic import SecretStr
from urllib.parse import urlparse
import os
import socket
import sqlite3

load_dotenv()

# Hugging Face's API is OpenAI-compatible, so ChatOpenAI works with a different URL and key
# llm = ChatOpenAI(
#     model="meta-llama/Llama-3.2-3B",
#     base_url="https://router.huggingface.co/v1",
#     api_key=SecretStr(os.environ["HUGGINGFACEAPI_TOKEN"]),
# )

llm = ChatOpenAI(
    model="llama3.2:3b",
    base_url="http://localhost:11434/v1",
    api_key=SecretStr("ollama"),  # any text works, Ollama ignores it
    temperature=0.2,  # low, for more consistent answers and tool choices
)

# To go back to OpenAI (uses OPENAI_API_KEY), comment out the block above and uncomment this:
# llm = ChatOpenAI(model="gpt-6-luna")


def model_available():
    """False if the model should be on this machine (Ollama) but isn't running."""
    url = urlparse(getattr(llm, "openai_api_base", None) or "")
    if url.hostname not in ("localhost", "127.0.0.1"):
        return True  # a hosted model
    try:
        socket.create_connection((url.hostname, url.port or 80), timeout=0.5).close()
        return True
    except OSError:
        return False


# Tools the agent can use. The model reads the docstring to decide when to call one.
@tool
def get_current_time() -> str:
    """Get the current local date and time.

    Use for questions about today's date, the day of the week or the time now.
    """
    return datetime.now().strftime("%A, %d %B %Y, %I:%M %p")


@tool
def multiply(a: float, b: float) -> float:
    """Multiply two numbers and return the exact product.

    Use for multiplication only, not other maths.
    """
    return a * b


tools = [get_current_time, multiply]

# Test tool calling after editing this. With llama3.2:3b, asking for Markdown code
# blocks made the model print its tool calls as text instead of running them.
SYSTEM_PROMPT = """You are a friendly assistant in a chatbot built with LangGraph, \
a Python library for building AI agents as graphs of steps.

Answer the question first, then explain briefly in simple words. \
If you are not sure about something, say so. \
If a tool result does not help answer the question, ignore it and do not mention it."""


class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


def chat_node(state: ChatState) -> ChatState:
    # Added on every call but not saved, so edits also apply to old conversations
    messages = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
    # The reply is either a normal answer or a request to call a tool
    response = llm.bind_tools(tools).invoke(messages)
    # add_messages appends this to the existing history
    return {"messages": [response]}


# Keep the database next to this file, whatever folder the app is started from
DB_PATH = Path(__file__).with_name("chatbot.db")

conn = sqlite3.connect(database=DB_PATH, check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)

graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_node("tools", ToolNode(tools))
graph.add_edge(START, "chat_node")
# If the model asked for a tool, go to "tools", otherwise finish (END)
graph.add_conditional_edges("chat_node", tools_condition, ["tools", END])
# Give the tool's result back to the model so it can answer
graph.add_edge("tools", "chat_node")

chatbot = graph.compile(checkpointer=checkpointer)


def retrieve_all_threads():
    # list() returns newest checkpoints first; reverse it so threads come out
    # oldest first. A dict removes duplicates but, unlike a set, keeps the order.
    checkpoints = reversed(list(checkpointer.list(None)))
    thread_ids = (c.config.get("configurable", {})["thread_id"] for c in checkpoints)
    return list(dict.fromkeys(thread_ids))


def delete_thread(thread_id):
    # Permanently removes the conversation from the database
    checkpointer.delete_thread(thread_id)
