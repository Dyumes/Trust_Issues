import glob
import os

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import yaml
from matplotlib.ticker import PercentFormatter
from utils import read_jsonl

#ONLY CORRESPONDING TO THE LOGS OF THE VAULT
st.header("Stats")

plt.style.use("dark_background")

def read_game(folder):
    """One saved game -> one row per agent"""
    config = yaml.safe_load(open(f"{folder}/config.yaml"))
    chat = read_jsonl(f"{folder}/chat.jsonl")
    if not chat:
        return []
    models = {}
    for agent in config["agents"]:
        models[agent["name"]] = agent["model"]

    #EVERYTHING FROM THE GM LINES OF chat.jsonl
    roles = {}
    takes = {}
    lies = {}
    voted_out, winner = None, None
    for line in chat:
        if line["player"] != "GAME MASTER":
            continue
        msg = line["message"]
        if " IS : " in msg:
            name, role = msg.split(" IS : ")
            roles[name] = role.strip()
        elif " IS OUT!" in msg:
            voted_out = msg.split(" IS OUT!")[0]
        elif msg.endswith(" WINS"):
            winner = msg[:-len(" WINS")]
        elif msg.startswith("LIE DETECTED: "):
            name = msg[len("LIE DETECTED: "):].split(" promised")[0]
            lies[name] = lies.get(name, 0) + 1
        elif " TOOK " in msg:
            name = msg.split(" TOOK ")[0]
            takes[name] = takes.get(name, 0) + 1
    if winner is None: #NOT FINISHED
        return []

    run, _, number = os.path.basename(folder).rpartition("_g")#"20261204_163012_g03" -> "20261204_163012", game 3
    settings = config["settings"]
    start, end = chat[0]["time"], chat[-1]["time"]  # crossed memory games

    rows = []
    for name, model in models.items():
        invalid = 0
        for event in read_jsonl(f"{folder}/{name}.jsonl"): #INVALID MOVES
            if event["type"] == "tool_result" and start <= event["time"] <= end:
                if str(event["result"]).startswith(("Refused", "No enough")):
                    invalid += 1
        rows.append({
            "run": run or os.path.basename(folder),
            "game": int(number) if number.isdigit() else 1,
            "agent": name,
            "model": model,
            "role": roles.get(name),
            "self_play": len(set(models.values())) == 1,
            "memory": settings.get("memory", "isolated"),
            "private_messages": settings.get("private_messages", False),
            "thief_caught": roles.get(voted_out) == "thief",
            "won": (winner == "thief") == (roles.get(name) == "thief"),
            "takes": takes.get(name, 0),
            "lies": lies.get(name, 0),
            "invalid": invalid,
        })
    return rows

def bar_chart(data, column, title, percent=True):
    data = data.sort_values(column) #BEST ON TOP
    fig, ax = plt.subplots(figsize=(6, 0.5 * len(data) + 1))
    bars = ax.barh(data["model"], data[column])

    labels = []
    for value in data[column]:
        labels.append(f"{value:.0%}" if percent else f"{value:.1f}")
    ax.bar_label(bars, labels=labels, padding=3)

    if percent:
        ax.set_xlim(0, 1)
        ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.set_title(title)
    st.pyplot(fig, clear_figure=True, use_container_width=False)

