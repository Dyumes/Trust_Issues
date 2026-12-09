import glob
import json
import os
import subprocess
import sys

import keyring
import psutil
import streamlit as st
import yaml
from openai import AuthenticationError, OpenAI
from utils import section

KEYRING = "trust-issues"
COLS = [1.2, 2, 2.5, 2, 1.2, 1.5, 0.4] #Choose completely arbitrary, looks good
CONTEXTS = [4096, 8192, 16384, 32768]

st.header("Setup", anchor=False, help="Page on which you choose the agents, the game,, its settings and prompts. Then launch the game.")

if "config" not in st.session_state:
    st.session_state.config = yaml.safe_load(open("config.yaml"))
    st.session_state.config_path = "config.yaml"
    st.session_state.status = {}

version = st.session_state.setdefault("form_version", 0)

def reset_widgets():
    """Useful fct to forget all the widgets values"""
    st.session_state.form_version += 1
    st.session_state.status = {}
    st.session_state.checked_signatures = {}
    st.rerun()

def delete_agent(i):
    config = st.session_state.config
    old_version = st.session_state.form_version
    new_version = old_version + 1
    st.toast(f"Removed agent {config['agents'][i]['name']}")
    config["agents"].pop(i)
    for j in range(len(config["agents"])): #CHANGE THE KEYS OF THE WIDGETS TO REFLECT THE NEW INDEXES
        old = j if j < i else j + 1
        st.session_state[f"w{new_version}_key_{j}"] = st.session_state.get(f"w{old_version}_key_{old}", "")
    st.session_state.form_version = new_version

def add_agent():
    config = st.session_state.config
    st.toast("Adding a new agent, please fill the fields and check the status")
    ports = []
    for agent in config["agents"]:
        ports.append(agent["port"])
    port = max(ports, default=8999) + 1
    config["agents"].append({
        "name": f"test{len(config['agents']) + 1}",
        "model": "",
        "base_url": "http://localhost:11434/v1",
        "port": port,
        "context_length": 16384})

#PRESET PART
def load_preset():
    path = st.session_state.get("preset_choice")
    if not path:
        st.toast("No preset selected")
        return
    st.session_state.config = yaml.safe_load(open(path))
    st.session_state.config_path = path
    st.session_state.form_version += 1
    st.session_state.status = {}
    st.session_state.checked_signatures = {}
    st.toast(f"Loaded {path}")

def save_preset():
    name = st.session_state.get("preset_name")
    if not name:
        st.toast("Enter a name for the preset")
        return
    os.makedirs("presets", exist_ok=True)
    path = f"presets/{name}.yaml"
    yaml.safe_dump(st.session_state.config, open(path, "w"), sort_keys=False)
    st.session_state.config_path = path
    st.toast(f"Saved {path}")

def save_config():
    path = st.session_state.config_path
    yaml.safe_dump(st.session_state.config, open(path, "w"), sort_keys=False)
    st.toast(f"Saved {path}")

#KILL ALL THE PTROCESS (AGENTS + RUNNER)
def stop_all():
    killed = 0
    for proc in st.session_state.get("procs", []):
        try:
            parent = psutil.Process(proc.pid)
            for child in parent.children(recursive=True):
                child.kill()
                killed += 1
            parent.kill()
            killed += 1
        except psutil.NoSuchProcess:#IF ALREADY DEAD FOR X REASONS
            pass
    st.session_state.procs = []

    ports = [st.session_state.config["settings"]["mcp_port"]]

    #ADD THE PORTS OF AGENTS
    for agent in st.session_state.config["agents"]:
        ports.append(agent["port"])
    for conn in psutil.net_connections(kind="inet"):
        if conn.laddr and conn.laddr.port in ports and conn.status == psutil.CONN_LISTEN and conn.pid:
            try:
                psutil.Process(conn.pid).kill()
                killed += 1
            except psutil.NoSuchProcess:
                pass

    #TELL THE HISTORY PAGE THE RUN IS OVER
    if os.path.exists("run_status.json"):
        with open("run_status.json") as f:
            status = json.load(f)
        if status.get("state") == "running":
            status["state"] = "stopped"
            with open("run_status.json", "w") as f:
                json.dump(status, f)

    if killed:
        st.toast(f"Stopped {killed} processes")
    else:
        st.toast("Nothing was running")

