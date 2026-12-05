import streamlit as st
from state import current_employee, get_system, session
from errors import RestaurantError, SessionExpired
from system import DEMO_ACCOUNTS

st.set_page_config(page_title="Restaurant Automation", layout="wide")
system = get_system()

def login_screen():
    st.title("Restaurant Automation")
    left, _ = st.columns([1, 2])

    with left:
        with st.form("Login"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            if st.form_submit_button("Log in", type="primary"):
                try:
                    st.session_state["session"] = system.auth.login(username, password)
                    st.session_state["last_event_id"] = system.events.latest_id()
                    st.rerun()
                except RestaurantError as e:
                    st.error(str(e))

    notice = st.session_state.pop("login_notice", None)
    if notice:
        st.warning(notice)

    with st.expander("Demo Accounts"):
        st.table([{"Role": role.value,
                   "Username": user,
                   "Password": pw}
                  for role, name, user, pw in DEMO_ACCOUNTS
                  ])

if session() is None:
    login_screen()