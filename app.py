


import uuid

import streamlit as st

from chatbot import (
    stream_ai_response,
    retrieve_all_threads,
    get_thread_messages,
    ingest_pdf,
)

# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="Agentic RAG Assistant",
    page_icon="🧠",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ============================================================
# CSS
# ============================================================

st.markdown(
    """
    <style>
    /* Hide clutter but KEEP the header, because the sidebar toggle lives in it */
    #MainMenu,
    footer,
    [data-testid="stDecoration"],
    [data-testid="stAppDeployButton"] {
        display: none !important;
    }

    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Make sure the sidebar open/close arrows are always visible */
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stSidebarCollapseButton"] {
        visibility: visible !important;
        opacity: 1 !important;
    }

    .block-container {
        max-width: 860px;
        padding-top: 3rem;
        padding-bottom: 7rem;
    }

    /* ---------- Hero header ---------- */
    .app-title {
        font-size: 1.9rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        background: linear-gradient(90deg, #6366f1, #8b5cf6, #ec4899);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
    }
    .app-subtitle {
        color: rgba(128, 128, 128, 0.95);
        font-size: 0.95rem;
        margin-top: 0.15rem;
        margin-bottom: 1rem;
    }

    /* ---------- Doc chips ---------- */
    .doc-chip {
        display: inline-block;
        padding: 0.2rem 0.7rem;
        margin: 0 0.35rem 0.35rem 0;
        border-radius: 999px;
        font-size: 0.78rem;
        background: rgba(99, 102, 241, 0.12);
        border: 1px solid rgba(99, 102, 241, 0.35);
    }

    /* ---------- Chat bubbles ---------- */
    [data-testid="stChatMessage"] {
        border-radius: 18px;
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.7rem;
        border: 1px solid rgba(128, 128, 128, 0.15);
    }

    [data-testid="stChatInput"] {
        border-radius: 16px;
    }

    /* ---------- Sidebar ---------- */
    section[data-testid="stSidebar"] {
        border-right: 1px solid rgba(128, 128, 128, 0.2);
    }
    section[data-testid="stSidebar"] .stButton > button {
        text-align: left;
        justify-content: flex-start;
        border-radius: 10px;
        font-size: 0.9rem;
    }
    .side-label {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: rgba(128, 128, 128, 0.9);
        margin: 0.8rem 0 0.3rem 0;
    }

    /* ---------- Empty state ---------- */
    .empty-state {
        text-align: center;
        padding: 3rem 1rem 1.5rem 1rem;
    }
    .empty-state h2 { margin-bottom: 0.3rem; }
    .empty-state p  { color: rgba(128, 128, 128, 0.95); }
    </style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# HELPERS
# ============================================================

def make_title(text: str, limit: int = 28) -> str:
    text = text.strip().replace("\n", " ")
    return text if len(text) <= limit else text[:limit] + "..."


def create_conversation(thread_id, messages=None):
    messages = messages or []
    title = "New chat"
    for m in messages:
        if m["role"] == "user":
            title = make_title(m["content"])
            break
    return {"thread_id": thread_id, "title": title, "messages": messages}


def get_active_conversation():
    for c in st.session_state["conversations"]:
        if c["thread_id"] == st.session_state["active_thread_id"]:
            return c
    return None


def docs_for(thread_id):
    return st.session_state["thread_docs"].setdefault(thread_id, [])


# ============================================================
# SESSION STATE INIT
# ============================================================

if "conversations" not in st.session_state:
    conversations = []
    for tid in retrieve_all_threads():
        conversations.append(create_conversation(tid, get_thread_messages(tid)))

    conversations.sort(key=lambda c: len(c["messages"]), reverse=True)

    if not conversations:
        conversations.append(create_conversation(str(uuid.uuid4())))

    st.session_state["conversations"] = conversations
    st.session_state["active_thread_id"] = conversations[0]["thread_id"]

st.session_state.setdefault("thread_docs", {})
st.session_state.setdefault("uploader_key", 0)
st.session_state.setdefault("pending_prompt", None)

# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:
    st.markdown("### 🧠 RAG Assistant")

    if st.button("➕  New chat", use_container_width=True, type="primary"):
        new_id = str(uuid.uuid4())
        st.session_state["conversations"].insert(0, create_conversation(new_id))
        st.session_state["active_thread_id"] = new_id
        st.rerun()

    # ---------------- PDF UPLOAD ----------------
    st.markdown('<div class="side-label">📄 Knowledge base</div>', unsafe_allow_html=True)

    active_id = st.session_state["active_thread_id"]

    uploaded_files = st.file_uploader(
        "Add PDFs to this chat",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"uploader_{st.session_state['uploader_key']}",
        label_visibility="collapsed",
        help="PDFs are indexed for this chat only.",
    )

    if uploaded_files and st.button("⚡ Index documents", use_container_width=True):
        known = {d["name"] for d in docs_for(active_id)}
        progress = st.progress(0.0, text="Starting...")
        for i, f in enumerate(uploaded_files):
            if f.name in known:
                continue
            progress.progress(i / len(uploaded_files), text=f"Indexing {f.name}...")
            try:
                summary = ingest_pdf(f.getvalue(), f.name, active_id)
                docs_for(active_id).append(
                    {
                        "name": f.name,
                        "pages": summary.get("pages", "?"),
                        "chunks": summary.get("chunks", "?"),
                    }
                )
            except Exception as exc:
                st.error(f"Failed to index {f.name}: {exc}")
        progress.empty()
        st.session_state["uploader_key"] += 1
        st.toast("Documents indexed ✅")
        st.rerun()

    indexed = docs_for(active_id)
    if indexed:
        for d in indexed:
            st.markdown(
                f"📘 **{make_title(d['name'], 24)}**  \n"
                f"<span style='font-size:0.75rem;color:gray'>"
                f"{d['pages']} pages · {d['chunks']} chunks</span>",
                unsafe_allow_html=True,
            )
    else:
        st.caption("No documents yet. The agent will use its other tools.")

    # ---------------- CONVERSATIONS ----------------
    st.markdown('<div class="side-label">💬 Conversations</div>', unsafe_allow_html=True)

    for conv in st.session_state["conversations"]:
        tid = conv["thread_id"]
        is_active = tid == st.session_state["active_thread_id"]
        if st.button(
            conv["title"],
            key=f"chat_{tid}",
            use_container_width=True,
            type="primary" if is_active else "secondary",
        ):
            st.session_state["active_thread_id"] = tid
            st.rerun()

    st.divider()
    st.caption(f"Thread: `{st.session_state['active_thread_id'][:8]}`")
    st.caption("LangGraph · Groq · RAG")

# ============================================================
# ACTIVE CONVERSATION
# ============================================================

active = get_active_conversation()
if active is None:
    st.error("Active conversation not found.")
    st.stop()

thread_id = active["thread_id"]

db_messages = get_thread_messages(thread_id)
if db_messages:
    active["messages"] = db_messages

# ============================================================
# HEADER
# ============================================================

st.markdown('<p class="app-title">Agentic RAG Assistant</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="app-subtitle">Chat with your documents and tools, powered by LangGraph + Groq</p>',
    unsafe_allow_html=True,
)

docs = docs_for(thread_id)
if docs:
    chips = "".join(
        f'<span class="doc-chip">📄 {make_title(d["name"], 26)}</span>' for d in docs
    )
    st.markdown(chips, unsafe_allow_html=True)

# ============================================================
# CHAT HISTORY / EMPTY STATE
# ============================================================

if not active["messages"]:
    st.markdown(
        """
        <div class="empty-state">
            <h2>👋 How can I help today?</h2>
            <p>Upload a PDF from the sidebar and ask questions about it,
            or just start chatting.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    starters = (
        ["Summarize the uploaded document", "What are the key takeaways?", "List the main topics covered"]
        if docs
        else ["What can you do?", "Explain RAG in simple terms", "Help me brainstorm project ideas"]
    )
    cols = st.columns(len(starters))
    for col, text in zip(cols, starters):
        if col.button(text, use_container_width=True, key=f"starter_{text}"):
            st.session_state["pending_prompt"] = text
            st.rerun()
else:
    for m in active["messages"]:
        with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🤖"):
            st.markdown(m["content"])

# ============================================================
# CHAT INPUT
# ============================================================

placeholder = "Ask about your documents..." if docs else "Type your message..."
typed = st.chat_input(placeholder)

user_input = typed or st.session_state.pop("pending_prompt", None)

if user_input:
    if active["title"] == "New chat":
        active["title"] = make_title(user_input)

    active["messages"].append({"role": "user", "content": user_input})

    with st.chat_message("user", avatar="🧑"):
        st.markdown(user_input)

    with st.chat_message("assistant", avatar="🤖"):
        try:
            reply = st.write_stream(stream_ai_response(user_input, thread_id))
            active["messages"].append({"role": "assistant", "content": reply})
        except Exception as exc:
            st.error(f"Something went wrong talking to the chatbot: {exc}")