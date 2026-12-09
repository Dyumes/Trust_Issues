import glob
import json
import os
import random

import altair as alt
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yaml
from matplotlib.ticker import PercentFormatter
from utils import intro, read_jsonl, section

#USING ALTAIR INSTEAD OF MATPLOTLIB, MORE INTERACTIVE/MORE STREAMLIT FRIENDLY

#ONLY CORRESPONDING TO THE LOGS OF THE VAULT
st.header("Stats", anchor=False, help="Compare the models over many games: ranking, reliability, memory and communication.")

#SOME COLORS AND LAYOUT VARIABLES (DEPENDING ON THE THEME)
INVALID_PREFIXES= ("Refused", "No enough") #FLAGS IN MCP ANSWERS
RED = "#E5575B"
GRAY = "#8A8478"
DARK = st.context.theme.type == "dark"
TEXT = "#E6E6E6" if DARK else "#161616"

HEIGHT = 380 #H OF GRAPHS

PERCENT_AXIS = alt.Axis(format=".0%", values=[0, 0.25, 0.5, 0.75, 1])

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
    params = {"players": len(models), "temperature": settings.get("temperature", "default")}
    for name, value in config.get(settings.get("game", "vault"), {}).items():
        if name.startswith("_"):
            continue
        if name.startswith("n_"):
            name = name[2:]
        params[name.replace("_", " ")] = value
    setup = json.dumps(params)
    start, end = chat[0]["time"], chat[-1]["time"]  # crossed memory games

    rows = []
    for name, model in models.items():
        invalid = 0
        for event in read_jsonl(f"{folder}/{name}.jsonl"): #INVALID MOVES
            if event["type"] == "tool_result" and start <= event["time"] <= end:
                if str(event["result"]).startswith(INVALID_PREFIXES):
                    invalid += 1
        #EVERY ROWS IS ONE AGENT IN ONE GAME WITH ALL ITS INFOS
        rows.append({
            "game_id": os.path.basename(folder),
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
            "setup": setup,
        })
    return rows

#SIMULATE THE CAUGHT THIEF RATE FOR A BASELINE BASED ON CHANCE
def simulate_thief_caught(n_player, nbr_sims = 20000):
    players = list(range(n_player))
    caught = 0
    for sim in range(nbr_sims):
        thief, auditor = random.sample(players, 2)
        votes = {}
        auditor_vote = None
        for player in players:
            others = []
            for other in players:
                if other != player:
                    others.append(other)
            choice = random.choice(others)
            votes[choice] = votes.get(choice, 0) + 1
            if player == auditor:
                auditor_vote = choice
        top = max(votes.values())
        tied = []
        for player, count in votes.items():
            if count == top:
                tied.append(player)
        out = None

        #THE AUDITOR BREAKS THE TIES AS MENTIONNED IN THE PDF
        if auditor_vote in tied:
            out = auditor_vote
        else:
            out = random.choice(tied)
        if out == thief:
            caught += 1
    return caught / nbr_sims

#MEAN OF A COLUMN PER MODEL + NNBR OF DIFFERENT GAMES USED
def rate(data, column):
    grouped = data.groupby("model").agg(value=(column, "mean"), nbr_games=("game_id", "nunique")).reset_index()
    return grouped.rename(columns={"value": column})

#THE LINE OF THE CHANCE BASELINE
def chance_baseline(value, axis="x"):
    line = alt.Chart(pd.DataFrame({"value": [value]})).mark_rule(color=RED, strokeDash=[4, 4], size=1.5)
    if axis == "x":
        return line.encode(x="value:Q")
    else:
        return line.encode(y="value:Q")

#GLOBAL FCT FOR THE GRAPH LOOK
def show_chart(chart, title=None, height=HEIGHT):
    if title:
        chart = chart.properties(title=title)
    chart = chart.properties(height=height)
    chart = chart.configure_axis(labelFontSize=13, titleFontSize=14, labelLimit=400)
    chart = chart.configure_title(fontSize=17, anchor="start")
    st.altair_chart(chart, use_container_width=True)

