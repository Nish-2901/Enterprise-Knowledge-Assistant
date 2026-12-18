"""Entry point for Streamlit Community Cloud.

In the Streamlit Cloud deploy form set  Main file path = streamlit_cloud/streamlit_app.py
so that Streamlit Cloud installs streamlit_cloud/requirements.txt (CPU-only PyTorch).

This file only prepares the environment, then runs the normal app.py:
- runs from the project root, so imports, data/ and storage/ resolve as locally;
- copies the app's Secrets (Settings -> Secrets on Streamlit Cloud) into
  environment variables before config.py reads them, e.g.
      OPENAI_API_KEY = "sk-..."
"""
import os
import runpy
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    for key, value in st.secrets.items():
        if isinstance(value, (str, int, float, bool)) and key not in os.environ:
            os.environ[key] = str(value)
except Exception:  # no secrets configured (e.g. running locally): fall back to .env
    pass

runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
