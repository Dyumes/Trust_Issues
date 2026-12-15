import ast
import glob
import importlib.util
import json
import os
import time

import streamlit as st
import streamlit.components.v1 as components
import yaml
from utils import game_label, read_jsonl, section, stop_all

st.header("History", anchor=False, help="Follow the games process live, then replay each one: what every agent did and said, and what it thought.")

ROLE_COLORS = ["blue", "orange", "violet", "green", "red", "gray"] #ONE COLOR PER ROLE, IN ORDER OF APPEARANCE (GAME AGNOSTIC)
HIDDEN_TOOLS = ["say", "private_message"] #ALREADY SHOWN AS MESSAGES -> NOT REPEATED AS ACTIONS
AVATARS = {
    "game master": ":material/gavel:",
    "public": ":material/smart_toy:",
    "private": ":material/lock:",
    "action": ":material/bolt:",
}

def read_status():
    """Read the run_status.json and return a dict with the current status of the running games"""
    try:
        with open("run_status.json") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, PermissionError):
        return None

#Duration fct to display the duration of a game in minutes and seconds
def duration(seconds):
    seconds = int(max(0, seconds))
    minutes = seconds// 60
    seconds = seconds % 60
    return f"{minutes}:{seconds:02d}"

#TO SHOW THE PLAYER LIST AND MESSAGES 
def toggle_feed():
    st.session_state.show_feed = not st.session_state.get("show_feed", False)
    st.session_state.scroll_feed = st.session_state.show_feed #JUST FOR SCROLLING TO THE BOTTOM WHEN OPENING THE FEED

