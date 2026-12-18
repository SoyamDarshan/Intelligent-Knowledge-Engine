# I.K.E. - Intelligent Knowledge Engine
**"I Know Everything You Tell Me"**

I.K.E. is a high-performance, agentic RAG (Retrieval-Augmented Generation) interface designed for private, local, and scalable knowledge management. Built with a stunning **Midnight Violet** aesthetic, it provides a premium experience for interacting with your own data.

![I.K.E. UI Mockup](./docs/presentation/ike_ui_mockup.png)

## 🌟 What it Does
I.K.E. transforms static documents (PDFs, Text) into an interactive neural core.
- **Neural Ingestion**: Instant local parsing and vectorization of your files.
- **Semantic Retrieval**: Uses state-of-the-art embeddings to find exactly what you're looking for.
- **Agentic Chat**: Streams responses from local LLMs (Llama 3) or Cloud APIs (OpenAI).
- **Infinite Memory**: Every document you upload makes I.K.E. smarter about your specific knowledge base.

### One engine, two front doors
Everything is stored and searched by one engine, the book store (`backend/app/services/bookstore/`).
- **You** use the web app: uploads go into the book store, and chat answers from its passages,
  listing the book and PDF pages under each answer.
- **Claude** uses the command line, `python backend/ike.py search "<topic>"` (see
  [docs/book-store.md](docs/book-store.md)).

Both read the same store (`%USERPROFILE%\.ike` by default, `BOOKS_DATA_DIR`), so a file loaded
either way is read, cut into passages and embedded the same way, and both see the same books.

## 🚀 Use Cases
1.  **Private Personal Assistant**: Index your personal notes, books, and receipts without data leaving your machine (via Ollama).
2.  **Dev-Ops Documentation Hub**: Upload complex documentation and skip the search bar—just ask the code.
3.  **Legal & Compliance**: Rapidly query thousands of pages of contracts for specific clauses.
4.  **Academic Researcher**: Link your library of papers and cross-reference themes across multiple documents.

## 🛠️ How to Run & Set Up

### Prerequisites
- **Docker & Docker Compose V2**
- **WSL2** (If on Windows)
- **Git**

### 📦 Quick Start (Run Locally)
1.  **Clone the Repository**:
    ```bash
    git clone https://github.com/SoyamDarshan/Intelligent-Knowledge-Engine.git
    cd Intelligent-Knowledge-Engine
    ```

2.  **Start Qdrant and pull the models** (Ollama runs on the host, as it does for Claude):
    ```bash
    docker compose up -d qdrant
    ollama pull embeddinggemma   # embeddings for the book store
    ollama pull llama3.2:3b      # the default chat model
    ```

3.  **Run the backend on the host** (recommended: it uses exactly the store Claude uses).
    From `backend/`, add the web packages to the book store's environment (see
    [docs/book-store.md](docs/book-store.md) for that environment), then start it:
    ```bash
    uv pip install -p .venv fastapi==0.109.0 python-multipart==0.0.6 "litellm>=1.70.0" httpx==0.26.0 pydantic==2.7.4
    .venv/Scripts/python -m uvicorn main:app --reload
    ```

4.  **Run the frontend**:
    ```bash
    cd frontend
    pnpm install
    pnpm dev
    ```

`docker compose up -d --build` also runs the backend and frontend in containers. The backend
container mounts the same store folder (`IKE_DATA_DIR`, default `~/.ike`) and uses the host's
Ollama, so it sees the same books; do not upload there while `ike.py ingest` runs on the host.

### 🤝 Contributing & Making Changes
To contribute or customize I.K.E. for your own use:

1.  **Fork the Repository**: Click the **Fork** button at the top of the [GitHub page](https://github.com/SoyamDarshan/Intelligent-Knowledge-Engine).
2.  **Clone Your Fork**:
    ```bash
    git clone https://github.com/YOUR_USERNAME/Intelligent-Knowledge-Engine.git
    cd Intelligent-Knowledge-Engine
    ```
3.  **Create a Feature Branch**:
    ```bash
    git checkout -b feature/amazing-new-feature
    ```
4.  **Commit & Push**:
    ```bash
    git commit -m "feat: add some amazing feature"
    git push origin feature/amazing-new-feature
    ```
5.  **Open a Pull Request**: Submit your changes back to the main repository for review.

### 🌐 Access
- **Frontend UI**: [http://localhost:3000](http://localhost:3000)
- **Backend API**: [http://localhost:8000/docs](http://localhost:8000/docs)

## 📈 Scalability & Future Roadmap

### How to Scale This
- **Distributed Workers**: Swap the `BackgroundTasks` for a distributed **Celery** or **Arroyo** cluster to handle massive document ingestion.
- **Orchestration**: Deploy Qdrant in a distributed cluster mode for horizontal scaling of vector search.
- **Caching Layer**: Implement a **Redis Semantic Cache** to serve repeated queries instantly without hitting the LLM.
- **Multi-Tenant**: Add JWT authentication to provide private knowledge bases for different users.

### Planned Improvements
- [ ] **Multi-Format Support**: Integration for Word, Excel, and Markdown.
- [x] **Source Citations**: each answer lists the book and PDF pages of the passages it was given. Printed page numbers and sections are next.
- [ ] **Graph-RAG**: Connecting entities across documents to show relational insights.
- [ ] **Voice Interface**: Real-time STT/TTS for hands-free intelligence.
