from langgraph.graph import StateGraph, START, END
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.message import add_messages
from dotenv import load_dotenv
from pathlib import Path
import sqlite3

load_dotenv()

llm = ChatOpenAI(model="gpt-6-luna")

class ChatState(TypedDict): 
    messages: Annotated[list[BaseMessage], add_messages]
    
    

def chat_node(state: ChatState) -> ChatState:
    response = llm.invoke(state["messages"])
    # add_messages appends this to the existing history
    return {"messages": [response]}

# Keep the database next to this file, whatever folder the app is started from
DB_PATH = Path(__file__).with_name("chatbot.db")

conn = sqlite3.connect(database=DB_PATH, check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)

graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_edge(START, "chat_node")
graph.add_edge("chat_node", END)

chatbot = graph.compile(checkpointer=checkpointer)

def retrieve_all_threads():
    # list() returns newest checkpoints first; reverse it so threads come out
    # oldest first. A dict removes duplicates but, unlike a set, keeps the order.
    checkpoints = reversed(list(checkpointer.list(None)))
    thread_ids = (c.config.get("configurable", {})["thread_id"] for c in checkpoints)
    return list(dict.fromkeys(thread_ids))
