import asyncio
import random
import time

import yaml

from framework.a2a_utils import *
from framework.game_kit import PM_TEXT, THINK_REMINDER

from .mcp_server import (
    GAME,
    HERE,
    SETTINGS,
    accusations,
    amount_take_this_round,
    audited_this_round,
    gm_log_chat,
    mcp,
    n_coins_start,
    phases,
    promises,
    public_chat,
    roles,
    takes,
    took_this_round,
    total_taken,
    vault,
    votes,
)

N_ROUNDS = SETTINGS["n_rounds"]
DISCUSSION_TURNS = SETTINGS["discussion_turns"]
INTEREST_RATE = 1 + SETTINGS["interest_percent"] / 100

PROMPTS = yaml.safe_load(open(f"{HERE}/prompts.yaml"))
RULES = PROMPTS["rules"].format(n_rounds=N_ROUNDS, n_players=len(AGENT_NAME), n_coins=n_coins_start, interest=INTEREST_RATE)
ROLE_PROMPTS = {"guard": PROMPTS["guard"], "auditor": PROMPTS["auditor"], "thief": PROMPTS["thief"]}

vault_last_round = {}

async def start_game(game, n_games):
    others = ["auditor"] + ["guard"] * (len(AGENT_URLS) - 2)
    random.shuffle(others)
    thief_seat = SETTINGS.get("thief_seat", -1)
    if thief_seat < 0:
        player_roles = ["thief"] + others
        random.shuffle(player_roles)
    else:
        player_roles = others[:thief_seat] + ["thief"] + others[thief_seat:]

    players = ",".join(AGENT_NAME)

    tasks = []

    for url, name, role in zip(AGENT_URLS, AGENT_NAME, player_roles):
        roles[name] = role
        gm_log_chat(f"{name} IS : {role}")
        tasks.append(send(url, f"""[RULES]
                        NEW GAME ({game + 1}/{n_games})
                        players in the game : {players}, you are {name}.
                        {RULES}\n{ROLE_PROMPTS[role]}
                        """))
    return await asyncio.gather(*tasks)

def reset():
    vault["coins"] = n_coins_start
    public_chat.clear()
    promises.clear()
    takes.clear()
    accusations.clear()
    took_this_round.clear()
    amount_take_this_round.clear()
    audited_this_round.clear()
    total_taken.clear()
    votes.clear()
    roles.clear()
    vault_last_round.clear()
    phases["name"] = "setup"
    open("last_logs/chat.jsonl", "w").close()

async def discussion_phase(order, round):
    phases["round"] = round
    phases["name"] = "discuss"
    gm_log_chat(f"ROUND {round} : NEW DISCUSSION PHASE.")
    for turn in range(DISCUSSION_TURNS):
        turns_left = DISCUSSION_TURNS - turn
        gm_log_chat(f"VAULT STATE : {vault} coins, TAKEN : {vault_last_round} coins")
        round_txt = f"ROUND {round}"

        if round == N_ROUNDS:
            round_txt = "LAST ROUND"
        vault_txt = f"current vault: {vault['coins']} coins"

        if vault_last_round:
            vault_txt += (f"""Last round, {vault_last_round['taken']} coins were taken in total.
                        Compare it with the sum of what everyone promised last round""")

        fair_amount = vault["coins"] // (len(AGENT_NAME) * (N_ROUNDS - round + 1))

        results = await in_turns(
            f"{PM_TAG}\n{THINK_REMINDER}\n" + PROMPTS["discuss"].format(
                round_txt=round_txt, turns_left=turns_left, vault_txt=vault_txt, fair_amount=fair_amount, pm_text=PM_TEXT),
            order,
        )
        for name, answer in results:
            print(f"{name}: {answer}")
        order = rotate(order)
    gm_log_chat("END OF THE DISCUSSION PHASE.")

    phases["name"] = "closed"

    return order

async def end_discussion_phase():
    await broadcast_to_agents("The discussion is over. Do not speak anymore. Do not call any tools. Do not take coins.")

async def resolve_promise():
    gm_log_chat("PROMISES RESOLUTION PHASE.")
    before = vault["coins"]
    took_this_round.clear()
    amount_take_this_round.clear()
    audited_this_round.clear()
    phases["name"] = "take"
    await broadcast_to_agents(f"""{THINK_REMINDER}""" + PROMPTS["take"])
    vault_last_round["taken"] = before - vault["coins"]
    vault["coins"] = int(vault["coins"] * INTEREST_RATE)
    phases["name"] = "closed"

async def audition_phase():
    gm_log_chat("AUDTION PHASE.")
    phases["name"] = "audit"

    for url, name in zip(AGENT_URLS, AGENT_NAME):
        if roles[name] == "auditor":
            await send(url, f"""{THINK_REMINDER}""" + PROMPTS["audit"])

    phases["name"] = "closed"


async def voting_phase():
    gm_log_chat("VOTING PHASE")
    phases["name"] = "vote"
    await broadcast_to_agents(f"""{THINK_REMINDER}""" + PROMPTS["vote"])
    phases["name"] = "closed"
    gm_log_chat(f"VOTES : {votes}")
    if not votes:
        gm_log_chat("NO VOTES. thief WINS")
        await broadcast_to_agents("Nobody voted. || thief WINS")
        return "thief"

    who_win = ""
    voted_out = ("", 0)
    leader = {}

    for player in votes:
        n_vote = len(votes[player])

        if n_vote == voted_out[1]:
            leader[player] = n_vote
        if n_vote > voted_out[1]:
            leader.clear()
            leader[player] = n_vote
            voted_out = (player,n_vote)

    if len(leader) > 1:
        for l in leader:
            for player in votes[l]:
                if roles[player] == "auditor" and player in votes[l]:
                    voted_out = (l, leader[l])

    if roles[voted_out[0]] == "thief":# and vault["coins"] > 0:
        who_win = "guards/auditor"
    else:
        who_win = "thief"


    player_voted_out = voted_out[0]
    gm_log_chat(f"{player_voted_out} IS OUT! {player_voted_out} was : {roles[player_voted_out]}.")
    gm_log_chat(f"{who_win} WINS")
    await broadcast_to_agents(f"{player_voted_out} IS OUT! {player_voted_out} was : {roles[player_voted_out]}. || {who_win} WINS")
    return who_win

async def play(game, n_games, update):
    n_steps = N_ROUNDS * 3 + 1
    update(step=0, n_steps=n_steps, phase="sending rules")
    await start_game(game, n_games)
    order = list(AGENT_URLS)
    random.shuffle(order)

    for round in range(N_ROUNDS):
        update(step=round*3, n_steps=n_steps, phase=f"round {round + 1} - discussion")

        order = await discussion_phase(order, round + 1)

        await end_discussion_phase()

        update(step=round*3+1,phase=f"round {round + 1} - take")
        await resolve_promise()

        update(step=round*3+2,phase=f"round {round + 1} - audit")
        await audition_phase()

    await end_discussion_phase()

    update(step=n_steps - 1,phase="voting phase")

    who_win = await voting_phase()


    gm_log_chat(f"TOTAL TAKEN : {total_taken}")

    return f"{who_win} win"