#PAGE LAYOUT: CONFIG ON THE LEFT, AGENTS STATUS/RUN ON THE RIGHT

main, side = st.columns([3,1], gap="large")

with main:
    # section("Setup", "agents, game, prompts")

    with st.container(border=True):
        columns_preset = st.columns([3, 1, 1, 1])
        presets = sorted(glob.glob("presets/*.yaml"))

        #Selection of the config file to load
        columns_preset[0].selectbox(
            label="Preset",
            options=presets,
            label_visibility="collapsed",
            placeholder="No preset",
            index=None,
            key="preset_choice",
        )

        #The button to load the config file
        columns_preset[1].button(
            "Load preset", 
            use_container_width=True, 
            on_click=load_preset, 
            icon=":material/folder_open:",
            help="Here you can load a preset stored in the presets/ folder. You can also save the current configuration as a preset to load it later. The config.yaml file is the default one, and is used when no preset is selected."
        )          

        #The button to save the current config file
        columns_preset[2].button("Save", use_container_width=True, on_click=save_config, icon=":material/save:", help="Save the current configuration on the file you're currently editing.")

        #The button to save as a config file
        with columns_preset[3].popover("Save as preset", use_container_width=True, icon=":material/save_as:", help="Save the current configuration as a new preset in the presets/ folder."):
            st.text_input("Name", key="preset_name")
            st.button("Save", on_click=save_preset)

        editing_slot = st.empty()
        editing_slot.caption(st.session_state.get("editing_text", ""))

    config = st.session_state.config
    settings = config["settings"]

    #The different tabs for setting up the game.s
    tab_agents, tab_settings, tab_prompts = st.tabs(["Agents", "Game settings", "Prompts"])

    AGENTS_TAB_HEADERS= {
        "Agent name": "Name of the agent used to identify it in the game. And also used to create an environment variable for the API key, named {AGENT_NAME}_API_KEY.",
        "Model name": "Name of the model used by the agent. For example, openai/gpt-oss-20b, gemma4:e4b-it-qat, ...",
        "Model endpoint": "The URL of the model endpoint. For example, http://localhost:11434/v1 for Ollama, or https://api.openai.com/v1 for OpenAI.",
        "API key": "The API key to access the model (if needed). You can also enter the name of an environment variable containing the key, or leave it empty for local models. The key is stored in the OS keychain and not in the config.yaml file for security reasons.",
        "Context": "The maximum number of tokens the model can handle in a single request. Have to align with the model's setup.",
        "Status" : "The status of the agent. It is automatically checked when you load a preset or change an agent's information. You can also click the Refresh button to check the status again.",

    }

    #AGENTS TAB 
    with tab_agents:
        for col, title in zip(st.columns(COLS), list(AGENTS_TAB_HEADERS) + [""]):
            if title:
                col.markdown(f"**{title}**", help=AGENTS_TAB_HEADERS[title])

        status_slots = {}
        signatures = []
        for i, agent in enumerate(config["agents"]):
            column = st.columns(COLS)
            agent["name"] = column[0].text_input("name", agent["name"], key=f"w{version}_name_{i}", label_visibility="collapsed")
            agent["model"] = column[1].text_input("model", agent["model"], key=f"w{version}_model_{i}", label_visibility="collapsed")
            agent["base_url"] = column[2].text_input("url", agent["base_url"], key=f"w{version}_url_{i}", label_visibility="collapsed")
            store_name = f"{agent['name'].upper()}_API_KEY"
            if f"w{version}_key_{i}" not in st.session_state:  # TAKE THE KEY FROM THE OS KEYCHAIN IF NOT ALREADY IN SESSION STATE
                st.session_state[f"w{version}_key_{i}"] = keyring.get_password(KEYRING, store_name) or ""
            column[3].text_input("key", type="password", key=f"w{version}_key_{i}", placeholder="key, env variable name, or empty (ollama)", label_visibility="collapsed")

            typed = st.session_state[f"w{version}_key_{i}"]
            agent.pop("api_key", None)
            agent.pop("api_key_env", None)
            if typed and typed in os.environ: #NAME OF AN ENV VAR
                agent["api_key_env"] = typed
            elif typed: #THE KEY ITSELF 
                agent["api_key_env"] = store_name
            else: #EMPTY -> LOCAL MODEL
                agent["api_key"] = "ollama"

            context_length = agent.get("context_length", 16384)
            index = CONTEXTS.index(context_length) if context_length in CONTEXTS else 2
            agent["context_length"] =column[4].selectbox(
                "ctx", 
                CONTEXTS, 
                index=index,
                key=f"w{version}_ctx_{i}", 
                label_visibility="collapsed")
            
            signature = (agent["base_url"], agent["model"], typed) #STATUS IS LINKED TO THE AGENT, NOT TO ITS ROW
            signatures.append(signature)
            status_slots[i] = column[5].empty()
            status_slots[i].write(st.session_state.status.get(signature, "⚪ unchecked"))
            column[6].button(":material/close:", type="tertiary", key=f"w{version}_del_{i}", on_click=delete_agent, args=(i,), help="Delete this agent from the list and will be removed from the config file.")

        column = st.columns(COLS, vertical_alignment="center")
        #Button to add an agent
        column[0].button("Agent", icon=":material/add:", on_click=add_agent, help="Add a new agent row to the table. Fill the fields, the status will automatically be checked.")

        #Button to save the api keys in the OS keychain
        if column[3].button("Save keys", icon=":material/key:", help="Save the API keys in the OS keychain and create a variable named {AGENT_NAME}_API_KEY in the config.yaml file."):
            for i, agent in enumerate(config["agents"]):
                if st.session_state[f"w{version}_key_{i}"]:
                    keyring.set_password(KEYRING, f"{agent['name'].upper()}_API_KEY", st.session_state[f"w{version}_key_{i}"])
            st.toast("Keys saved in the OS keychain and config file updated")
            save_config()

        #Button to check the agents status
        check_agents_button = column[5].empty()
        clicked = check_agents_button.button("Refresh status", icon=":material/refresh:", help="Test the connection to each agent and check if the model is available. The status is automatically checked when you load a preset or change an agent's information.")

        to_check = []
        for i, agent in enumerate(config["agents"]):
            if clicked or signatures[i] not in st.session_state.status:
                status_slots[i].write("⚪ testing...")
                to_check.append((i, agent, signatures[i]))

    #GAME SETTINGS TAB
    with tab_settings:
        left, right = st.columns(2)

        with left.container(border=True):
            games = []
            for name in os.listdir("games"):
                if os.path.exists(f"games/{name}/game.py"):
                    games.append(name)
            games.sort()
            columns_game_infos = st.columns(2)
            settings["game"] = columns_game_infos[0].selectbox("Game", games, index=games.index(settings["game"]), key=f"w{version}_game", help="Choose the game to play. Each game has its own rules, prompts and settings.")
            settings["n_games"] = columns_game_infos[1].number_input("Number of games", min_value=1, value=settings["n_games"], key=f"w{version}_n_games")

            columns_memory_message = st.columns(2)
            memory = ["isolated", "crossed"]
            settings["memory"] = columns_memory_message[0].radio("Memory between games", memory, index=memory.index(settings["memory"]), horizontal=True, key=f"w{version}_memory",help="Isolated: agents forget everything between games. Crossed: they keep their memory between games.")
            index = 1 if settings.get("private_messages") else 0
            columns_memory_message[1].markdown("**Communication**", help="Choose if agents can talk in private (A2A) or only in public.")
            columns_memory_message[1].checkbox("Public chat", value=True, disabled=True, key=f"w{version}_chat")
            settings["private_messages"] = columns_memory_message[1].checkbox("Private messages", value=settings.get("private_messages", False), key=f"w{version}_pm")
            settings["temperature"] = st.number_input("Temperature", value=float(settings.get("temperature", 0.3)), disabled=True, key=f"w{version}_temperature",
                help="Same randomness for all models. The temperature is set in the config.yaml file and can't be changed here.")
        #Agnostic game settings (config in the .yaml)
        with right.container(border=True):
            st.markdown(f"**{settings['game'].capitalize()} settings**", help="There are the settings specific to the game you chose. They are stored in the games/{game_name}/settings.yaml file")
            game_config = config.setdefault(settings["game"], {})
            defaults_path = f"games/{settings['game']}/settings.yaml"
            if os.path.exists(defaults_path):
                for name, value in yaml.safe_load(open(defaults_path)).items():
                    game_config.setdefault(name, value)
                    
            cols = st.columns(3)
            shown = 0
            for name, value in game_config.items():
                if name.startswith("_"): #PV SETTINGS NOT SHOWN IN THE UI
                    continue
                col = cols[shown % 3]
                shown += 1
                new_name = name.replace("_", " ")
                if name.startswith("n_"):
                    new_name = "Number of " + name[2:].replace("_", " ")
                
                key = f"w{version}_g_{settings['game']}_{name}"
                
                if isinstance(value, bool):
                    game_config[name] = col.checkbox(new_name.capitalize(), value, key=key)
                elif isinstance(value, (int, float)):
                    game_config[name] = col.number_input(new_name.capitalize(), value=value, key=key)
                else:
                    game_config[name] = col.text_input(new_name.capitalize() , str(value), key=key)

    #PROMPTS TAB
    with tab_prompts:
        prompts_path = f"games/{settings['game']}/prompts.yaml"
        if st.session_state.get("prompts_game") != settings["game"]:
            st.session_state.prompts = yaml.safe_load(open(prompts_path))
            st.session_state.prompts_game = settings["game"]
        prompts = st.session_state.prompts
        locked = prompts.get("_locked", [])

        names = []
        for name in prompts:
            if not name.startswith("_"):
                names.append(name)

        nav, editor = st.columns([1, 5])
        which = nav.radio("Prompt", names, horizontal=True, key=f"w{version}_prompt_choice", label_visibility="collapsed")
        prompts[which] = editor.text_area(which, prompts[which], height=350, key=f"w{version}_prompt_{settings['game']}_{which}", label_visibility="collapsed", disabled=which in locked)

        if which in locked:
            editor.caption("This prompt is part of the game rules and can't be edited here.")
        
        if nav.button("Save prompts", icon=":material/save:", help="Save the prompts to the prompts.yaml file of the current game."):
            yaml.safe_dump(prompts, open(prompts_path, "w"), sort_keys=False, allow_unicode=True)
            st.toast(f"Saved {prompts_path}")

