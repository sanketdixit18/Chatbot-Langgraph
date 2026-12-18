# """
# Core chatbot logic — refactored (not rewritten) from chatbot.ipynb.

# Original notebook implementation preserved as-is:
# - Model: ChatGroq("openai/gpt-oss-120b", temperature=0)
# - State: TypedDict with a single `messages` field using add_messages
# - Graph: single `chat_node` wired START -> chat_node -> END
# - Checkpointer: InMemorySaver, addressed via {"configurable": {"thread_id": ...}}

# The only change made here is wrapping this logic in functions so a UI
# (app.py) can import and call it. No model, prompt, or graph behavior
# was altered.
# """
# import os
# from typing import Annotated, TypedDict

# from dotenv import load_dotenv
# from langchain_core.messages import BaseMessage, HumanMessage
# # from langchain_google_genai import ChatGoogleGenerativeAI
# from langchain_groq import ChatGroq
# from langgraph.checkpoint.sqlite import SqliteSaver
# from langgraph.graph import END, START, StateGraph
# from langgraph.graph.message import add_messages
# import time
# import sqlite3

# load_dotenv()

# if not os.getenv("GROQ_API_KEY"):
#     raise EnvironmentError(
#         "GROQ_API_KEY is not set. Copy .env.example to .env and add your key."
#     )

# # --- from the notebook: model ---
# llm = ChatGroq(
#     model="openai/gpt-oss-120b",
#     temperature=0,
# )


# # --- from the notebook: state definition ---
# class ChatState(TypedDict):
#     """Conversation state: a running list of messages, merged via add_messages."""

#     messages: Annotated[list[BaseMessage], add_messages]


# # --- from the notebook: the single graph node ---
# def chat_node(state: ChatState) -> dict:
#     """Send the current message history to the LLM and return its reply."""
#     messages = state["messages"]
#     response = llm.invoke(messages)
#     return {"messages": [response]}


# # def build_chatbot():
# #     """Compile the LangGraph chatbot graph with an in-memory checkpointer.

# #     Same graph shape as the notebook: START -> chat_node -> END,
# #     compiled with an InMemorySaver checkpointer for per-thread memory.
# #     """
# #     conn=sqlite3.connect(database='chatbot.db',check_same_thread=False)
# #     checkpointer = SqliteSaver(conn=conn)
# #     graph = StateGraph(ChatState)

# #     graph.add_node("chat_node", chat_node)
# #     graph.add_edge(START, "chat_node")
# #     graph.add_edge("chat_node", END)

# #     return graph.compile(checkpointer=checkpointer)

# def build_chatbot():
#     global checkpointer

#     conn = sqlite3.connect(
#         database="chatbot.db",
#         check_same_thread=False
#     )

#     checkpointer = SqliteSaver(conn=conn)

#     graph = StateGraph(ChatState)

#     graph.add_node("chat_node", chat_node)
#     graph.add_edge(START, "chat_node")
#     graph.add_edge("chat_node", END)

#     return graph.compile(checkpointer=checkpointer)


# # Singleton compiled graph, reused across requests so thread memory persists
# # for the lifetime of the Streamlit process.
# chatbot = build_chatbot()


# # def get_ai_response(user_message: str, thread_id: str) -> str:
# #     """
# #     Send a user message to the chatbot for a given conversation thread
# #     and return the AI's text response.

# #     This mirrors the notebook's invoke pattern exactly:
# #         chatbot.invoke({"messages": [HumanMessage(...)]}, config=config)
# #     """
# #     config = {"configurable": {"thread_id": thread_id}}
# #     result = chatbot.invoke(
# #         {"messages": [HumanMessage(content=user_message)]},
# #         config=config,
# #     )
# #     return result["messages"][-1].content

# # def stream_ai_response(user_message: str, thread_id: str):
# #     """
# #     Stream the AI response token-by-token for a given conversation thread.
# #     """

# #     config = {
# #         "configurable": {
# #             "thread_id": thread_id
# #         }
# #     }

# #     for message, metadata in chatbot.stream(
# #         {
# #             "messages": [
# #                 HumanMessage(content=user_message)
# #             ]
# #         },
# #         config=config,
# #         stream_mode="messages"
# #     ):
# #         # Only stream AI-generated content
# #         if message.content:
# #             yield message.content