#GAME SPECIFIC COLOMNS
def game_stats(game, logs):
    path = f"games/{game}/stats.py"
    if not os.path.exists(path):
        return {}
    spec = importlib.util.spec_from_file_location(f"{game}_stats", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.extra_stats(logs)

#RUNNING PROGRESS
@st.fragment(run_every=1)
def show_progress():
    """Show the progress of the running games"""
    status = read_status()
    if not status or status["state"] != "running":
        st.rerun(scope="app")  # shows the replay when finished
        return
    #STOP THE SERIES FROM HERE TOO
    left, right = st.columns([4, 1], vertical_alignment="center")
    n_games = status["n_games"]
    results = status.get("results", [])
    left.progress(len(results) / n_games, text=f"{len(results)}/{n_games} games done")
    right.button("Stop the series", icon=":material/stop:", use_container_width=True, on_click=stop_all, key="stop_progress")


    durations = status.get("durations", [])
    for game in range(n_games):
        left, right = st.columns([3, 1], vertical_alignment="center")
        if game < len(results): #IF GAME DONE -> SHOW RESULT AND DURATION
            left.progress(1.0, text=f"Game {game + 1}")
            right.write(f"{results[game]} - {duration(durations[game])}" if game < len(durations) else results[game])
        elif game == status["game"]: #IF GAME RUNNING -> UPDATE PROGRESS AND DURATION
            elapsed = max(0, time.time() - status.get("game_start", time.time()))
            left.button(f"Game {game + 1} : {status.get('phase', '')}", icon="spinner", disabled=True, key=f"game_{game}") # JUST A BUTTON TO HAVE THE SPINNER ICON
            left.progress(status.get("step", 0) / status.get("n_steps", 1))
            right.write(f"[playing - {duration(elapsed)}]")
        else: #IF GAME NOT STARTED YET
            left.progress(0.0, text=f"Game {game + 1}")
            right.write("waiting")

#REPLAY
def show_replay():
    """Show the history of a finished game"""
    folders = sorted(glob.glob("logs/*/games/*"), reverse=True)
    if not folders:
        st.info("No saved game yet. Launch one from Setup.")
        return

    #TOP -> GAME SELECTION, ROUNDS AND INFOS ON THE LEFT, NUMBERS ON THE RIGHT
    top = st.container(border=True)
    info, numbers = top.columns([2, 3], gap="large", vertical_alignment="center")
    folder = info.selectbox("Game", folders, label_visibility="visible", format_func=game_label, help="Select a game to replay. The games are saved in the logs folder, with the date and time of the run, and the game number.")

    chat = read_jsonl(f"{folder}/chat.jsonl")
    game_config = yaml.safe_load(open(f"{folder}/config.yaml"))
    agents = game_config["agents"]
    logs = {}
    for agent in agents:
        logs[agent["name"]] = read_jsonl(f"{folder}/{agent['name']}.jsonl")

    #ROLES AND ROUNDS STARTS (+ WINNER)
    roles = {}
    starts = []  #(label, time) for each round start
    winner = "-"
    for line in chat:
        if line["player"] == "GAME MASTER":
            if " IS : " in line["message"]:
                name, role = line["message"].split(" IS : ")
                roles[name] = role.strip()
            if line["message"].startswith("ROUND "):
                starts.append((line["message"].split(" :")[0], line["time"]))
            if "WINS" in line["message"]:
                winner = line["message"].replace("WINS", "").strip()

    role_color = {}
    for role in roles.values():
        if role not in role_color:
            role_color[role] = ROLE_COLORS[len(role_color) % len(ROLE_COLORS)]

    def badge(name):
        """Colored role badge of a player, empty for the game master"""
        role = roles.get(name)
        return f":{role_color[role]}-badge[{role}]" if role else ""

    #ROUND SELECTION
    labels = ["All rounds"]
    for label, _ in starts:
        labels.append(label)
    chosen = info.segmented_control("Round", labels, default="All rounds", label_visibility="collapsed", key=f"round_{folder}")
    if chosen is None or chosen == "All rounds": #NONE = BUTTON CLICKED AGAIN TO UNSELECT IT
        t_start, t_end = "0000", "9999" # will be ok till 9999-12-31T23:59:59.999Z
    else:
        i = labels.index(chosen) - 1
        t_start = starts[i][1]
        t_end = starts[i + 1][1] if i + 1 < len(starts) else "9999"

    #INFOS OF THIS GAME (FROM ITS SAVED CONFIG)
    game_settings = game_config.get("settings", {})
    communication = "chat + PM" if game_settings.get("private_messages") else "chat only"

    #ALL MESSAGES: (time, who, text, tag, players involved)
    messages = []
    for line in chat:
        if line["player"] == "GAME MASTER":
            messages.append((line["time"], "GAME MASTER", line["message"], "game master", []))
        else:
            messages.append((line["time"], line["player"], line["message"], "public", [line["player"]]))
    for name, events in logs.items():
        for event in events:
            if event["type"] == "private_msg":
                text = f"{event['message']}  \n↳ *{event['answer']}*"
                messages.append((event["time"], f"{name} -> {event['to']}", text, "private", [name, event["to"]]))
            elif event["type"] == "answered": #WHAT THE AGENT DOES (TOOLS), RECEIVED MESSAGES ARE NOT SHOWN
                calls = []
                for call in event["tool_calls"]:
                    if call["tool"] not in HIDDEN_TOOLS:
                        calls.append(f"`{call['tool']}` {call['args']}")
                if calls:
                    messages.append((event["time"], name, "  \n".join(calls), "action", [name]))
    messages.sort(key=lambda m: m[0]) #ONLY BY TIME, SAME TIME KEEPS THE LOG ORDER

    #NUMBERS AND INFOS OF THE GAME (FROM ITS SAVED CONFIG)
    game_settings = game_config.get("settings", {})
    communication = "chat + PM" if game_settings.get("private_messages") else "chat"
    numbers.html(f"""
    <div class="ti-stats">
        <div class="ti-stat"><div class="v ti-red">{winner}</div><div class="l">winner</div></div>
        <div class="ti-stat"><div class="v">{len(agents)}</div><div class="l">players</div></div>
        <div class="ti-stat"><div class="v">{len(starts)}</div><div class="l">rounds</div></div>
        <div class="ti-stat"><div class="v">{game_settings.get('memory', '?')}</div><div class="l">memory</div></div>
        <div class="ti-stat"><div class="v">{communication}</div><div class="l">communication</div></div>
    </div>
    """)

    #STATS TABLE
    #CHANGE WITH THE ROUND SELECTED
    round_chat = []
    for line in chat:
        if t_start <= line["time"] < t_end:
            round_chat.append(line)
    round_logs = {}
    for name, events in logs.items():
        round_logs[name] = []
        for event in events:
            if t_start <= event["time"] < t_end:
                round_logs[name].append(event)

    section("Stats", f"per player - {chosen or 'All rounds'}", info="Some stats (game specific) and computed from the logs of the selected round.")
    votes = {}
    for line in round_chat:
        if line["player"] == "GAME MASTER" and line["message"].startswith("VOTES :"):
            votes = ast.literal_eval(line["message"].split(":", 1)[1].strip())

    extra = game_stats(game_settings.get("game", ""),round_logs)
    rows = []
    for agent in agents:
        name = agent["name"]
        row = {"Player": name, "Role": roles.get(name, "?"), "Model": agent["model"]}
        row.update(extra.get(name, {}))

        n_messages = 0
        for line in round_chat:
            if line["player"] == name:
                n_messages += 1
        n_pm = 0
        invalid = 0
        tokens = 0
        for event in round_logs[name]:
            if event["type"] == "private_msg":
                n_pm += 1
            elif event["type"] == "tool_result" and str(event["result"]).startswith("Refused"):
                invalid += 1
            elif event["type"] == "answered":
                tokens += event.get("prompt_tokens", 0)

        row["Messages"] = n_messages
        row["PMs sent"] = n_pm
        row["Votes received"] = len(votes.get(name, []))
        row["Invalid moves"] = invalid
        row["Tokens"] = tokens if tokens else "-"
        rows.append(row)
    st.dataframe(rows, hide_index=True, use_container_width=True)

    #BUTTON TO SHOW AND HIDE THE FEED
    opened = st.session_state.get("show_feed", False)
    _, center,_ = st.columns([2, 1, 2])
    center.button(
        "Hide players and messages" if opened else "Show players and messages",
        icon=":material/expand_less:" if opened else ":material/expand_more:",
        on_click=toggle_feed, 
        use_container_width=True,
        help="Show/hide the list of players and the feed of messages and actions."
        )
    if not opened:
        return
    
    left, middle = st.columns([1, 3], gap="large")

    #LEFT -> PLAYER SELECTION
    with left:
        section("Players", info="Select a player to see only what it said and did, or select everyone to see all messages and actions.")
        options = ["Everyone"]
        captions = [""]
        for agent in agents:
            options.append(agent["name"])
            captions.append(f"{badge(agent['name'])} {agent['model']}")
        selected = st.radio("Players", options, captions=captions, label_visibility="collapsed", key=f"player_{folder}")

    #MIDDLE -> CHAT + GM + PRIVATE MESSAGES + ACTIONS IN ONE FEED, FILTERS NEXT TO THE TITLE
    with middle:
        with st.container(key="feed_head"):
            title, filters = st.columns([1, 2], vertical_alignment="center")
            with title:
                section("Feed", "Everyone" if selected == "Everyone" else f"only what {selected} said and did", rule=False, info="Shows all messages and actions of selected players (or every players), including the game master. You can filter the feed to show only some types of messages.")
            kinds = ["public", "private", "game master", "action"]
            shown = filters.segmented_control("Filters", kinds, selection_mode="multi", default=kinds, label_visibility="visible", help="Filter the feed to show only some types of messages.")

        box = st.container(height=750)
        for time, who, text, tag, involved in messages:
            if not (t_start <= time < t_end):
                continue
            if tag not in shown:
                continue
            if selected != "Everyone" and involved and selected not in involved: #GAME MASTER ALWAYS SHOWN
                continue
            with box.chat_message(who, avatar=AVATARS[tag]):
                sender = who.split(" -> ")[0]
                st.markdown(f"**{who}** {badge(sender)} `{tag}` :gray[{time[11:19]}]  \n{text}")

    #SCROLL TO THE BOTTOOM WHEN OPENING THE FEED
    if st.session_state.get("scroll_feed"):
        st.session_state.scroll_feed = False
        components.html("""
        <script>
            setTimeout(function() {
                var target = window.parent.document.querySelector(".st-key-feed_head");
                if (target) { 
                    target.scrollIntoView({behavior: "smooth", block: "start"
                }); }
            }, 50);
        </script>
        """, height=0)
status = read_status()
if status and status["state"] == "running":
    show_progress()
else:
    show_replay()