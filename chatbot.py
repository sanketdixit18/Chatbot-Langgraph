


# import os
# import time
# import sqlite3
# import tempfile
# import requests

# from typing import TypedDict, Annotated, Any, Dict, List

# from dotenv import load_dotenv

# from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
# from langchain_core.tools import tool
# from langchain_core.runnables import RunnableConfig

# from langchain_groq import ChatGroq
# from langchain_huggingface import HuggingFaceEmbeddings
# from langchain_text_splitters import RecursiveCharacterTextSplitter

# from langchain_community.document_loaders import PyPDFLoader
# from langchain_community.tools import DuckDuckGoSearchRun
# from langchain_community.vectorstores import FAISS

# from langgraph.graph import StateGraph, START
# from langgraph.graph.message import add_messages
# from langgraph.prebuilt import ToolNode, tools_condition
# from langgraph.checkpoint.sqlite import SqliteSaver


# # ==========================================================
# # 1. ENVIRONMENT
# # ==========================================================

# load_dotenv()

# if not os.getenv("GROQ_API_KEY"):
#     raise EnvironmentError("GROQ_API_KEY is missing in .env")

# if not os.getenv("ALPHA_VANTAGE_API_KEY"):
#     print("Warning: ALPHA_VANTAGE_API_KEY is missing (stock tool will return an error).")


# # ==========================================================
# # 2. LLM AND EMBEDDINGS
# # ==========================================================

# llm = ChatGroq(
#     model="openai/gpt-oss-120b",
#     temperature=0,
#     max_tokens=1024,
# )

# embeddings = HuggingFaceEmbeddings(
#     model_name="sentence-transformers/all-MiniLM-L6-v2",
#     model_kwargs={"device": "cpu"},
#     encode_kwargs={"normalize_embeddings": True},
# )

# splitter = RecursiveCharacterTextSplitter(
#     chunk_size=700,
#     chunk_overlap=100,
#     separators=["\n\n", "\n", " ", ""],
# )


# # ==========================================================
# # 3. PER-THREAD PDF STORE (in memory)
# # ==========================================================

# _THREAD_STORES: Dict[str, Any] = {}           # thread_id -> FAISS store
# _THREAD_CHUNKS: Dict[str, List[Any]] = {}     # thread_id -> all chunks
# _THREAD_INFO: Dict[str, List[dict]] = {}      # thread_id -> [{name, pages, chunks}]


# def ingest_pdf(file_bytes: bytes, filename: str, thread_id: str) -> dict:
#     """Index a PDF for one conversation. Argument order: (bytes, filename, thread_id)."""

#     if not file_bytes:
#         raise ValueError("No PDF file received.")

#     thread_id = str(thread_id)

#     # Already indexed in this chat? Return the existing info.
#     for info in _THREAD_INFO.get(thread_id, []):
#         if info["name"] == filename:
#             return {"pages": info["pages"], "chunks": info["chunks"]}

#     temp_path = None

#     try:
#         with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
#             tmp.write(file_bytes)
#             temp_path = tmp.name

#         pages = PyPDFLoader(temp_path).load()

#         if not pages:
#             raise ValueError("No readable content found in PDF.")

#         for page in pages:
#             page.metadata["source"] = filename

#         chunks = splitter.split_documents(pages)

#         if not chunks:
#             raise ValueError("PDF has no extractable text (it may be a scanned PDF).")

#         if thread_id in _THREAD_STORES:
#             _THREAD_STORES[thread_id].add_documents(chunks)
#         else:
#             _THREAD_STORES[thread_id] = FAISS.from_documents(chunks, embeddings)

#         _THREAD_CHUNKS.setdefault(thread_id, []).extend(chunks)
#         _THREAD_INFO.setdefault(thread_id, []).append(
#             {"name": filename, "pages": len(pages), "chunks": len(chunks)}
#         )

#         return {"pages": len(pages), "chunks": len(chunks)}

#     finally:
#         if temp_path and os.path.exists(temp_path):
#             try:
#                 os.remove(temp_path)
#             except OSError:
#                 pass


# def thread_has_document(thread_id: str) -> bool:
#     return str(thread_id) in _THREAD_STORES


# def thread_documents(thread_id: str) -> List[dict]:
#     return list(_THREAD_INFO.get(str(thread_id), []))


# def thread_files(thread_id: str) -> List[str]:
#     return [d["name"] for d in thread_documents(thread_id)]


