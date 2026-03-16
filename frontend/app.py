import streamlit as st
import os
import sys

# Add project root to path so imports work on Streamlit Cloud
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from frontend.components.login_ui import render_login
from frontend.components.chat_ui import render_chat

# ── Page config ──────────────────────────────────────────────
st.set_page_config(
    page_title="Mnemo AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Load CSS ─────────────────────────────────────────────────
css_path = os.path.join(os.path.dirname(__file__), "styles.css")
if os.path.exists(css_path):
    with open(css_path) as f:
        css = f.read()
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

# ── Google Fonts load ─────────────────────────────────────────
st.markdown(
    '<link href="https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">',
    unsafe_allow_html=True,
)

# ── Route based on auth state ─────────────────────────────────
if st.session_state.get("token"):
    render_chat()
else:
    render_login()
