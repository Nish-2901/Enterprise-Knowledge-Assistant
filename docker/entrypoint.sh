#!/bin/sh
# Builds the search index on first start (the storage volume starts empty),
# then runs the Streamlit app.
set -e

if [ ! -f "$STORAGE_DIR/faiss_index/index.faiss" ]; then
    echo "No search index found in $STORAGE_DIR, building it from data/documents..."
    python ingest.py
fi

exec streamlit run app.py "$@"