# def _sample_overview(thread_id: str, max_chunks: int = 5):
#     """Evenly spaced chunks across the whole document, for summaries."""
#     chunks = _THREAD_CHUNKS.get(str(thread_id), [])

#     if len(chunks) <= max_chunks:
#         return chunks

#     step = len(chunks) / max_chunks
#     return [chunks[int(i * step)] for i in range(max_chunks)]


# # ==========================================================
# # 4. TOOLS
# # ==========================================================

# search_tool = DuckDuckGoSearchRun(region="us-en")


# @tool
# def calculator(first_num: float, second_num: float, operation: str) -> dict:
#     """
#     Perform basic arithmetic.
#     Supported operations: add, sub, mul, div
#     """
#     try:
#         if operation == "add":
#             result = first_num + second_num
#         elif operation == "sub":
#             result = first_num - second_num
#         elif operation == "mul":
#             result = first_num * second_num
#         elif operation == "div":
#             if second_num == 0:
#                 return {"error": "Division by zero is not allowed."}
#             result = first_num / second_num
#         else:
#             return {"error": f"Unsupported operation: {operation}"}

#         return {
#             "first_num": first_num,
#             "second_num": second_num,
#             "operation": operation,
#             "result": result,
#         }
#     except Exception as e:
#         return {"error": str(e)}


# @tool
# def get_stock_price(symbol: str) -> dict:
#     """
#     Fetch the latest stock quote using Alpha Vantage.
#     Examples: AAPL, IBM, TSLA.
#     """
#     api_key = os.getenv("ALPHA_VANTAGE_API_KEY")

#     if not api_key:
#         return {"error": "Alpha Vantage API key is missing."}

#     try:
#         response = requests.get(
#             "https://www.alphavantage.co/query",
#             params={
#                 "function": "GLOBAL_QUOTE",
#                 "symbol": symbol.upper(),
#                 "apikey": api_key,
#             },
#             timeout=15,
#         )
#         response.raise_for_status()
#         data = response.json()

#         for key in ("Error Message", "Note", "Information"):
#             if key in data:
#                 return {"error": data[key]}

#         quote = data.get("Global Quote", {})

#         if not quote:
#             return {"error": "No stock data returned."}

#         return {
#             "symbol": quote.get("01. symbol"),
#             "price": quote.get("05. price"),
#             "change": quote.get("09. change"),
#             "change_percent": quote.get("10. change percent"),
#             "latest_trading_day": quote.get("07. latest trading day"),
#         }
#     except requests.RequestException as e:
#         return {"error": str(e)}


# @tool
# def rag_tool(
#     query: str,
#     config: RunnableConfig,
#     summarize: bool = False,
#     page: int = 0,
# ) -> dict:
#     """
#     Search the PDF(s) uploaded in this conversation.
#     - Normal question: pass the question as query.
#     - Summary of the whole document: set summarize=True.
#     - A specific page (e.g. "summarize page 3"): set page=3.
#     """
#     thread_id = str(config.get("configurable", {}).get("thread_id", ""))

#     print(f"[RAG] thread={thread_id[:8]} summarize={summarize} page={page} query={query!r}")

#     store = _THREAD_STORES.get(thread_id)

#     if store is None:
#         return {"error": "No PDF indexed for this conversation. Ask the user to upload one."}

#     try:
#         if page and page > 0:
#             docs = [
#                 c for c in _THREAD_CHUNKS.get(thread_id, [])
#                 if c.metadata.get("page") == page - 1
#             ][:4]
#         elif summarize:
#             docs = _sample_overview(thread_id, max_chunks=5)
#         else:
#             docs = store.max_marginal_relevance_search(query, k=3, fetch_k=15)

#         if not docs:
#             return {"message": "No matching content found in the PDF.", "query": query}

#         return {
#             "results": [
#                 {
#                     "text": d.page_content[:700],
#                     "source": d.metadata.get("source"),
#                     "page": d.metadata.get("page", 0) + 1,
#                 }
#                 for d in docs
#             ]
#         }
#     except Exception as e:
#         return {"error": str(e), "query": query}


# # ==========================================================
# # 5. REGISTER TOOLS
# # ==========================================================

# tools = [search_tool, get_stock_price, calculator, rag_tool]
# llm_with_tools = llm.bind_tools(tools)


# # ==========================================================
# # 6. STATE
# # ==========================================================

