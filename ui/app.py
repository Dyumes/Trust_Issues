import os

import streamlit as st

UI_FOLDER = os.path.dirname(__file__)

st.set_page_config(page_title="Trust Issues", layout="wide")

with open(f"{UI_FOLDER}/style.css", encoding="utf-8") as f:
    st.html(f"<style>{f.read()}</style>")
with open(f"{UI_FOLDER}/header.html", encoding="utf-8") as f:
    st.html(f.read())

page = st.navigation(
    
    [   st.Page("page_home.py", title="Home", default=True),
        st.Page("page_setup.py", title="Setup"),
        st.Page("page_game.py", title="History"),
        st.Page("page_stats.py", title="Stats"),
    ],
    position="top",
)

#HIDE THE FEED WHEN WE CHANGE PAGE
if page.title != "History":
    st.session_state.show_feed = False
page.run()