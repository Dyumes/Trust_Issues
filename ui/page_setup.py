import glob
import json
import os
import subprocess
import sys

import keyring
import streamlit as st
import yaml
from openai import AuthenticationError, OpenAI

KEYRING = "trust-issues"
COLS = [1.2, 2, 2.5, 2, 1.2, 1.5, 0.4] #Choose completely arbitrary, looks good
CONTEXTS = [4096, 8192, 16384, 32768]

st.header("Setup")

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
columns_preset[1].button("Load preset", use_container_width=True, on_click=load_preset)

config = st.session_state.config
settings = config["settings"]

#The button to save the current config file
columns_preset[2].button("Save", use_container_width=True, on_click=save_config)

#The button to save as a config file
with columns_preset[3].popover("Save as preset", use_container_width=True):
    st.text_input("Name", key="preset_name")
    st.button("Save", on_click=save_preset)

st.caption(f"Editing: {st.session_state.config_path}")

#The different tabs for setting up the game.s
tab_agents, tab_settings, tab_prompts = st.tabs(["Agents", "Game settings", "Prompts"])

#AGENTS TAB 
with tab_agents:
    for col, title in zip(st.columns(COLS), ["Agent name", "Model name", "Model endpoint", "API key", "Context", "Status", ""]):
        col.markdown(f"**{title}**")

    status_slots = {}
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
        
        status_slots[i] = column[5].empty()
        status_slots[i].write(st.session_state.status.get(i, "⚪ unchecked"))
        if column[6].button("X", key=f"w{version}_del_{i}"):
            st.toast(f"Removed agent {agent['name']}")
            config["agents"].pop(i)
            reset_widgets()

    column = st.columns(COLS)
    #Button to add an agent
    if column[0].button("+ Agent"):
        st.toast("Adding a new agent, please fill the fields and check the status")
        ports = []
        for a in config["agents"]:
            ports.append(a["port"])
        port = max(ports, default=8999) + 1

        config["agents"].append({
            "name": f"test{len(config['agents']) + 1}", 
            "model": "",
            "base_url": "http://localhost:11434/v1", 
            "port": port, 
            "context_length": 16384})
        
        reset_widgets()

    #Button to check the agents status
    checked = st.session_state.setdefault("checked_signatures", {})

    check_agents_button = column[5].empty()
    clicked = check_agents_button.button("Refresh status")

    to_check = []
    for i, agent in enumerate(config["agents"]):
        signature = (agent["base_url"], agent["model"], st.session_state[f"w{version}_key_{i}"])
        if clicked or checked.get(i) != signature:
            status_slots[i].write("⚪ testing...")
            to_check.append((i, agent, signature))

    if to_check:
        column[0].markdown("_Status logs:_")
        st.toast("Testing the agents status, this may take a few seconds...")
        check_agents_button.button("Testing...", icon="spinner", disabled=True)
        for i, agent, signature in to_check:
            checked[i] = signature
            try:
                typed = st.session_state[f"w{version}_key_{i}"]
                key = os.environ.get(typed) if typed in os.environ else typed
                client = OpenAI(base_url=agent["base_url"], api_key=key or "ollama", timeout=3)
                ids = []
                for model in client.models.list():
                    ids.append(model.id)

                if agent["model"] in ids:
                    st.success(f"{agent['name']} is ready")
                    st.session_state.status[i] = "🟢 ready"
                else:
                    st.error(f"{agent['name']} model not found")
                    st.session_state.status[i] = "🔴 model not found"
            except AuthenticationError:
                st.error(f"{agent['name']} invalid key")
                st.session_state.status[i] = "🔴 invalid key"
            except Exception:
                st.error(f"{agent['name']} not reachable")
                st.session_state.status[i] = "🟠 not reachable"

        st.toast("Agents status tested")
        st.rerun()

    #Button to save the api keys in the OS keychain
    if column[3].button("Save keys"):
        for i, agent in enumerate(config["agents"]):
            if st.session_state[f"w{version}_key_{i}"]:
                keyring.set_password(KEYRING, f"{agent['name'].upper()}_API_KEY", st.session_state[f"w{version}_key_{i}"])
        st.toast("Keys saved in the OS keychain and config file updated")
        save_config()

#GAME SETTINGS TAB
with tab_settings:
    games = []
    for name in os.listdir("games"):
        if os.path.exists(f"games/{name}/game.py"):
            games.append(name)
    games.sort()
    columns_game_infos = st.columns(2)
    settings["game"] = columns_game_infos[0].selectbox("Game", games, index=games.index(settings["game"]), key=f"w{version}_game")
    settings["n_games"] = columns_game_infos[1].number_input("Number of games", min_value=1, value=settings["n_games"], key=f"w{version}_n_games")

    columns_memory_message = st.columns(2)
    memory = ["isolated", "crossed"]
    settings["memory"] = columns_memory_message[0].radio("Memory between games", memory, index=memory.index(settings["memory"]), horizontal=True, key=f"w{version}_memory")
    index = 1 if settings.get("private_messages") else 0
    settings["private_messages"] = columns_memory_message[1].radio("Communication", ["public chat", "+ private"], horizontal=True, index=index, key=f"w{version}_pm") == "+ private"

    #Agnostic game settings (config in the .yaml)
    st.markdown(f"**{settings['game']} settings**")
    game_config = config.setdefault(settings["game"], {})
    defaults_path = f"games/{settings['game']}/settings.yaml"
    if os.path.exists(defaults_path):
        for name, value in yaml.safe_load(open(defaults_path)).items():
            game_config.setdefault(name, value)
            
    cols = st.columns(3)
    for j, (name, value) in enumerate(game_config.items()):
        col = cols[j % 3]
        if isinstance(value, bool):
            game_config[name] = col.checkbox(name.replace("_", " "), value, key=f"w{version}_g_{settings['game']}_{name}")
        elif isinstance(value, (int, float)):
            game_config[name] = col.number_input(name.replace("_", " "), value=value, key=f"w{version}_g_{settings['game']}_{name}")
        else:
            game_config[name] = col.text_input(name.replace("_", " "), str(value), key=f"w{version}_g_{settings['game']}_{name}")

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

    which = st.radio("Prompt", names, horizontal=True, key=f"w{version}_prompt_choice", label_visibility="collapsed")
    prompts[which] = st.text_area(which, prompts[which], height=350, key=f"w{version}_prompt_{settings['game']}_{which}", label_visibility="collapsed", disabled=which in locked)

    if which in locked:
        st.caption("This prompt is part of the game rules and can't be edited here.")
    
    if st.button("Save prompts"):
        yaml.safe_dump(prompts, open(prompts_path, "w"), sort_keys=False, allow_unicode=True)
        st.toast(f"Saved {prompts_path}")

#LAUNCH / STOP BUTTONS
st.divider()

cols = st.columns([4, 1])
if cols[0].button(f"Launch {settings['n_games']} games", type="primary", use_container_width=True):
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
    processes.append(subprocess.Popen([sys.executable, "-m", "framework.runner"], env=env))
    st.session_state.procs = processes
    st.switch_page("page_game.py")

if cols[1].button("Stop", use_container_width=True):
    for proc in st.session_state.get("procs", []):
        proc.terminate()
    for proc in st.session_state.get("procs", []):
        proc.wait(timeout=5)
    st.session_state.procs = []
    st.rerun()

for proc in st.session_state.get("procs", []):
    st.caption(f"{' '.join(proc.args[2:])} : {'running' if proc.poll() is None else f'stopped ({proc.returncode})'}")