# class ChatState(TypedDict):
#     messages: Annotated[list[BaseMessage], add_messages]


# # ==========================================================
# # 7. CONTEXT BUILDER (keeps token usage low, never drops the current turn)
# # ==========================================================

# def build_context(messages, history_char_budget: int = 3000):
#     """
#     Keeps the CURRENT turn (last human message onward) fully intact.
#     Older history is reduced to plain human/assistant text and trimmed
#     to a character budget.
#     """
#     human_idx = [i for i, m in enumerate(messages) if m.type == "human"]

#     if not human_idx:
#         return list(messages)

#     start = human_idx[-1]
#     history, current = messages[:start], messages[start:]

#     slim = [
#         m for m in history
#         if m.type == "human"
#         or (m.type == "ai" and m.content and not getattr(m, "tool_calls", None))
#     ]

#     kept, used = [], 0

#     for m in reversed(slim):
#         size = len(str(m.content))
#         if used + size > history_char_budget:
#             break
#         kept.append(m)
#         used += size

#     kept.reverse()

#     while kept and kept[0].type != "human":
#         kept.pop(0)

#     return kept + list(current)


# # ==========================================================
# # 8. CHAT NODE
# # ==========================================================

# BASE_PROMPT = """You are an intelligent Agentic AI assistant.

# Tools:
# - DuckDuckGo search: current web information.
# - calculator: ALWAYS use for arithmetic.
# - get_stock_price: ALWAYS use for stock quotes; never invent prices.
# - rag_tool: search the user's uploaded PDF(s).

# Rules:
# - Use tools whenever appropriate and never pretend to have used a tool.
# - For general knowledge questions, answer directly.
# - Always answer the user's latest message directly. Do not just greet them."""

# PDF_PROMPT = """

# The user HAS uploaded these documents in this chat: {files}.
# - For ANY question about the document, call rag_tool first.
# - For a summary of the whole document, call rag_tool with summarize=True.
# - For a specific page, call rag_tool with page=N (for example page=3).
# - Answer ONLY from the retrieved results and mention page numbers.
# - If the results do not contain the answer, say so clearly.
# - Never say the document is unavailable."""

# NO_PDF_PROMPT = """

# No PDF is uploaded in this chat. If the user asks about a document,
# ask them to upload one from the sidebar."""


# def chat_node(state: ChatState, config: RunnableConfig) -> dict:
#     thread_id = str(config.get("configurable", {}).get("thread_id", ""))

#     system_text = BASE_PROMPT

#     if thread_has_document(thread_id):
#         system_text += PDF_PROMPT.format(files=", ".join(thread_files(thread_id)))
#     else:
#         system_text += NO_PDF_PROMPT

#     messages = [SystemMessage(content=system_text), *build_context(state["messages"])]

#     print(f"[CHAT] thread={thread_id[:8]} messages_sent={len(messages)}")

#     response = llm_with_tools.invoke(messages, config=config)

#     if response.tool_calls:
#         print("[CHAT] tool calls:", [c["name"] for c in response.tool_calls])

#     return {"messages": [response]}


# # ==========================================================
# # 9. TOOL NODE
# # ==========================================================

# tool_node = ToolNode(tools)


# # ==========================================================
# # 10. SQLITE CHECKPOINTER
# # ==========================================================

# conn = sqlite3.connect(database="chatbot.db", check_same_thread=False)
# checkpointer = SqliteSaver(conn=conn)
# checkpointer.setup()


# # ==========================================================
# # 11. GRAPH
# # ==========================================================

# graph = StateGraph(ChatState)
# graph.add_node("chat_node", chat_node)
# graph.add_node("tools", tool_node)
# graph.add_edge(START, "chat_node")
# graph.add_conditional_edges("chat_node", tools_condition)
# graph.add_edge("tools", "chat_node")

# chatbot = graph.compile(checkpointer=checkpointer)


# # ==========================================================
# # 12. CONFIG
# # ==========================================================

# def get_config(thread_id: str):
#     return {
#         "configurable": {"thread_id": str(thread_id)},
#         "metadata": {"thread_id": str(thread_id)},
#         "run_name": "chat_turn",
#     }


# # ==========================================================
# # 13. STREAMING
# # ==========================================================

# def stream_ai_response(user_message: str, thread_id: str):
#     config = get_config(thread_id)

#     buffer = ""
#     last_flush = time.time()

