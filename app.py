import streamlit as st

st.set_page_config(page_title="Restaurant Automation - Group 3, COSC-3506-F01X", layout="wide")
app = st.App("app.py")

def login_screen():
    """
    Allows users to login to our system.
    For testing purposes, only dummy accounts will be allowed
    :return:
    """
    st.title("Restaurant Automation")
    left, _ = st.columns([1, 2])
    with left, st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")

        if st.form_submit_button("Log in", type="primary"):
            try:
                st.session_state["auth session"] = app.auth.login(username, password)
                st.session_state["last_event_id"] = app.events.latest_id()
                st.rerun()
            except Exception as e:
               st.error(str(e))

        if message := st.session_state.pop("login_notice", None):
            st.warning(message)

