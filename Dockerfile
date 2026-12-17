# Enterprise Knowledge Assistant: Streamlit + LangChain RAG app.
#
#   docker compose up --build        (see docker-compose.yml)
#
# The embedding and reranker models are downloaded at build time, so the
# container starts without needing Hugging Face. Only the LLM API is called
# at run time. Chats and the vector index live in /app/storage (a volume).

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/.cache/huggingface \
    STORAGE_DIR=/app/storage \
    LOG_DIR=/app/logs \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

# 1. CPU-only PyTorch first: the default wheel bundles CUDA and is ~3 GB larger.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

# 2. App dependencies (cached unless requirements.txt changes).
COPY requirements.txt .
RUN pip install -r requirements.txt

# 3. Bake the local models into the image.
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

# 4. Application code, sample documents and Streamlit theme.
COPY . .

# Run as an unprivileged user; it owns the writable folders.
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /app/storage /app/logs \
    && chown -R appuser:appuser /app/storage /app/logs /app/.cache \
    && chmod +x docker/entrypoint.sh
USER appuser

EXPOSE 8501
VOLUME ["/app/storage"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)"

ENTRYPOINT ["docker/entrypoint.sh"]
