import streamlit as st
from ui.state import current_employee, get_system, session
from restaurant.errors import RestaurantError, SessionExpired
from restaurant.system import DEMO_ACCOUNTS
from ui.pages import PAGES, REFRESH_EVERY

st.set_page_config(page_title="Restaurant Automation", layout="wide")
system = get_system()

def login_screen():
    """
    Display login screen when opening website. Only allows for demo accounts at the moment
    :return:
    """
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

@st.fragment(run_every=REFRESH_EVERY)
def show_new_events():
    """
    Every few seconds, show toasts for new events meant for this employee
    :return:
    """
    me = current_employee()
    if me is None:
        return

    system.auth.heartbeat(session())       # "this browser is still open"; stops when the tab is closed

    last_id = st.session_state.get("last_event_id", 0)
    events, newest = system.events.new_for(me, last_id)
    st.session_state["last_event_id"] = newest

    for event in events:
        st.toast(event.text)


def sidebar(me):
    """
    Sidebar with options for user
    :param me:
    :return:
    """
    with st.sidebar:
        st.markdown(f"**{me.name}**  \n{me.role.value}")
        options = ["Working", "On break"]
        # The key keeps this the same widget when the saved activity changes. Without it, every second click was lost.
        choice = st.radio("Status", options, index=options.index(me.activity), key="status_choice")

        if choice != me.activity:
            system.staff.set_my_activity (me, choice)

        if st.button("Log out"):
            system.auth.logout(session())
            st.session_state.clear()
            st.rerun()

        show_new_events()


if session() is None:
    # Ensures only login page can be the main screen
    # Fixes persistent sidebar when logging out
    st.navigation([st.Page(login_screen, title="Log In")]).run()
else:
    try:
        # If user is idle too long, force them to re-login
        system.auth.check_still_active(session())
        me = current_employee()
        sidebar(me)
        pages = []

        for name in me.pages:
            pages.append(st.Page(PAGES[name], title=name, url_path=name.lower().replace(" ", "-")))

        st.navigation(pages).run()

    except SessionExpired as e:
        st.session_state.clear()
        st.session_state["login_notice"] = str(e)
        st.rerun()