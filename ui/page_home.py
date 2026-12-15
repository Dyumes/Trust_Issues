import streamlit as st

#WELCOME MESSAGE 
with st.container(key="welcome_title"):
    st.header("Welcome!", anchor=False)
    st.markdown("""
    This is a framework to make LLMs play hidden-role games together, and benchmark them on trust and deception.
    \nThe framework is split into 3 pages: **Setup**, **History** and **Stats** (see the details below).
    \nYou can click on **How it works** to get a detailed explanation of the framework, or go directly to **Setup** to launch your first game.
    """)


#JUST THE CONTENT OF THE "HOW IT WORKS" DIALOG -> USED IN THE BUTTON BELOW
@st.dialog("How Trust Issues works", width="large")
def how_it_works():
    st.markdown("""
    **Trust Issues** is a framework to make LLMs play hidden-role games together, and benchmark them on trust and deception.
    Several AI agents play a social game together, and some roles have a reason to lie.

    **How a game runs**
    - The Game Master runs the game -> talks to every agent, phase after phase, set the rules.
    - Each agent is an LLM behind a A2A server -> receives the Game Master's  messages and answers.
    - Agents act through tools (speak, promise, take, vote, ...) served by an MCP server, which also checks the (in)valid moves and keeps the game state.
    - Everything is logged: what each agent thinks, says and does.

    **How to use it**
    1. **Setup**: add/delete agents (model, endpoint, API key), choose the game, its settings and prompts, then launch/stop.
    2. **History**: follow the games progression, then replay each one.
    3. **Stats**: compare the models over many games and differents metrics.

    **How to add a new game**:
    1. Copy `games/template/`.
    2. Write its `game.py` (phases), `mcp_server.py` (tools and rules), `prompts.yaml` and `settings.yaml`. 
    3. That's it ! The framework finds it by itself.
    """)


#THE 3 STEPS OF THE APP
steps = [
    ("1", "Setup", "Configuration of the games -> Choose the agents (model, endpoint, key), the game and its settings."),
    ("2", "History", "Follow the games progression, then replay each one: what every agent said, did and thought."),
    ("3", "Stats", "Compare the models over many games: ranking, reliability, memory and communication."),
]
columns = st.columns(3)
for column, (number, title, text) in zip(columns, steps):
    with column.container(border=True):
        st.html(f"<div class='ti-stat'><div class='v ti-red'>{number}</div><div class='l'>{title}</div></div>")
        st.write(text)

#BUTTONS HOW IT WORKS / GO TO SETUP
with st.container(key="home_buttons"):
    _, left, right, _ = st.columns([1, 1.2, 1.2, 1])
    if left.button("How it works", icon=":material/help:", use_container_width=True):
        how_it_works()
    if right.button("Go to setup", icon=":material/arrow_forward:", type="primary", use_container_width=True):
        st.switch_page("page_setup.py")