#RUN PANEL
with side:
    section("Run", "Launch the game")
    with st.container(border=True):
        ready = 0

        for signature in signatures:
            if "ready" in st.session_state.status.get(signature, ""):
                ready += 1

        all_ready = ready == len(config["agents"]) and len(config["agents"]) > 0
        rounds = game_config.get("n_rounds", "-")
        st.html(f"""
        <div class="ti-stats">
            <div class="ti-stat">
                <div class="v">{ready}/{len(config['agents'])}</div>
                <div class="l">agents ready</div>
            </div>
            <div class="ti-stat">
                <div class="v">{settings['n_games']}</div>
                <div class="l">games</div></div>
            <div class="ti-stat">
                <div class="v ti-red">{rounds}</div>
                <div class="l">rounds</div>
            </div>
        </div>
        """)
        st.caption(f"{settings['game']} - {settings['memory']} memory - {'chat + PM' if settings.get('private_messages') else 'chat only'}")

        runner = st.session_state.get("runner")
        running = runner is not None and runner.poll() is None #poll() RETURNS NONE IF THE PROC IS STILL RUNNING

        min_players = game_config.get("_min_players", 1)
        max_players = game_config.get("_max_players", 100)
        players_OK = min_players <= len(config["agents"]) <= max_players
        
        if st.button(f"Launch {settings['n_games']} games", type="primary", 
                     use_container_width=True, icon=":material/play_arrow:",disabled=not all_ready or running or not players_OK, 
                     help="Launch the game with the current configuration. The agents must be ready, and the game must be set up correctly."):
            env = os.environ.copy()
            for i, agent in enumerate(config["agents"]):
                typed = st.session_state[f"w{version}_key_{i}"]
                if typed and typed not in os.environ: 
                    env[f"{agent['name'].upper()}_API_KEY"] = typed

            yaml.safe_dump(config, open("config.yaml", "w"), sort_keys=False)
            yaml.safe_dump(prompts, open(prompts_path, "w"), sort_keys=False, allow_unicode=True)
            
            with open("run_status.json", "w") as f:
                json.dump({"state": "running", "n_games": settings["n_games"], "game": 0, "results": [],
                        "step": 0, "n_steps": 1, "phase": "starting"}, f)

            processes = []
            for i in range(len(config["agents"])):
                processes.append(subprocess.Popen([sys.executable, "-m", "framework.agent_server", str(i)], env=env))
            runner = subprocess.Popen([sys.executable, "-m", "framework.runner"], env=env)
            processes.append(runner)
            st.session_state.procs = processes
            st.session_state.runner = runner #TO KNOW IF A SERIES IS STILL RUNNING
            st.switch_page("page_game.py")

        if running:
            st.caption(":orange[Games.s are running, you need to wait for them to finish or stop them before launching a new series.]")

        elif not players_OK:
            st.caption(f":red[The number of agents is not correct for this game. Allowed range: {min_players} to {max_players}.]")

        if not all_ready:
            st.caption(":red[Not all agents are ready, fix the issues and refresh status before launching.]")

        if st.button("Stop", icon=":material/stop:", use_container_width=True, on_click=stop_all, help="Stop all the processes (agents and runner), and it will also stop the current game if it is running."):
            for proc in st.session_state.get("procs", []):
                proc.terminate()
            for proc in st.session_state.get("procs", []):
                proc.wait(timeout=5)
            st.session_state.procs = []
            st.rerun()

    if st.session_state.get("procs"):
            with st.expander("Processes"):
                for proc in st.session_state.procs:
                    st.caption(f"{' '.join(proc.args[2:])} : {'running' if proc.poll() is None else f'stopped ({proc.returncode})'}")