# def get_config(thread_id: str):
#     return {
#         "configurable": {
#             "thread_id": thread_id
#         },
#         "metadata": {
#             "thread_id": thread_id
#         },
#         "run_name": "chat_turn"
#     }


# def stream_ai_response(user_message: str, thread_id: str):

#     config = get_config(thread_id)

#     buffer = ""
#     last_flush = time.time()

#     for message, metadata in chatbot.stream(
#         {
#             "messages": [
#                 HumanMessage(content=user_message)
#             ]
#         },
#         config=config,
#         stream_mode="messages",
#     ):

#         if not message.content:
#             continue

#         buffer += message.content

#         if time.time() - last_flush >= 0.03:
#             yield buffer
#             buffer = ""
#             last_flush = time.time()

#     if buffer:
#         yield buffer



# # def stream_ai_response(user_message: str, thread_id: str):
# #     config = {
# #         "configurable": {
# #             "thread_id": thread_id
# #         }
# #     }

# #     buffer = ""
# #     last_flush = time.time()

# #     for message, metadata in chatbot.stream(
# #         {
# #             "messages": [
# #                 HumanMessage(content=user_message)
# #             ]
# #         },
# #         config=config,
# #         stream_mode="messages",
# #     ):
# #         if not message.content:
# #             continue

# #         buffer += message.content

# #         # Send chunks smoothly every ~30ms
# #         if time.time() - last_flush >= 0.03:
# #             yield buffer
# #             buffer = ""
# #             last_flush = time.time()

# #     # Send anything remaining
# #     if buffer:
# #         yield buffer


# def get_thread_messages(thread_id: str):
#     """
#     Get the saved messages for a specific LangGraph thread.
#     """
#     config = {
#         "configurable": {
#             "thread_id": thread_id
#         }
#     }

#     state = chatbot.get_state(config)

#     if not state or not state.values:
#         return []

#     messages = state.values.get("messages", [])

#     return [
#         {
#             "role": "user" if message.type == "human" else "assistant",
#             "content": message.content
#         }
#         for message in messages
#         if message.type in ["human", "ai"]
#     ]


# def retrieve_all_threads():
#     all_threads = set()
#     for checkpoint in checkpointer.list(None):
#         all_threads.add(checkpoint.config['configurable']['thread_id'])

#     return list(all_threads)




import os
import time
import sqlite3
import requests

from typing import TypedDict, Annotated

from dotenv import load_dotenv

from langchain_core.messages import (
    BaseMessage,
    HumanMessage,
)

from langchain_core.tools import tool
from langchain_groq import ChatGroq

from langchain_community.tools import DuckDuckGoSearchRun

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver


# -----------------------------
# 1. Environment Variables
# -----------------------------

load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    raise EnvironmentError("GROQ_API_KEY is not set.")

# -----------------------------
# 2. LLM
# -----------------------------

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0
)


# -----------------------------
# 3. Tools
# -----------------------------

# DuckDuckGo Search Tool
search_tool = DuckDuckGoSearchRun(
    region="us-en"
)


# Calculator Tool
@tool
def calculator(
    first_num: float,
    second_num: float,
    operation: str
) -> dict:
    """
    Perform basic arithmetic operations.

    Supported operations:
    add, sub, mul, div
    """

    try:

        if operation == "add":
            result = first_num + second_num

        elif operation == "sub":
            result = first_num - second_num

        elif operation == "mul":
            result = first_num * second_num

        elif operation == "div":

            if second_num == 0:
                return {
                    "error": "Division by zero is not allowed"
                }

            result = first_num / second_num

        else:
            return {
                "error": f"Unsupported operation: {operation}"
            }

        return {
            "first_num": first_num,
            "second_num": second_num,
            "operation": operation,
            "result": result
        }

    except Exception as e:
        return {"error": str(e)}


# Stock Price Tool
@tool
def get_stock_price(symbol: str) -> dict:
    """
    Fetch the latest stock quote using Alpha Vantage.
    Requires ALPHA_VANTAGE_API_KEY in the .env file.
    """

    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")

    if not api_key:
        return {"error": "Alpha Vantage API key is missing."}

    try:

        response = requests.get(
            "https://www.alphavantage.co/query",
            params={
                "function": "GLOBAL_QUOTE",
                "symbol": symbol,
                "apikey": api_key
            },
            timeout=15
        )

        response.raise_for_status()

        return response.json()

    except requests.RequestException as e:
        return {"error": str(e)}


