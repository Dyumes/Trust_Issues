import asyncio
import importlib
import json
import logging
import os
import shutil
import time
from datetime import datetime

import uvicorn
import yaml

from framework.a2a_utils import AGENT_URLS, RESET_TAG, send

status = {}

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("a2a").setLevel(logging.WARNING)
logging.getLogger("mcp").setLevel(logging.WARNING)

settings = yaml.safe_load(open("config.yaml"))["settings"]
GAME = settings["game"]
N_GAMES = settings["n_games"]
MEMORY = settings.get("memory", "isolated")
MCP_PORT = settings.get("mcp_port", 8000)

#game/vault/game.py -> expose mcp, reset(), play(game, n_games)
game = importlib.import_module(f"games.{GAME}.game")

RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")

# will be at http://localhost:MCP_PORT/mcp
async def start_mcp_server():
    server = uvicorn.Server(uvicorn.Config(game.mcp.streamable_http_app(), host="127.0.0.1", port=MCP_PORT, log_level="warning"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(1)
    return server, task

def update(**args):
    """Write where the run is -> UI can read it and display it"""
    status.update(args)
    with open("run_status.json.tmp", "w") as f:
        json.dump(status, f)
    os.replace("run_status.json.tmp", "run_status.json")


async def main():
    update(state="running", n_games=N_GAMES, game=0, results=[], durations=[], step=0, n_steps=1, phase="starting agents")
    await asyncio.sleep(5)  # Let the time for the agents to start

    update(phase="starting MCP server")
    mcp_server, mcp_task = await start_mcp_server()

    for n in range(N_GAMES):
        update(game=n, game_start=time.time(), step=0, n_steps=1, phase="resetting memory" if MEMORY == "isolated" else "starting")
        if MEMORY == "isolated":
            tasks = []
            for url in AGENT_URLS:
                tasks.append(send(url, RESET_TAG))
            await asyncio.gather(*tasks)

        game.reset()
        result = await game.play(n, N_GAMES, update)
        status["results"].append(result or "done")
        status["durations"].append(time.time() - status["game_start"])
        update()

        destination = f"logs/{GAME}/games/{RUN_ID}_g{n + 1:02d}"
        shutil.copytree("last_logs", destination)
        full = yaml.safe_load(open("config.yaml"))
        used = {"settings": full["settings"], GAME: game.SETTINGS, "agents": full["agents"]}
        yaml.safe_dump(used, open(f"{destination}/config.yaml", "w"), sort_keys=False)
        
    update(state="done")
    mcp_server.should_exit = True
    await mcp_task

if __name__ == "__main__":
    asyncio.run(main())