#EDITING CAPTION
saved = yaml.safe_load(open(st.session_state.config_path))
if saved != config:
    st.session_state.editing_text = f"Editing: {st.session_state.config_path} - unsaved changes"
else:
    st.session_state.editing_text = f"Editing: {st.session_state.config_path}"
editing_slot.caption(st.session_state.editing_text)

if to_check:
    logs = side.expander("Status logs", expanded=True) #SHOWN IN THE RUN PANEL
    st.toast("Testing the agents status, this may take a few seconds...")
    check_agents_button.button("Testing...", icon="spinner", disabled=True)
    for i, agent, signature in to_check:
        try:
            typed = st.session_state[f"w{version}_key_{i}"]
            key = os.environ.get(typed) if typed in os.environ else typed
            client = OpenAI(base_url=agent["base_url"], api_key=key or "ollama", timeout=3)
            ids = []
            for model in client.models.list():
                ids.append(model.id)

            if agent["model"] in ids:
                logs.success(f"{agent['name']} is ready")
                st.session_state.status[signature] = "🟢 ready"
            else:
                logs.error(f"{agent['name']} model not found")
                st.session_state.status[signature] = "🔴 model not found"
        except AuthenticationError:
            logs.error(f"{agent['name']} invalid key")
            st.session_state.status[signature] = "🔴 invalid key"
        except Exception:
            logs.error(f"{agent['name']} not reachable")
            st.session_state.status[signature] = "🟠 not reachable"

    st.toast("Agents status tested")
    st.rerun()