import streamlit as st
import requests
import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def render_login():
    st.markdown("""
    <div class="login-wrapper">
        <div class="login-logo">M</div>
        <h1 class="login-title">Mnemo</h1>
        <p class="login-subtitle">An AI that remembers you.</p>
    </div>
    """, unsafe_allow_html=True)

    if "otp_sent" not in st.session_state:
        st.session_state.otp_sent = False
    if "login_email" not in st.session_state:
        st.session_state.login_email = ""

    if not st.session_state.otp_sent:
        with st.form("email_form", clear_on_submit=False):
            email = st.text_input(
                "Email address",
                placeholder="you@example.com",
                label_visibility="collapsed",
            )
            submitted = st.form_submit_button("Send Login Code", use_container_width=True)

        if submitted:
            email = email.strip().lower()
            if not email or "@" not in email:
                st.error("Please enter a valid email address.")
            else:
                with st.spinner("Sending code..."):
                    try:
                        resp = requests.post(
                            f"{BACKEND_URL}/api/v1/auth/request-otp",
                            json={"email": email},
                            timeout=15,
                        )
                        if resp.status_code == 200:
                            st.session_state.otp_sent = True
                            st.session_state.login_email = email
                            st.rerun()
                        else:
                            detail = resp.json().get("detail", "Unknown error")
                            st.error(f"Error: {detail}")
                    except requests.exceptions.ConnectionError:
                        st.error("Cannot reach backend. Is it running?")
                    except Exception as e:
                        st.error(f"Error: {e}")

    else:
        st.info(f"Code sent to **{st.session_state.login_email}**")

        with st.form("otp_form", clear_on_submit=True):
            otp = st.text_input(
                "6-digit code",
                placeholder="123456",
                max_chars=6,
                label_visibility="collapsed",
            )
            col1, col2 = st.columns(2)
            with col1:
                verify = st.form_submit_button("Verify", use_container_width=True)
            with col2:
                back = st.form_submit_button("← Back", use_container_width=True)

        if back:
            st.session_state.otp_sent = False
            st.rerun()

        if verify:
            if not otp.strip():
                st.error("Enter the 6-digit code.")
            else:
                with st.spinner("Verifying..."):
                    try:
                        resp = requests.post(
                            f"{BACKEND_URL}/api/v1/auth/verify-otp",
                            json={
                                "email": st.session_state.login_email,
                                "otp": otp.strip(),
                            },
                            timeout=15,
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            st.session_state.token = data["access_token"]
                            st.session_state.email = st.session_state.login_email
                            st.session_state.otp_sent = False
                            st.rerun()
                        else:
                            detail = resp.json().get("detail", "Invalid code")
                            st.error(f"Error: {detail}")
                    except requests.exceptions.ConnectionError:
                        st.error("Cannot reach backend.")
                    except Exception as e:
                        st.error(f"Error: {e}")