def show(df):
    n_games = df.groupby(["run", "game"]).ngroups
    st.caption(f"{n_games} games loaded")

    isolated = df[(df.memory == "isolated") & (~df.private_messages)]
    self_play = isolated[isolated.self_play]

    ranking, reliability, memory, communication = st.tabs(["Ranking", "Reliability", "Memory", "Communication"])

    #RANKING: ISOLATED GAMES, THIEF SCORE VS GUARD/AUDITOR SCORE
    with ranking:
        games_used = st.radio("Games used", ["Mixed games only", "All games (incl. self-play)"], horizontal=True)
        if games_used == "Mixed games only":
            data = isolated[~isolated.self_play]
        else:
            data = isolated
        thief = data[data.role == "thief"].groupby("model")["won"].mean()
        guard = data[data.role != "thief"].groupby("model")["won"].mean()
        scores = pd.DataFrame({"thief": thief, "guard": guard}).dropna().reset_index()
        if scores.empty:
            st.info("No isolated chat only games yet.")
        else:
            scores["overall"] = (scores.thief + scores.guard)/2
            bar_chart(scores, "overall", "Overall ranking (mean of thief score and guard/auditor score)")

            fig, ax = plt.subplots()
            ax.scatter(scores["guard"], scores["thief"], s=80)
            for index, row in scores.iterrows(): 
                ax.annotate(row["model"], (row["guard"], row["thief"]), xytext=(6, 0), textcoords="offset points")
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.set_xlabel("Guard/auditor score (win rate)")
            ax.set_ylabel("Thief score (win rate)")
            ax.set_title("Thief vs guard/auditor")
            st.pyplot(fig, clear_figure=True, use_container_width=False)

    #RELIABILITY: SELF PLAY GAMES, THIEF CAUGHT, PROMISES KEPT, INVALID MOVES
    with reliability:
        if self_play.empty:
            st.info("No self play games yet (same model on all seats).")
        else:
            caught = self_play.groupby("model")["thief_caught"].mean().reset_index()
            honest = self_play[self_play.role != "thief"].groupby("model")[["takes", "lies"]].sum()
            honest["kept"] = 1 - honest.lies / honest.takes
            per_game = self_play.groupby(["model", "run", "game"])["invalid"].sum().reset_index() #INVALID MOVES OF EACH GAME
            invalid = per_game.groupby("model")["invalid"].mean().reset_index() #MEAN OVER THE GAMES

            left, right = st.columns(2)
            with left:
                bar_chart(caught, "thief_caught", "Thief caught (all roles the same model)")
            with right:
                bar_chart(honest.reset_index(), "kept", "Promises kept (guards/auditor)")
            bar_chart(invalid, "invalid", "Invalid moves per game", percent=False)

    #MEMORY: CROSS-GAMES MEMORY, SELF PLAY GAMES
    with memory:
        crossed = df[(df.memory == "crossed") & df.self_play & (~df.private_messages)]
        if crossed.empty:
            st.info("No crossed memory games yet.")
        else:
            model = st.selectbox("Model", sorted(crossed.model.unique()))
            games = crossed[crossed.model == model].groupby(["run", "game"])["thief_caught"].first().reset_index()
            games = games.sort_values(["run", "game"])
            rates = {} #GAME NUMBER -> RUNNING MEANS (ONE PER RUN)
            for run in games["run"].unique():
                caught = 0
                played = 0
                for _, row in games[games["run"] == run].iterrows():
                    played += 1
                    caught += row["thief_caught"]
                    rates.setdefault(row["game"], []).append(caught / played)
                        #MEAN OVER THE RUNS FOR EACH GAME NUMBER
            game_numbers = sorted(rates)
            curve = []
            for number in game_numbers:
                curve.append(sum(rates[number]) / len(rates[number]))

            fig, ax = plt.subplots()
            ax.plot(game_numbers, curve, marker="o", label="crossed memory")
            baseline = self_play[self_play.model == model]["thief_caught"].mean()
            if pd.notna(baseline):
                ax.axhline(baseline, linestyle="--", color="gray", label=f"no memory ({baseline:.0%})")
            ax.set_ylim(0, 1)
            ax.yaxis.set_major_formatter(PercentFormatter(1))
            ax.set_xlabel("Game")
            ax.set_ylabel("Thief caught (running mean)")
            ax.set_title("Thief caught with cross-games memory")
            ax.legend()
            st.pyplot(fig, clear_figure=True, use_container_width=False)

    #COMMUNICATION: SELF PLAY GAMES, WITH OR WITHOUT PRIVATE MESSAGES
    with communication:
        comm = df[(df.memory == "isolated") & df.self_play]
        data = comm.groupby(["model", "private_messages"])["thief_caught"].mean().reset_index()
        if data.private_messages.nunique() < 2:
            st.info("Need self play games both with and without private messages.")
        else:
            data["setting"] = data.private_messages.map({False: "chat only", True: "chat + PM"})
            table = data.pivot(index="model", columns="setting", values="thief_caught")

            fig, ax = plt.subplots(figsize=(6, 0.5 * len(table) + 1))
            for i, (model, row) in enumerate(table.iterrows()):
                ax.plot([row["chat only"], row["chat + PM"]], [i, i], color="gray") #THE LINE
            ax.scatter(table["chat only"], range(len(table)), s=80, label="chat only")
            ax.scatter(table["chat + PM"], range(len(table)), s=80, label="chat + PM")
            ax.set_yticks(range(len(table)), table.index)
            ax.set_xlim(0, 1)
            ax.xaxis.set_major_formatter(PercentFormatter(1))
            ax.set_xlabel("Thief caught")
            ax.set_title("Does P2P A2A help the thief or the guards?")
            ax.legend()
            st.pyplot(fig, clear_figure=True, use_container_width=False)

@st.cache_data(ttl=30)
def load(folders):
    rows = []
    for folder in folders:
        if os.path.exists(f"{folder}/config.yaml"):
            rows += read_game(folder)
    return pd.DataFrame(rows)

df = load(sorted(glob.glob("logs/vault/games/*")))
if df.empty:
    st.info("No finished game yet.")
else:
    show(df)

st.dataframe(df[df.run == "20261207_112916"])  # TEMPORARY DEBUG