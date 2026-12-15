import os
import subprocess
import sys
import time

import psutil
import yaml

NBR_GAMES = 10
NBR_ROUNDS = 4
NBR_DISCUSSIONS_TURN = 2
COINS_START = 1000
INTERSET_RATE = 20
NBR_PLAYERS = 5
CONTEXT_LENGTH = 16384
TEMPERATURE = 1.0
MCP_PORT = 8000
FIRST_AGENT_PORT = 9000

models = [
    "gemma4:e2b-it-qat", 
    "gemma4:e4b-it-qat", 
    "qwen3.5:4b", 
    # "qwen3.5:9b"
    ]
endpoints = ["http://127.0.0.1:11434/v1"]
done_file = "experiment_done.txt"

#Just a useful fct to load the vault settings -> used in build_config()
def load_vault_settings():
    with open("games/vault/settings.yaml", encoding="utf-8") as f:
        vault = yaml.safe_load(f)
    vault["n_rounds"] = NBR_ROUNDS
    vault["discussion_turns"] = NBR_DISCUSSIONS_TURN
    vault["n_coins_start"] = COINS_START
    vault["interest_percent"] = INTERSET_RATE
    return vault

#Build the config for a given experiment
def build_config(players_models, memory="isolated", private_messages=False, thief_seat=-1):
    config = {
        "settings" : {
                "game": "vault",
                "memory": memory,
                "private_messages": private_messages,
                "n_games": NBR_GAMES,
                "mcp_port": MCP_PORT,
                "temperature": TEMPERATURE,
        },
        "vault" : load_vault_settings(),
        "agents" : []
    }
    config["vault"]["_thief_seat"] = thief_seat

    for i, model in enumerate(players_models):
        config["agents"].append({
            "name": f"player_{i}",
            "base_url": endpoints[0],
            "model": model,
            "port": FIRST_AGENT_PORT + i,
            "context_length": CONTEXT_LENGTH,
            "api_key": "ollama",
        })
    return config

#Kill agents + runner processes and free the ports
def kill_all_processes(processes):
    for proc in processes:
        try:
            parent = psutil.Process(proc.pid)
            for child in parent.children(recursive=True):
                child.kill()
            parent.kill()
        except psutil.NoSuchProcess:
            pass

#Run the experiment for a given config
def run_experiment(config):
    with open("config.yaml", "w", encoding="utf-8") as f:
        yaml.dump(config, f)

    agents = []
    for i in range(len(config["agents"])):
        agents.append(subprocess.Popen([sys.executable, "-m", "framework.agent_server", str(i)]))
    time.sleep(5)
    result = subprocess.run([sys.executable, "-m", "framework.runner"])
    kill_all_processes(agents)
    time.sleep(2)
    return result.returncode == 0

#Build the experiments to run for reliability, memory and comm
experiments = []
for model in models:
    experiments.append((f"reliability_{model}", build_config([model] * NBR_PLAYERS)))
for model in models:
    experiments.append((f"memory_{model}", build_config([model] * NBR_PLAYERS, memory="crossed")))
for model in models:
    experiments.append((f"communication_{model}", build_config([model] * NBR_PLAYERS, private_messages=True)))

#Old experiments runs for ranking
# for model_a in models:
#     for model_b in models:
#         if model_a != model_b:
#             players = [model_a] + [model_b] * (NBR_PLAYERS - 1)
#             experiments.append((f"ranking_{model_a}_vs_{model_b}_thief", build_config(players, thief_seat=0, n_games=NBR_GAMES // 2)))
#             experiments.append((f"ranking_{model_a}_vs_{model_b}_guard", build_config(players, thief_seat=1, n_games=NBR_GAMES // 2)))
print(experiments)

done = []
if os.path.exists(done_file):
    with open(done_file, "r", encoding="utf-8") as f:
        for line in f:
            done.append(line.strip())

for name, config in experiments:
    if name in done:
        #Already done -> skipped
        continue
    print(f"-------RUNNING EXPERIMENT {name}------")
    if run_experiment(config):
        with open(done_file, "a", encoding="utf-8") as f:
            f.write(name + "\n")
    else:
        print(f"EXPERIMENT {name} FAILED")