#     for message, metadata in chatbot.stream(
#         {"messages": [HumanMessage(content=user_message)]},
#         config=config,
#         stream_mode="messages",
#     ):
#         if metadata.get("langgraph_node") != "chat_node":
#             continue

#         content = message.content

#         if isinstance(content, str):
#             text_chunk = content
#         elif isinstance(content, list):
#             text_chunk = "".join(
#                 b.get("text", "")
#                 for b in content
#                 if isinstance(b, dict) and b.get("type") == "text"
#             )
#         else:
#             continue

#         if not text_chunk:
#             continue

#         buffer += text_chunk

#         if time.time() - last_flush >= 0.03:
#             yield buffer
#             buffer = ""
#             last_flush = time.time()

#     if buffer:
#         yield buffer


# # ==========================================================
# # 14. HISTORY
# # ==========================================================

# def get_thread_messages(thread_id: str):
#     state = chatbot.get_state(get_config(thread_id))

#     if not state or not state.values:
#         return []

#     history = []

#     for message in state.values.get("messages", []):
#         if message.type not in ("human", "ai"):
#             continue

#         content = message.content

#         if isinstance(content, list):
#             content = "".join(
#                 b.get("text", "")
#                 for b in content
#                 if isinstance(b, dict) and b.get("type") == "text"
#             )

#         # Skip tool-call turns with no visible text
#         if not content or not str(content).strip():
#             continue

#         history.append(
#             {
#                 "role": "user" if message.type == "human" else "assistant",
#                 "content": content,
#             }
#         )

#     return history


# # ==========================================================
# # 15. THREADS
# # ==========================================================

# def retrieve_all_threads():
#     all_threads = set()

#     for checkpoint in checkpointer.list(None):
#         tid = checkpoint.config.get("configurable", {}).get("thread_id")
#         if tid:
#             all_threads.add(tid)

#     return list(all_threads)


import hashlib
import json
import os
import sqlite3
import tempfile
import threading
import time
import re
from pathlib import Path
from typing import Annotated, Any, Dict, List, TypedDict

import requests
from dotenv import load_dotenv

from langchain_community.document_loaders import PyPDFLoader
from langchain_community.tools import DuckDuckGoSearchRun
from langchain_community.vectorstores import FAISS
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from langchain_text_splitters import RecursiveCharacterTextSplitter

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition


# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------
load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is missing. Add it to your local .env file or Streamlit Cloud secrets."
    )

DATA_DIR = Path(os.getenv("APP_DATA_DIR", "data"))
VECTOR_DIR = DATA_DIR / "vectorstores"
DB_PATH = DATA_DIR / "chatbot.db"
VECTOR_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Avoid duplicate model/index writes during concurrent Streamlit reruns.
_STORE_LOCK = threading.RLock()
_THREAD_STORES: Dict[str, FAISS] = {}
_THREAD_INFO: Dict[str, List[dict]] = {}


# -----------------------------------------------------------------------------
# Models
# -----------------------------------------------------------------------------
# llm = ChatGroq(
#     model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
#     temperature=0,
#     max_tokens=1200,
#     api_key=GROQ_API_KEY,
# )

llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
    temperature=0,
    max_tokens=1200,
    api_key=GROQ_API_KEY,
)

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2",
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
)

splitter = RecursiveCharacterTextSplitter(
    chunk_size=700,
    chunk_overlap=100,
    separators=["\n\n", "\n", " ", ""],
)


def _thread_key(thread_id: str) -> str:
    return hashlib.sha256(str(thread_id).encode("utf-8")).hexdigest()


def _thread_dir(thread_id: str) -> Path:
    return VECTOR_DIR / _thread_key(thread_id)


def _load_thread_store(thread_id: str) -> None:
    """Load a thread's FAISS index and document metadata from disk if present."""
    thread_id = str(thread_id)
    with _STORE_LOCK:
        if thread_id in _THREAD_STORES:
            return
        folder = _thread_dir(thread_id)
        index_file = folder / "index.faiss"
        info_file = folder / "documents.json"
        if not index_file.exists() or not info_file.exists():
            return
        try:
            _THREAD_STORES[thread_id] = FAISS.load_local(
                str(folder),
                embeddings,
                allow_dangerous_deserialization=True,
            )
            _THREAD_INFO[thread_id] = json.loads(info_file.read_text(encoding="utf-8"))
        except Exception as exc:
            # Do not crash the whole chatbot if one stored index is corrupt.
            _THREAD_STORES.pop(thread_id, None)
            _THREAD_INFO.pop(thread_id, None)
            print(f"[RAG] Could not load index for thread {thread_id[:8]}: {exc}")


