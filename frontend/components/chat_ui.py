import streamlit as st
import requests
import os
from datetime import datetime

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def get_auth_headers() -> dict:
    return {"Authorization": f"Bearer {st.session_state.get('token', '')}"}


def load_history():
    """Load chat history from backend on first visit."""
    if st.session_state.get("history_loaded"):
        return

    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/v1/chat/history",
            headers=get_auth_headers(),
            params={"limit": 50},
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            st.session_state.messages = data.get("messages", [])
        else:
            st.session_state.messages = []
    except Exception:
        st.session_state.messages = []

    st.session_state.history_loaded = True


def load_memory_snapshot():
    """Load memory stats for sidebar display."""
    try:
        resp = requests.get(
            f"{BACKEND_URL}/api/v1/chat/memory",
            headers=get_auth_headers(),
            timeout=10,
        )
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return None


def send_message(message: str, reasoning_mode: bool) -> dict | None:
    try:
        resp = requests.post(
            f"{BACKEND_URL}/api/v1/chat/message",
            headers=get_auth_headers(),
            json={"message": message, "reasoning_mode": reasoning_mode},
            timeout=120,
        )
        if resp.status_code == 200:
            return resp.json()
        else:
            detail = resp.json().get("detail", "Unknown error")
            st.error(f"Backend error: {detail}")
            return None
    except requests.exceptions.Timeout:
        st.error("Request timed out. The model may be slow.")
        return None
    except requests.exceptions.ConnectionError:
        st.error("Cannot reach backend.")
        return None
    except Exception as e:
        st.error(f"Error: {e}")
        return None


def clear_memory():
    try:
        resp = requests.delete(
            f"{BACKEND_URL}/api/v1/chat/memory",
            headers=get_auth_headers(),
            timeout=10,
        )
        if resp.status_code == 200:
            st.session_state.messages = []
            st.session_state.history_loaded = False
            st.success("Memory cleared.")
            st.rerun()
        else:
            st.error("Failed to clear memory.")
    except Exception as e:
        st.error(f"Error: {e}")


def render_sidebar():
    with st.sidebar:
        st.markdown("""
        <div class="sidebar-logo">
            <span class="logo-letter">M</span>
            <span class="logo-text">nemo</span>
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        # Mode toggle
        st.markdown('<p class="sidebar-label">MODE</p>', unsafe_allow_html=True)
        reasoning_mode = st.toggle(
            "Reasoning Mode",
            value=st.session_state.get("reasoning_mode", False),
            help="Switch to DeepSeek-R1 reasoning model (slower, more thorough)",
        )
        st.session_state.reasoning_mode = reasoning_mode

        if reasoning_mode:
            st.markdown('<div class="mode-badge reasoning">⚡ DeepSeek-R1</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="mode-badge chat">💬 DeepSeek-Chat</div>', unsafe_allow_html=True)

        st.divider()

        # Memory stats
        st.markdown('<p class="sidebar-label">MEMORY</p>', unsafe_allow_html=True)
        if st.button("Refresh Memory", use_container_width=True):
            st.session_state.memory_snapshot = None

        if "memory_snapshot" not in st.session_state or st.session_state.memory_snapshot is None:
            st.session_state.memory_snapshot = load_memory_snapshot()

        snap = st.session_state.get("memory_snapshot")
        if snap:
            profile = snap.get("profile", {})
            if profile:
                st.markdown("**Known facts:**")
                for k, v in list(profile.items())[:6]:
                    st.markdown(f'<div class="memory-fact"><span class="fact-key">{k}</span><span class="fact-val">{v}</span></div>', unsafe_allow_html=True)
            else:
                st.markdown('<p class="dim-text">No profile facts yet. Start chatting!</p>', unsafe_allow_html=True)
        else:
            st.markdown('<p class="dim-text">Loading memory...</p>', unsafe_allow_html=True)

        st.divider()

        # Account
        st.markdown('<p class="sidebar-label">ACCOUNT</p>', unsafe_allow_html=True)
        email = st.session_state.get("email", "")
        st.markdown(f'<p class="user-email">{email}</p>', unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Clear Memory", use_container_width=True):
                clear_memory()
        with col2:
            if st.button("Logout", use_container_width=True):
                for key in ["token", "email", "messages", "history_loaded",
                            "reasoning_mode", "memory_snapshot"]:
                    st.session_state.pop(key, None)
                st.rerun()

    return reasoning_mode


def render_chat():
    load_history()
    reasoning_mode = render_sidebar()

    # Chat container
    st.markdown('<div class="chat-header"><h2>Chat</h2></div>', unsafe_allow_html=True)

    messages = st.session_state.get("messages", [])

    if not messages:
        st.markdown("""
        <div class="empty-state">
            <div class="empty-icon">◎</div>
            <p>Start a conversation. I'll remember what matters.</p>
        </div>
        """, unsafe_allow_html=True)

    # Render messages
    chat_container = st.container()
    with chat_container:
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "user":
                with st.chat_message("user"):
                    st.markdown(content)
            else:
                with st.chat_message("assistant", avatar="🧠"):
                    st.markdown(content)

    # Reasoning output display
    if st.session_state.get("last_reasoning"):
        with st.expander("View reasoning chain", expanded=False):
            st.markdown(
                f'<div class="reasoning-block">{st.session_state.last_reasoning}</div>',
                unsafe_allow_html=True
            )

    # Input
    user_input = st.chat_input("Message Mnemo...")

    if user_input and user_input.strip():
        user_message = user_input.strip()

        # Optimistically render user message
        with chat_container:
            with st.chat_message("user"):
                st.markdown(user_message)

        # Show typing indicator
        with chat_container:
            with st.chat_message("assistant", avatar="🧠"):
                with st.spinner("Thinking..."):
                    result = send_message(user_message, reasoning_mode)

        if result:
            response = result.get("response", "")
            reasoning = result.get("reasoning_content")

            # Update message history in session
            if "messages" not in st.session_state:
                st.session_state.messages = []
            st.session_state.messages.append({"role": "user", "content": user_message})
            st.session_state.messages.append({"role": "assistant", "content": response})
            st.session_state.last_reasoning = reasoning

            # Invalidate memory snapshot so it refreshes
            st.session_state.memory_snapshot = None

            st.rerun()
