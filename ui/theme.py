from pathlib import Path

import streamlit as st


# ==========================================
# Project Paths
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ASSETS_DIR = PROJECT_ROOT / "assets"

GLOBAL_CSS_FILE = ASSETS_DIR / "style.css"


# ==========================================
# Load CSS
# ==========================================

def load_global_css():

    if not GLOBAL_CSS_FILE.is_file():

        return

    css = GLOBAL_CSS_FILE.read_text(
        encoding="utf-8"
    )

    st.html(f"<style>{css}</style>")


# ==========================================
# Initialize UI
# ==========================================

def initialize_ui():

    load_global_css()