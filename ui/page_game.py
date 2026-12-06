import glob
import json
import time

import streamlit as st
import yaml
from utils import game_label, read_jsonl

st.header("Games")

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

#RUNNING PROGRESS
@st.fragment(run_every=1)
def show_progress():
    """Show the progress of the running games"""
    status = read_status()
    if not status or status["state"] != "running":
        st.rerun(scope="app")  # shows the replay when finished
        return

    n_games = status["n_games"]
    results = status.get("results", [])
    st.progress(len(results) / n_games, text=f"{len(results)}/{n_games} games done")

    durations = status.get("durations", [])
    for game in range(n_games):
        left, right = st.columns([3, 1], vertical_alignment="center")
        if game < len(results):
            left.progress(1.0, text=f"Game {game + 1}")
            right.write(f"{results[game]} - {duration(durations[game])}" if game < len(durations) else results[game])
        elif game == status["game"]:
            elapsed = max(0, time.time() - status.get("game_start", time.time()))
            left.button(f"Game {game + 1} : {status.get('phase', '')}", icon="spinner", disabled=True, key=f"game_{game}") # JUST A BUTTON TO HAVE THE SPINNER ICON
            left.progress(status.get("step", 0) / status.get("n_steps", 1))
            right.write(f"[playing - {duration(elapsed)}]")
        else:
            left.progress(0.0, text=f"Game {game + 1}")
            right.write("waiting")

#REPLAY
def show_replay():
    """Show the history of a finished game"""
    folders = sorted(glob.glob("logs/*/games/*"), reverse=True)
    if not folders:
        st.info("No saved game yet. Launch one from Setup.")
        return

    folder = st.selectbox("Game", folders, label_visibility="collapsed", format_func=game_label)

    chat = read_jsonl(f"{folder}/chat.jsonl")
    agents = yaml.safe_load(open(f"{folder}/config.yaml"))["agents"]
    logs = {}
    for agent in agents:
        logs[agent["name"]] = read_jsonl(f"{folder}/{agent['name']}.jsonl")

    #ROLES AND ROUNDS STARTS
    roles = {}
    starts = []  #(label, time) for each round start
    for line in chat:
        if line["player"] == "GAME MASTER":
            if " IS : " in line["message"]:
                name, role = line["message"].split(" IS : ")
                roles[name] = role.strip()
            if line["message"].startswith("ROUND "):
                starts.append((line["message"].split(" :")[0], line["time"]))

    left, middle, right = st.columns([1, 2, 2])

    #LEFT -> ROUND + PLAYER SELECTION
    labels = ["All rounds"]
    for label, _ in starts:
        labels.append(label)
    chosen = left.selectbox("Round", labels)
    if chosen == "All rounds":
        t_start, t_end = "0000", "9999" # will be ok till 9999-12-31T23:59:59.999Z 
    else:
        i = labels.index(chosen) - 1
        t_start = starts[i][1]
        t_end = starts[i + 1][1] if i + 1 < len(starts) else "9999"

    names = []
    models = []
    for agent in agents:
        names.append(agent["name"])
        models.append(agent["model"])
    selected = left.radio("Players",
                          names,
                          format_func=lambda n: f"{n} - {roles.get(n, '?')}",
                          captions=models)

    #MIDDLE -> CHAT + GM + PRIVATE MESSAGES
    middle.markdown("**Messages**")
    kind = middle.radio("Filter", ["All", "Public", "Private"], horizontal=True, label_visibility="collapsed")

    messages = []
    for line in chat:
        tag = "system" if line["player"] == "GAME MASTER" else "public"
        messages.append((line["time"], line["player"], line["message"], tag))
    for name, events in logs.items():
        for event in events:
            if event["type"] == "private_msg":
                text = f"{event['message']}  \n'-> *{event['answer']}*"
                messages.append((event["time"], f"{name} -> {event['to']}", text, "private"))
    messages.sort()

    box = middle.container(height=600)
    for time, who, text, tag in messages:
        if not (t_start <= time < t_end):
            continue
        if kind == "Public" and tag != "public":
            continue
        if kind == "Private" and tag != "private":
            continue
        with box.container(border=True):
            st.markdown(f"**{who}** `{tag}`  \n{text}")

    #RIGHT -> INSPECTOR
    right.markdown(f"**Inspector - {selected}**")
    box = right.container(height=600)
    for event in logs[selected]:
        if not (t_start <= event["time"] < t_end):
            continue
        if event["type"] == "asked": #ASKED
            label, body = "received", event["content"]
        elif event["type"] == "answered": #ANSWERED
            calls = []
            tools_called = []
            for call in event["tool_calls"]:
                calls.append(f"{call['tool']} {call['args']}")
                tools_called.append(call["tool"])
            if calls:
                label = "calls " + ", ".join(tools_called)
            else:
                label = "answer"
            body = "\n".join(calls)
            if event["content"]:
                body += "\n\n" + event["content"]
        elif event["type"] == "tool_result": #TOOL RESULT
            label, body = f"result - {event['tool']}", event["result"]
        elif event["type"] == "private_msg": #PRIVATE MESSAGE
            label, body = f"pm -> {event['to']}", f"{event['message']}\n\n↳ {event['answer']}"
        else:
            label, body = event["type"], json.dumps(event, indent=2)

        with box.expander(f"{label} - {body[:50]}"):
            st.text(body)   

status = read_status()
if status and status["state"] == "running":
    show_progress()
else:
    show_replay()