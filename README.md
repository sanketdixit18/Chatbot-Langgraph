<div align="center">

# Agentic RAG Assistant

### A tool-enabled conversational AI application built with LangGraph, Groq, FAISS and Streamlit.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Open%20App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://chatbot-langgraph-wqmbybnnchwatgag8xftaa.streamlit.app/)
[![GitHub](https://img.shields.io/badge/GitHub-Source%20Code-181717?style=for-the-badge&logo=github)](https://github.com/sanketdixit18/Chatbot-Langgraph)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)

**Upload documents. Retrieve relevant context. Ask questions. Use tools.**

</div>

---

## Overview

Agentic RAG Assistant is a document-aware conversational AI application that combines **Retrieval-Augmented Generation (RAG)** with a **tool-enabled LangGraph workflow**.

Users can upload PDF documents and ask questions about their content. The application extracts and chunks document text, generates embeddings, stores vectors in FAISS, and retrieves relevant passages to provide context-grounded responses.

Alongside document question-answering, the assistant can use tools for web search, arithmetic calculations, and stock quotes. LangGraph orchestrates the assistant and tool execution, while SQLite checkpointing stores conversation state by thread.

**Live application:** [Try Agentic RAG Assistant](https://chatbot-langgraph-wqmbybnnchwatgag8xftaa.streamlit.app/)

## Key capabilities

- **PDF question-answering:** Upload one or more PDFs and ask questions about their contents.
- **Semantic retrieval:** Convert document chunks into embeddings and retrieve relevant passages using FAISS.
- **Agentic tool use:** The LangGraph agent can select tools when they are useful.
- **Web search:** Search the web using DuckDuckGo.
- **Calculator:** Perform addition, subtraction, multiplication and division.
- **Stock lookup:** Retrieve stock quote information through Alpha Vantage (requires an API key).
- **Conversation threads:** Start separate chats and maintain context within a thread.
- **Checkpointing:** Save graph state and messages through LangGraph's SQLite checkpointer.
- **Streaming interface:** Display assistant responses progressively in Streamlit.
- **Duplicate PDF detection:** Use file content hashes to avoid indexing identical PDFs repeatedly.

## Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit Chat UI]
    B --> C[Conversation Thread ID]
    C --> D[LangGraph StateGraph]
    D --> E[Chat Node]
    E --> F{Tool call required?}
    F -- Yes --> G[ToolNode]
    G --> E
    F -- No --> H[Assistant Response]
    H --> B

    E --> I[PDF Retrieval]
    I --> J[Hugging Face Embeddings]
    J --> K[FAISS Vector Store]
    K --> I

    G --> L[DuckDuckGo Search]
    G --> M[Calculator]
    G --> N[Alpha Vantage Stock Tool]

    D --> O[SQLite Checkpointer]
```

### PDF ingestion and retrieval

1. A user uploads a PDF through the Streamlit interface.
2. `PyPDFLoader` extracts page-level text.
3. `RecursiveCharacterTextSplitter` divides the text into chunks (700 characters with 100-character overlap).
4. `HuggingFaceEmbeddings` generates embeddings using `sentence-transformers/all-MiniLM-L6-v2`.
5. FAISS stores the vectors and associated document metadata.
6. For a document-related question, the application retrieves relevant passages and supplies them to the LLM as context.
7. The assistant answers using the retrieved context and identifies the source filename and page when available.

### Agent workflow

The LangGraph workflow uses a message-based state:

- `chat_node` invokes the Groq chat model with the conversation context and relevant PDF passages.
- `tools_condition` routes the graph to the tool node when the model requests a tool.
- `ToolNode` executes the selected tool.
- The result returns to `chat_node`, which generates the final response.
- `SqliteSaver` checkpoints the graph state using the conversation's `thread_id`.

## Technology stack

| Layer | Technology |
|---|---|
| Language | Python |
| User interface | Streamlit |
| Agent orchestration | LangGraph |
| LLM integration | LangChain |
| LLM provider | Groq |
| Chat model | `openai/gpt-oss-120b` (configurable) |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| Vector store | FAISS |
| PDF processing | PyPDFLoader |
| Text splitting | RecursiveCharacterTextSplitter |
| Conversation checkpointing | SQLite + LangGraph SqliteSaver |
| Web search | DuckDuckGo |
| Stock data | Alpha Vantage |
| Environment configuration | python-dotenv / Streamlit Secrets |

## Project structure

```text
Chatbot-Langgraph/
│
├── app.py                  # Streamlit user interface
├── chatbot.py              # LangGraph workflow, LLM, tools and RAG pipeline
├── requirements.txt        # Python dependencies
├── .python-version         # Python runtime for deployment
├── .env.example            # Environment variable template
├── .gitignore              # Files excluded from Git
│
├── .streamlit/
│   └── config.toml         # Streamlit configuration (if present)
│
├── langgraph-backend.py    # Additional/earlier LangGraph backend experiment
├── langgraph_tool_backend.py
└── rag.ipynb               # RAG experimentation notebook
```

The primary application entry point is `app.py`. The main chatbot and agent implementation is in `chatbot.py`.

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/sanketdixit18/Chatbot-Langgraph.git
cd Chatbot-Langgraph
```

### 2. Create and activate a virtual environment

**Windows**

```bash
py -3.12 -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a reference.

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
ALPHA_VANTAGE_API_KEY=your_alpha_vantage_api_key
```

- `GROQ_API_KEY` is required to run the chat model.
- `GROQ_MODEL` is optional; the application defaults to `openai/gpt-oss-120b`.
- `ALPHA_VANTAGE_API_KEY` is optional and is needed only for stock quote functionality.

**Never commit `.env` or real API keys to GitHub.**

### 5. Start the application

```bash
streamlit run app.py
```

Open the local URL printed by Streamlit (typically `http://localhost:8501`).

## Streamlit Community Cloud deployment

1. Push the project to GitHub.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from this repository.
3. Select `app.py` as the application entry point.
4. Add the required values in **App settings → Secrets**:

```toml
GROQ_API_KEY = "your_groq_api_key"
GROQ_MODEL = "openai/gpt-oss-120b"
ALPHA_VANTAGE_API_KEY = "your_alpha_vantage_api_key"
```

5. Deploy the application.

The application reads Streamlit Secrets before importing the chatbot module, so the model can initialize with the configured key.

## Configuration and storage notes

- Conversation state is checkpointed in the local SQLite database configured by the application.
- FAISS indexes and PDF metadata are written under the application's local data directory.
- Local files are useful for development and for deployments where the writable filesystem is retained.
- **Streamlit Community Cloud does not guarantee that local files survive app restarts, rebuilds or replacement of an app instance.** Use managed external storage and a hosted database/vector store if durable production persistence is required.
- The app creates random conversation thread IDs in Streamlit session state. This separates ordinary browser sessions, but it is **not user authentication**. Do not treat a session ID as proof of identity or use this demo for sensitive/private documents. A production multi-user application should add authentication and enforce ownership checks for every conversation and document operation.

## Limitations

- PDF text extraction depends on selectable text in the PDF. Scanned/image-only PDFs may require an OCR pipeline.
- Retrieval quality depends on the document quality, chunking, embedding model and query.
- External tools depend on third-party service availability, network access and API limits.
- Local SQLite and FAISS storage on a hosted ephemeral filesystem should not be considered durable production storage.
- This project is a portfolio/learning application, not a security-audited enterprise system.

## Possible next improvements

- Authentication and per-user authorization for conversations and uploaded files.
- Durable storage using managed object storage, PostgreSQL and a hosted vector database.
- OCR support for scanned PDFs.
- Automated RAG evaluation for retrieval relevance and answer faithfulness.
- Observability, tracing and latency/cost monitoring.
- Automated tests for ingestion, retrieval, tool routing and multi-session isolation.

## Author

**Sanket Dixit**  
B.Tech Computer Engineering | Data Science & AI Engineering

- **GitHub:** [@sanketdixit18](https://github.com/sanketdixit18)
- **LinkedIn:** [Sanket Dixit](https://linkedin.com/in/sanket-dixit-85983a243/)
- **Live Project:** [Agentic RAG Assistant](https://chatbot-langgraph-wqmbybnnchwatgag8xftaa.streamlit.app/)

---

<div align="center">

If you find this project useful, consider giving the repository a ⭐.

**Built to explore practical RAG pipelines, tool use and stateful AI workflows.**

</div>