# Register all tools
tools = [
    search_tool,
    get_stock_price,
    calculator
]

# Bind tools to LLM
llm_with_tools = llm.bind_tools(tools)


# -----------------------------
# 4. State Definition
# -----------------------------

class ChatState(TypedDict):

    messages: Annotated[
        list[BaseMessage],
        add_messages
    ]


# -----------------------------
# 5. Chat Node
# -----------------------------

def chat_node(state: ChatState) -> dict:
    """
    LLM decides whether to answer
    or call a tool.
    """

    messages = state["messages"]

    response = llm_with_tools.invoke(messages)

    return {
        "messages": [response]
    }


# -----------------------------
# 6. SQLite Checkpointer
# -----------------------------

conn = sqlite3.connect(
    database="chatbot.db",
    check_same_thread=False
)

checkpointer = SqliteSaver(conn=conn)

# Initialize SQLite checkpoint tables
checkpointer.setup()


# -----------------------------
# 7. Build LangGraph
# -----------------------------

graph = StateGraph(ChatState)

graph.add_node("chat_node", chat_node)
graph.add_node("tools", ToolNode(tools))

graph.add_edge(START, "chat_node")

# Decide whether to call a tool or finish
graph.add_conditional_edges(
    "chat_node",
    tools_condition
)

# Return tool result to LLM
graph.add_edge("tools", "chat_node")


# Compile graph with persistent memory
chatbot = graph.compile(
    checkpointer=checkpointer
)


# -----------------------------
# 8. Thread Configuration
# -----------------------------

def get_config(thread_id: str):

    return {
        "configurable": {
            "thread_id": thread_id
        },
        "metadata": {
            "thread_id": thread_id
        },
        "run_name": "chat_turn"
    }


# -----------------------------
# 9. Streaming AI Response
# -----------------------------

def stream_ai_response(
    user_message: str,
    thread_id: str
):
    """
    Stream the final LLM response for a conversation.

    Tool calls are handled internally by LangGraph.
    """

    config = get_config(thread_id)

    buffer = ""
    last_flush = time.time()

    for message, metadata in chatbot.stream(
        {
            "messages": [
                HumanMessage(content=user_message)
            ]
        },
        config=config,
        stream_mode="messages"
    ):

        # Only stream messages generated by the LLM node
        if metadata.get("langgraph_node") != "chat_node":
            continue

        # Ignore non-AI messages
        if getattr(message, "type", None) not in (
            "ai",
            "AIMessageChunk"
        ):
            continue

        content = message.content

        # Handle normal text responses
        if isinstance(content, str):
            text_chunk = content

        # Handle block-based content
        elif isinstance(content, list):
            text_chunk = "".join(
                block.get("text", "")
                for block in content
                if isinstance(block, dict)
                and block.get("type") == "text"
            )

        else:
            continue

        if not text_chunk:
            continue

        buffer += text_chunk

        # Flush approximately every 30ms
        if time.time() - last_flush >= 0.03:

            yield buffer

            buffer = ""
            last_flush = time.time()

    # Yield remaining content
    if buffer:
        yield buffer


# -----------------------------
# 10. Get Conversation History
# -----------------------------

def get_thread_messages(thread_id: str):
    """
    Retrieve all saved messages
    for a particular conversation.
    """

    config = get_config(thread_id)

    state = chatbot.get_state(config)

    if not state or not state.values:
        return []

    messages = state.values.get(
        "messages",
        []
    )

    history = []

    for message in messages:

        if message.type not in ["human", "ai"]:
            continue

        history.append({
            "role": (
                "user"
                if message.type == "human"
                else "assistant"
            ),
            "content": message.content
        })

    return history


# -----------------------------
# 11. Retrieve All Threads
# -----------------------------

def retrieve_all_threads():
    """
    Retrieve all unique conversation IDs
    stored in SQLite.
    """

    all_threads = set()

    for checkpoint in checkpointer.list(None):

        thread_id = checkpoint.config.get(
            "configurable", {}
        ).get("thread_id")

        if thread_id:
            all_threads.add(thread_id)

    return list(all_threads)