def _save_thread_store(thread_id: str) -> None:
    folder = _thread_dir(thread_id)
    folder.mkdir(parents=True, exist_ok=True)
    _THREAD_STORES[thread_id].save_local(str(folder))
    (folder / "documents.json").write_text(
        json.dumps(_THREAD_INFO.get(thread_id, []), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def ingest_pdf(file_bytes: bytes, filename: str, thread_id: str) -> dict:
    """Extract, split, embed, and persist a PDF for a conversation."""
    if not file_bytes:
        raise ValueError("The uploaded PDF is empty.")
    if not file_bytes.startswith(b"%PDF"):
        raise ValueError("The uploaded file does not appear to be a valid PDF.")

    thread_id = str(thread_id)
    digest = hashlib.sha256(file_bytes).hexdigest()

    with _STORE_LOCK:
        _load_thread_store(thread_id)
        for item in _THREAD_INFO.get(thread_id, []):
            if item.get("sha256") == digest:
                return {"pages": item["pages"], "chunks": item["chunks"], "already_indexed": True}

        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                tmp.write(file_bytes)
                temp_path = tmp.name

            pages = PyPDFLoader(temp_path).load()
            if not pages:
                raise ValueError("No readable pages were found in this PDF.")

            for page in pages:
                page.metadata["source"] = filename

            chunks = splitter.split_documents(pages)
            if not chunks:
                raise ValueError(
                    "No extractable text was found. This may be a scanned PDF; OCR is not enabled."
                )

            if thread_id in _THREAD_STORES:
                _THREAD_STORES[thread_id].add_documents(chunks)
            else:
                _THREAD_STORES[thread_id] = FAISS.from_documents(chunks, embeddings)

            info = {
                "name": filename,
                "pages": len(pages),
                "chunks": len(chunks),
                "sha256": digest,
            }
            _THREAD_INFO.setdefault(thread_id, []).append(info)
            _save_thread_store(thread_id)
            return {"pages": len(pages), "chunks": len(chunks), "already_indexed": False}
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass


def thread_documents(thread_id: str) -> List[dict]:
    _load_thread_store(str(thread_id))
    return [dict(x) for x in _THREAD_INFO.get(str(thread_id), [])]


def thread_has_document(thread_id: str) -> bool:
    _load_thread_store(str(thread_id))
    return str(thread_id) in _THREAD_STORES


def thread_files(thread_id: str) -> List[str]:
    return [item["name"] for item in thread_documents(thread_id)]


def _get_pdf_context(thread_id: str, query: str, k: int = 4) -> List[dict]:
    _load_thread_store(thread_id)
    store = _THREAD_STORES.get(str(thread_id))
    if store is None:
        return []
    docs = store.similarity_search(query, k=k)
    return [
        {
            "text": doc.page_content[:1200],
            "source": doc.metadata.get("source", "Uploaded PDF"),
            "page": int(doc.metadata.get("page", 0)) + 1,
        }
        for doc in docs
    ]


# -----------------------------------------------------------------------------
# Tools
# -----------------------------------------------------------------------------
search_tool = DuckDuckGoSearchRun(region="in-en")


@tool
def calculator(first_num: float, second_num: float, operation: str) -> dict:
    """Calculate two numbers. operation must be add, sub, mul, or div."""
    operations = {
        "add": lambda: first_num + second_num,
        "sub": lambda: first_num - second_num,
        "mul": lambda: first_num * second_num,
        "div": lambda: first_num / second_num if second_num != 0 else None,
    }
    if operation not in operations:
        return {"error": "Use add, sub, mul, or div."}
    if operation == "div" and second_num == 0:
        return {"error": "Division by zero is not allowed."}
    return {"result": operations[operation]()}


@tool
def get_stock_price(symbol: str) -> dict:
    """Get a stock quote from Alpha Vantage. Example symbols: IBM, AAPL."""
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
    if not api_key:
        return {"error": "ALPHA_VANTAGE_API_KEY is not configured."}
    try:
        response = requests.get(
            "https://www.alphavantage.co/query",
            params={"function": "GLOBAL_QUOTE", "symbol": symbol.upper(), "apikey": api_key},
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        for key in ("Error Message", "Note", "Information"):
            if key in data:
                return {"error": data[key]}
        quote = data.get("Global Quote", {})
        if not quote:
            return {"error": "No quote returned. Check the symbol or API rate limit."}
        return {
            "symbol": quote.get("01. symbol"),
            "price": quote.get("05. price"),
            "change": quote.get("09. change"),
            "change_percent": quote.get("10. change percent"),
            "latest_trading_day": quote.get("07. latest trading day"),
        }
    except requests.RequestException as exc:
        return {"error": str(exc)}


@tool
def rag_tool(
    query: str,
    config: RunnableConfig,
    summarize: bool = False,
    page: int = 0,
) -> dict:
    """Retrieve relevant text from this chat's PDFs. Use page=N for a page summary."""
    thread_id = str(config.get("configurable", {}).get("thread_id", ""))
    _load_thread_store(thread_id)
    store = _THREAD_STORES.get(thread_id)
    if store is None:
        return {"error": "No PDF is indexed in this conversation yet."}

    try:
        if page > 0:
            # Fetch a wider candidate set, then filter by the PDF page metadata.
            candidates = store.similarity_search(query or "document content", k=30)
            docs = [d for d in candidates if int(d.metadata.get("page", -1)) == page - 1][:6]
        elif summarize:
            docs = store.similarity_search("main topics, purpose, key points and conclusions", k=8)
        else:
            docs = store.max_marginal_relevance_search(query, k=4, fetch_k=15)

        if not docs:
            return {"message": "No matching text was found for that request.", "query": query}
        return {
            "results": [
                {
                    "text": d.page_content[:1200],
                    "source": d.metadata.get("source", "Uploaded PDF"),
                    "page": int(d.metadata.get("page", 0)) + 1,
                }
                for d in docs
            ]
        }
    except Exception as exc:
        return {"error": str(exc)}


tools = [search_tool, get_stock_price, calculator, rag_tool]
llm_with_tools = llm.bind_tools(tools)


# -----------------------------------------------------------------------------
# LangGraph
# -----------------------------------------------------------------------------
class ChatState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]


BASE_PROMPT = """You are an intelligent Agentic AI assistant.
Use tools when they materially help. Never claim to have used a tool unless it was called.
Use calculator for arithmetic and get_stock_price for stock quotes.
Use web search for current information and rag_tool for detailed PDF retrieval.
Answer the latest user message clearly. If PDF context is supplied, prioritize it for
questions about the uploaded documents, cite the PDF filename and page number, and do not
invent details that are absent from the retrieved text."""


def _build_context(messages: List[BaseMessage], history_char_budget: int = 3500):
    human_indices = [i for i, message in enumerate(messages) if message.type == "human"]
    if not human_indices:
        return list(messages)
    current_start = human_indices[-1]
    history = messages[:current_start]
    current_turn = messages[current_start:]

    kept = []
    used = 0
    for message in reversed(history):
        if message.type not in ("human", "ai"):
            continue
        if message.type == "ai" and (not message.content or getattr(message, "tool_calls", None)):
            continue
        size = len(str(message.content))
        if used + size > history_char_budget:
            break
        kept.append(message)
        used += size
    kept.reverse()
    while kept and kept[0].type != "human":
        kept.pop(0)
    return kept + list(current_turn)


def chat_node(state: ChatState, config: RunnableConfig) -> dict:
    thread_id = str(config.get("configurable", {}).get("thread_id", ""))
    messages = _build_context(state["messages"])
    latest_question = next(
        (str(m.content) for m in reversed(messages) if m.type == "human"), ""
    )

    system_text = BASE_PROMPT
    if thread_has_document(thread_id):
        filenames = ", ".join(thread_files(thread_id))
        # Retrieval is performed here so document Q&A does not depend solely on
        # the model deciding whether to call a tool.
        retrieved = _get_pdf_context(thread_id, latest_question, k=4)
        if retrieved:
            context = "\n\n".join(
                f"[Source: {item['source']}, page {item['page']}]\n{item['text']}"
                for item in retrieved
            )
            system_text += (
                f"\n\nThe user's indexed PDF files are: {filenames}. "
                "Relevant retrieved PDF passages for the latest question follow. "
                "Use them for document-specific answers; if they do not support an answer, "
                "say the information was not found in the retrieved passages.\n\n"
                f"{context}"
            )
        else:
            system_text += f"\n\nPDFs are indexed ({filenames}), but no relevant passages were retrieved."
    else:
        system_text += "\n\nNo PDF is indexed in this conversation. Ask the user to upload one for document questions."

    response = llm_with_tools.invoke(
        [SystemMessage(content=system_text), *messages],
        config=config,
    )
    return {"messages": [response]}


# SQLite checkpoint database. This is local persistent storage only while the
# deployment's writable filesystem is retained.
_db_connection = sqlite3.connect(str(DB_PATH), check_same_thread=False)
checkpointer = SqliteSaver(conn=_db_connection)
checkpointer.setup()

graph = StateGraph(ChatState)
graph.add_node("chat_node", chat_node)
graph.add_node("tools", ToolNode(tools))
graph.add_edge(START, "chat_node")
graph.add_conditional_edges("chat_node", tools_condition)
graph.add_edge("tools", "chat_node")
chatbot = graph.compile(checkpointer=checkpointer)


def get_config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": str(thread_id)}}


def stream_ai_response(user_message: str, thread_id: str):
    """Yield assistant text chunks for st.write_stream()."""
    config = get_config(thread_id)
    buffer = ""
    last_yield = time.monotonic()

    for message, metadata in chatbot.stream(
        {"messages": [HumanMessage(content=user_message)]},
        config=config,
        stream_mode="messages",
    ):
        if metadata.get("langgraph_node") != "chat_node":
            continue
        content = message.content
        if isinstance(content, str):
            chunk = content
        elif isinstance(content, list):
            chunk = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
        else:
            chunk = ""
        if not chunk:
            continue
        buffer += chunk
        if time.monotonic() - last_yield >= 0.025:
            yield buffer
            buffer = ""
            last_yield = time.monotonic()

    if buffer:
        yield buffer


def get_thread_messages(thread_id: str) -> List[dict]:
    state = chatbot.get_state(get_config(thread_id))
    if not state or not state.values:
        return []
    result = []
    for message in state.values.get("messages", []):
        if message.type not in ("human", "ai"):
            continue
        content = message.content
        if isinstance(content, list):
            content = "".join(
                part.get("text", "")
                for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
        if not content or not str(content).strip():
            continue
        result.append({
            "role": "user" if message.type == "human" else "assistant",
            "content": str(content),
        })
    return result


def retrieve_all_threads() -> List[str]:
    thread_ids = set()
    for checkpoint in checkpointer.list(None):
        thread_id = checkpoint.config.get("configurable", {}).get("thread_id")
        if thread_id:
            thread_ids.add(str(thread_id))
    return list(thread_ids)


def explain_error(exc: Exception):
    """
    Convert any exception into (level, friendly_message).
    level is "warning" or "error".
    """
    raw = str(exc)
    low = raw.lower()

    wait = re.search(r"try again in ([0-9hms\.]+)", raw)
    wait_txt = f" Try again in about {wait.group(1)}." if wait else ""

    # Daily request cap (what you just hit)
    if "requests per day" in low or "(rpd)" in low:
        return (
            "warning",
            "⏳ The free daily request limit for this AI model has been reached."
            f"{wait_txt} Please try again a little later.",
        )

    # Per-minute token cap or too-large request
    if "tokens per minute" in low or "(tpm)" in low or "413" in low:
        return (
            "warning",
            "⏳ Too many tokens were used in a short time. "
            "Please wait about a minute and try again.",
        )

    # Any other rate limit
    if "429" in low or "rate_limit" in low or "rate limit" in low:
        return (
            "warning",
            f"⏳ The AI service is busy right now.{wait_txt} Please try again shortly.",
        )

    # Bad or missing API key
    if "401" in low or "invalid api key" in low or "authentication" in low:
        return (
            "error",
            "🔑 The AI service rejected the API key. Please check GROQ_API_KEY in the app settings.",
        )

    # Network problems
    if any(k in low for k in ("connection", "timeout", "timed out", "unreachable", "ssl")):
        return (
            "warning",
            "🌐 Could not reach the AI service. Check your connection and try again.",
        )

    # Service-side problems
    if any(k in low for k in ("500", "502", "503", "504", "overloaded", "unavailable")):
        return (
            "warning",
            "🛠️ The AI service is having trouble right now. Please try again in a moment.",
        )

    # Anything else
    return (
        "error",
        "😕 Something went wrong while generating a reply. Please try again.",
    )