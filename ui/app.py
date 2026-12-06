import streamlit as st

st.set_page_config(page_title="Trust Issues", layout="wide")
st.title("TRUST ISSUES")

page = st.navigation(
    [
    st.Page("page_setup.py", title="Setup"),
    st.Page("page_game.py", title="History"),
    st.Page("page_stats.py", title="Stats"),
    ],
    position="top",
)
page.run()