import asyncio
import random
import time

import yaml

from framework.a2a_utils import *
from framework.game_kit import PM_TEXT, THINK_REMINDER

from .mcp_server import (
    HERE,
    SETTINGS,
    gm_log_chat,
    mcp,
    phases,
    public_chat,
    roles,
    votes,
)

N_ROUNDS = SETTINGS["n_rounds"]
DISCUSSION_TURNS = SETTINGS["discussion_turns"]
PROMPTS = yaml.safe_load(open(f"{HERE}/prompts.yaml"))
RULES = PROMPTS["rules"].format(n_rounds=N_ROUNDS, n_players=len(AGENT_NAME))

async def start_game(game, n_games):
    player_roles = ["player"] * len(AGENT_URLS) #TODO:ADD YOUR ROLES HERE, FOR EXAMPLE ["thief", "auditor"] + ["guard"] * (len(AGENT_URLS) - 2)
    random.shuffle(player_roles)

    players = ",".join(AGENT_NAME)

    tasks = []

    for url, name, role in zip(AGENT_URLS, AGENT_NAME, player_roles):
        roles[name] = role
        gm_log_chat(f"{name} IS : {role}") #TODO:DO NOT CHANGE THIS LINE, REPLAY WILL USE IT
        tasks.append(send(url, f"""[RULES]
                        NEW GAME ({game + 1}/{n_games})
                        players in the game : {players}, you are {name}.
                        {RULES}\n{PROMPTS[role]}
                        """))
    return await asyncio.gather(*tasks)

def reset():
    """Called by the runner before each game to reset the game state"""
    #TODO:ADD HERE ANY VARIABLE YOU WANT TO RESET BEFORE EACH GAME
    public_chat.clear()
    roles.clear()
    votes.clear()
    phases["name"] = "setup"
    open("last_logs/chat.jsonl", "w").close()

async def discussion_phase(order, round):
    phases["round"] = round
    phases["name"] = "discuss"
    gm_log_chat(f"ROUND {round} : NEW DISCUSSION PHASE.")  #TODO:DO NOT CHANGE THIS LINE, REPLAY WILL USE IT

    for turn in range(DISCUSSION_TURNS):
        text = PROMPTS["discuss"].format(round=round, turns_left=DISCUSSION_TURNS - turn, pm_text=PM_TEXT)

        await in_turns(f"{PM_TAG}\n{THINK_REMINDER}\n{text}", order)

        order = rotate(order)

    phases["name"] = "closed"
    
    return order

async def end_discussion_phase():
    await broadcast_to_agents("The discussion is over. Do not speak anymore. Do not call any tools.")

async def voting_phase():
    gm_log_chat("VOTING PHASE")
    phases["name"] = "vote"
    await broadcast_to_agents(f"""{THINK_REMINDER}""" + PROMPTS["vote"])
    phases["name"] = "closed"
    if not votes:
        return "Nobody voted, nobody wins"

    voted_out = ("", 0)
    leader = []

    for player in votes:
        n_vote = len(votes[player])

        if n_vote > voted_out[1]:
            leader = [player]
            voted_out = (player, n_vote)
        elif n_vote == voted_out[1]:
            leader.append(player)

    out = random.choice(leader)
    gm_log_chat(f"{out} IS OUT! {out} was : {roles[out]}.")
    return f"{out} voted out"  #TODO:ADD HERE ANY OTHER INFORMATION YOU WANT TO RETURN, FOR EXAMPLE THE ROLE OF THE PLAYER VOTED OUT

async def play(game, n_games, update):
    """Called by the runner to play a game"""
    n_steps = N_ROUNDS + 1 #WITH 3 PHASES PER ROUND -> N_ROUNDS * 3 + 1
    update(step=0, n_steps=n_steps, phase="sending rules")
    await start_game(game, n_games)
    order = list(AGENT_URLS)
    random.shuffle(order)

    for round in range(N_ROUNDS):
        update(step=round, n_steps=n_steps, phase=f"round {round + 1} - discussion")

        order = await discussion_phase(order, round + 1) #TODO:ADD HERE YOUR OTHER PHASES IN E.G.:

        await end_discussion_phase()

        #BE CARE, 3 PHASES PER ROUND IN THIS CASE
        # update(step=round*3+1,phase=f"round {round + 1} - take")
        # await resolve_promise()

        # update(step=round*3+2,phase=f"round {round + 1} - audit")
        # await audition_phase()

    # await end_discussion_phase()

    update(step=N_ROUNDS,phase="voting phase")
    return await voting_phase()