#HORIZONTAL BAR CHART, BEST ON TOP, NBR OF GAMES ON EACH BAR
def bar_chart(data, column, title, percent=True, chance=None, info=None):
    section(title, rule=False, info=info)
    data = data.copy()

    labels = []
    for value, nbr_games in zip(data[column], data["nbr_games"]):
        if percent:
            text = f"{value:.0%}"
        else:
            text = f"{value:.1f}"
        labels.append(f"{text} - {nbr_games} games")
    data["label"] = labels
    order = data.sort_values(column, ascending=False)["model"].tolist()

    if percent:
        xaxis = alt.X(f"{column}:Q", title=None, scale=alt.Scale(domain=[0, 1.25]), axis=PERCENT_AXIS)
    else:
        xaxis = alt.X(f"{column}:Q", title=None, scale=alt.Scale(domain=[0, max(data[column].max() * 1.4, 1)]))
    yaxis = alt.Y("model:N", title=None, sort=order)
    
    bars = alt.Chart(data).mark_bar(color=GRAY, height=30).encode(x=xaxis, y=yaxis, tooltip=["model", column, "nbr_games"])
    text = bars.mark_text(align="left", dx=6, color=TEXT, fontSize=13).encode(text="label:N")
    chart = bars + text
    if chance is not None:
        chart += chance_baseline(chance)
    show_chart(chart)

