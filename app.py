import streamlit as st
import state
from errors import RestaurantError, SessionExpired
from system import DEMO_ACCOUNTS


st.title('Restaurant Automation')
system = state.get_system()


