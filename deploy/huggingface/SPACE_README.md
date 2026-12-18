---
title: Lumora Knowledge Assistant
emoji: 📘
colorFrom: green
colorTo: gray
sdk: docker
app_port: 8501
pinned: false
short_description: Advanced RAG assistant over company policy documents
---

# Lumora Knowledge Assistant

An employee knowledge assistant for a fictional company, **Lumora Technologies**.
It answers questions about leave, travel, benefits, IT and conduct policies **only from
the company's documents**, with citations, and says so when the answer isn't there.

**Try asking**
- How much annual leave do I get? → then: *What about carry-forward?*
- What does policy FIN-POL-007 say about hotel limits?
- How much paternity leave do new fathers get? Do employees get a Diwali bonus?
- What did I ask you before?

Turn on **Advanced settings → Show retrieval details** to see the hybrid search
(FAISS + BM25), reranking scores and the passages given to the model.

**How it's built:** LangChain, local embeddings (all-MiniLM-L6-v2), FAISS + BM25 hybrid
search with Reciprocal Rank Fusion, a cross-encoder reranker, memory-aware question
rewriting, question decomposition, SQLite chat history and a Streamlit UI.

This is a demo: the documents are fictional, and saved chats are cleared whenever the
Space restarts. Full source code, architecture and design notes are in the project's
GitHub repository.