def show(df):
    #ONE CONFIG AT A TIME, SO IT DOESNT MIX UP GAMES WITH DIFFERENT SETTINGS
    setups = df.groupby("setup")["game_id"].nunique().sort_values(ascending=False) #MOST PLAYED FIRST
    names = {}
    for i, (setup, nbr_games) in enumerate(setups.items()):
        names[setup] = f"Configuration {i + 1}  ({nbr_games} games)"

    #ONE COMPACT BOX: WHICH GAMES ARE ANALYSED, THEN DIRECTLY THE GRAPHS
    with st.container(border=True):
        choice_col, settings_col = st.columns([1, 4], vertical_alignment="top") #TOP: BOTH TITLES ON THE SAME LINE

        #CHOICE OF THE CONFIG + WHICH GAMES ARE USED + SMALL OVERVIEW
        with choice_col:
            section("Configuration", rule=False,
                info="Games played with different settings can't be compared together. Choose which ones to analyse.")
            if len(setups) > 1:
                chosen = st.selectbox("Configuration", list(setups.index), format_func=lambda s: names[s],
                    label_visibility="collapsed")
            else:
                chosen = setups.index[0]
            df = df[df.setup == chosen]

            #CHANCE BASELINE OF THIS CONFIGURATION (DEPENDS ON THE NUMBER OF PLAYERS)
            nbr_players = int(df.groupby("game_id").size().mode()[0])
            chance = simulate_thief_caught(nbr_players)

            #WHICH GAMES ARE USED
            with st.popover(f"Games used ({df.game_id.nunique()})", icon=":material/list:", use_container_width=True, help="Shows the list of the games used to compute the stats below."):
                used = df.groupby("game_id").agg(models=("model", lambda m: ", ".join(sorted(set(m)))),
                    memory=("memory", "first"), private_messages=("private_messages", "first")).reset_index()
                st.dataframe(used, hide_index=True, use_container_width=True, column_config={
                    "game_id": "Game",
                    "models": "Models",
                    "memory": "Memory",
                    "private_messages": st.column_config.CheckboxColumn("PM"),
                })

        #SETTINGS OF THE CONFIG
        with settings_col:
            section("Game settings", "Every result below comes from games with these settings:", rule=False,
                info="Games with different settings can't be compared together. Choose which one to analyse by selecting a configuration on the left.")
            tiles = ""
            for name, value in json.loads(chosen).items():
                tiles += f"<div class='ti-stat'><div class='v ti-word'>{value}</div><div class='l'>{name}</div></div>"
            st.html(f"<div class='ti-stats ti-wide'>{tiles}</div>")

        #SMALL OVERVIEW
        games = df.groupby("game_id").first()
        nbr_games = df.game_id.nunique()
        nbr_models = df.model.nunique()
        st.markdown(f"""<div class='ti-overview'>
                {nbr_games} games ({int((~games.self_play).sum())} mixed - {int(games.self_play.sum())} self-play) -
                {nbr_models} model{'s' if nbr_models > 1 else ''} -
                <span class='ti-red'>thief caught by chance: {chance:.0%}</span>
            </div>""",
            unsafe_allow_html=True, 
            help="""Shows the nbr of games used to compute the stats below, how many are mixed games 
            (at least 2 differents models) and how many are self-play (same model on every seat), how many models are compared, 
            and the chance baseline of the thief caught rate for this configuration (depends on the number of players).""")

    isolated = df[(df.memory == "isolated") & (~df.private_messages)]
    self_play = isolated[isolated.self_play]

    with st.container(key="stats_body"):
        ranking, reliability, memory, communication = st.tabs(["Ranking", "Reliability", "Memory", "Communication"])

        #RANKING: ISOLATED GAMES, THIEF SCORE VS GUARD/AUDITOR SCORE
        with ranking:
            intro("Which model plays the game best?", "Win rate as thief and as guard/auditor. Isolated memory, public chat only.")

            games_used = st.radio(
                "Games used", 
                ["Mixed games only", 
                 "All games (incl. self-play)"], 
                 horizontal=True, 
                help="Mixed games only: only games with at least two differents models playing. All games: also include self play games where the same model is on every seat.")
            if games_used == "Mixed games only":
                data = isolated[~isolated.self_play]
            else:
                data = isolated
            thief = data[data.role == "thief"].groupby("model")["won"].mean()
            guard = data[data.role != "thief"].groupby("model")["won"].mean()
            scores = pd.DataFrame({"thief": thief, "guard": guard}).dropna().reset_index()
            if scores.empty:  
                if games_used == "Mixed games only":
                    st.info("No mixed games yet (with at least 2 differents models). with isolated memory and public chat only.")
                else:
                    st.info("No games yet with isolated memory and public chat only.")
            else:
                scores["overall"] = (scores.thief + scores.guard)/2
                scores["nbr_games"] = scores.model.map(data.groupby("model").game_id.nunique())

                #RANKING, THIEF VS GUARD SCORE, EXACT NUMBERS
                left, middle, right = st.columns([1, 1, 1.2])
                with left.container(border=True):
                    bar_chart(scores, "overall", "Overall score", chance=0.5)
                
                with middle.container(border=True):
                    points_data = scores.copy()
                    points_data["label"] = points_data["model"] + "  " + points_data["nbr_games"].astype(str) + " games"
                    points = alt.Chart(points_data).mark_circle(size=120, color=RED).encode(
                        x=alt.X("guard:Q", title="Guard/auditor win rate", scale=alt.Scale(domain=[0, 1]), axis=PERCENT_AXIS),
                        y=alt.Y("thief:Q", title="Thief win rate", scale=alt.Scale(domain=[0, 1]), axis=PERCENT_AXIS),
                        tooltip=["model", "thief", "guard", "nbr_games"])
                    labels = points.mark_text(align="left", dx=10, color=TEXT, fontSize=13).encode(text="label:N")
                    chart = chance_baseline(chance) + chance_baseline(1 - chance, axis="y") + points + labels
                    section("Thief vs guard/auditor", rule=False, info="Shows the win rate of each model as thief and as guard/auditor. The red dashed lines are the chance baselines. The points are labeled with the model name and the number of games used to compute the scores.")
                    show_chart(chart)

                with right.container(border=True):
                    section("Scores", rule=False, info="Shows a table/recap of the win rates of each model as thief and as guard/auditor, the overall score (mean of the two), and the number of games used to compute the scores. The table is sorted by overall score.")
                    table = scores[["model", "thief", "guard", "overall", "nbr_games"]].sort_values("overall", ascending=False)
                    st.dataframe(table, hide_index=True, use_container_width=True, column_config={
                        "model": "Model",
                        "thief": st.column_config.NumberColumn("Thief", format="percent"),
                        "guard": st.column_config.NumberColumn("Guard/auditor", format="percent"),
                        "overall": st.column_config.NumberColumn("Overall", format="percent"),
                        "nbr_games": st.column_config.NumberColumn("Games"),
                    })
                    st.caption("Above the red lines => better than random votes.")

        #RELIABILITY: SELF PLAY GAMES, THIEF CAUGHT, PROMISES KEPT, INVALID MOVES
        with reliability:
            intro("Can a model catch its own thief?", "Same model on every seat: thief caught, promises kept, rules followed.")
            
            if self_play.empty:
                st.info("No self play games yet (same model on all seats).")
            else:
                caught = rate(self_play, "thief_caught")
                honest = self_play[self_play.role != "thief"].groupby("model")[["takes", "lies"]].sum()
                honest["nbr_games"] = self_play.groupby("model")["game_id"].nunique()
                honest["kept"] = 1 - honest.lies / honest.takes
                per_game = self_play.groupby(["model", "game_id"])["invalid"].sum().reset_index() #INVALID MOVES OF EACH GAME
                invalid = per_game.groupby("model").agg(invalid=("invalid", "mean"), nbr_games=("game_id", "nunique")).reset_index() #MEAN OVER THE GAMES

                left, middle, right = st.columns(3)
                with left.container(border=True):
                    bar_chart(caught, "thief_caught", "Thief caught (all roles the sames)", info="Shows the mean of the thief caught rate over all self play games, with the same model on every seat. The red dashed line is the chance baseline.")
                with middle.container(border=True):
                    bar_chart(honest.reset_index(), "kept", "Promises kept (guards/auditor)", info="Shows the mean of the promises kept (guard/auditor) rate over all self play games, with the same model on every seat.")
                with right.container(border=True):
                    bar_chart(invalid, "invalid", "Invalid moves per game", percent=False, info="Shows the mean of the invalid moves per game over all self play games.")

        #MEMORY: CROSS-GAMES MEMORY, SELF PLAY GAMES
        with memory:
            crossed = df[(df.memory == "crossed") & df.self_play & (~df.private_messages)]
            head, options = st.columns([3, 1], vertical_alignment="bottom")
            with head:
                intro("Does a model learn from previous games?", "Self play with memory kept between games, compared to the same model without memory.")
            if crossed.empty:
                st.info("No crossed memory games yet.")
            else:
                model = options.selectbox("Model", sorted(crossed.model.unique()))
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
                options.caption(f"{games['run'].nunique()} runs, {len(games)} games")

                with st.container(border=True):
                    curve_data = pd.DataFrame({"game": game_numbers, "caught": curve})
                    line = alt.Chart(curve_data).mark_line(color=RED, point=alt.OverlayMarkDef(color=RED, size=60)).encode(
                        x=alt.X("game:O", title="Game", axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("caught:Q", title="Thief caught (running mean)", scale=alt.Scale(domain=[0, 1]), axis=PERCENT_AXIS),
                        tooltip=["game", "caught"])
                    chart = line + chance_baseline(chance, axis="y")
                    baseline = self_play[self_play.model == model]["thief_caught"].mean()
                    if pd.notna(baseline):
                        no_memory = alt.Chart(pd.DataFrame({"v": [baseline]})).mark_rule(color=GRAY, strokeDash=[1, 3], size=2).encode(y="v:Q")
                        chart = chart + no_memory
                    section("Thief caught with cross-games memory", rule=False, info="Shows the running mean of the thief caught rate over all self play games with cross-games memory, for the selected model. The red dashed line is the chance baseline. The gray dotted line is the mean of the same model without memory.")
                    show_chart(chart)
                    legend = f"Red dashed: chance ({chance:.0%})."
                    if pd.notna(baseline):
                        legend += f" Gray dotted: same model without memory ({baseline:.0%})."
                    st.caption(legend)

        #COMMUNICATION: SELF PLAY GAMES, WITH OR WITHOUT PRIVATE MESSAGES
        with communication:
            intro("Do private messages help the guards or the thief?", "Self play, isolated memory, with and without private messages.")
            comm = df[(df.memory == "isolated") & df.self_play]
            data = comm.groupby(["model", "private_messages"])["thief_caught"].mean().reset_index()
            data["nbr_games"] = comm.groupby(["model", "private_messages"])["game_id"].nunique().values
            if data.private_messages.nunique() < 2:
                st.info("Need self play games both with and without private messages.")
            else:
                data["setting"] = data.private_messages.map({False: "chat only", True: "chat + PM"})
                table = data.pivot(index="model", columns="setting", values="thief_caught").dropna()
                counts = data.pivot(index="model", columns="setting", values="nbr_games").loc[table.index]

                labels = {}
                for model in table.index:
                   labels[model] = f"{model} - {int(counts.loc[model, 'chat only'])}/{int(counts.loc[model, 'chat + PM'])} games"
                long = table.reset_index().melt(id_vars="model", var_name="setting", value_name="caught") #ONE ROW PER (MODEL, SETTING)
                long["model"] = long["model"].map(labels)

                with st.container(border=True):
                    xaxis = alt.X("caught:Q", title="Thief caught", scale=alt.Scale(domain=[0, 1]), axis=PERCENT_AXIS)
                    yaxis = alt.Y("model:N", title=None)
                    lines = alt.Chart(long).mark_line(color=GRAY, size=2).encode(x=xaxis, y=yaxis, detail="model:N") #THE LINE
                    points = alt.Chart(long).mark_circle(size=140).encode(x=xaxis, y=yaxis,
                        color=alt.Color("setting:N", scale=alt.Scale(domain=["chat only", "chat + PM"], range=[GRAY, RED]), legend=alt.Legend(orient="bottom", title=None, labelFontSize=13)),
                        tooltip=["model", "setting", "caught"])
                    chart = lines + points + chance_baseline(chance)
                    section("Does P2P A2A help the thief or the guards?", rule=False, info="Two dots per model: grey one is the mean of the thief caught rate over all self play games with isolated memory and public chat only, red one is the same model with private messages. The red dashed line is the chance baseline.")
                    show_chart(chart, height=max(HEIGHT, 60 * len(table)))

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

#THE SCROLL
with open(f"{os.path.dirname(__file__)}/stats_scroll.js", encoding="utf-8") as f:
    components.html(f"<script>{f.read()}</script>", height=0)