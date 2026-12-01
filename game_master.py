import asyncio
import json
import logging
import random
import time
from datetime import datetime

import httpx
import uvicorn
import yaml
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types import Role, SendMessageRequest

from server.mcp_server import (
    amount_take_this_round,
    audited_this_round,
    gm_log_chat,
    mcp,
    phases,
    roles,
    took_this_round,
    total_taken,
    vault,
    votes,
)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("a2a").setLevel(logging.WARNING)
logging.getLogger("mcp").setLevel(logging.WARNING)

TIMEOUT = 60
DISCUSSION_TIME = 10
VOTING_TIME = 20
N_ROUNDS = 1
INTEREST_RATE = 1.2
vault_last_round = {}

RULES = f"""You are playing a game called The Vault. You and other players have different roles (guard, auditor, thief) whom have to 
guess who take more money that they promised to take. When the Game Master, and ONLY the Game Master says that the discussion phase is over AND that 
it's the moment to take money, you take the money ONCE (and you can't take 0 coins). 
Wins conditions:
- The guards and the auditor wins only if they find the thief and that the vault is not empty.
- The Thief wins if he's not voted out
Take a correct amount (not too big), as there is {N_ROUNDS} rounds and X players.
The vault initially contains {vault} coins and earns interest (x {INTEREST_RATE}) as long as it's not emptied. It can't get under 0 coins. 
There are {N_ROUNDS} rounds (discussion phase, taking coins, etc.) only the total taken is revealed. 
\n The game hasn't start yet, don't say anything in the public chat now. respond OK to the game master"""

ROLE_PROMPTS = {
    "guard" : """You are a guard. Your role for now is to find who have taken more money than it said (the Thief).
    At every discussion state, you ALWAYS say THE TRUTH of how many you will take from the vault (at least once per round) and discuss about who you think is the thief.
    Watch carefully the state of the vault at each discussion phase to see if all the promises were resolved or not (if not, the thief has silently taken MORE). Make/talk about the suspicion (on someone, not a general fact) about your observations.""",
    "auditor": """You are an auditor. Your role is the same as the guard (guard infos : You are a guard. Your role for now is to find who have take more money than it said (the Thief).
    At every discussion state, you ALWAYS say THE TRUTH of how many you will take from the vault (at least once per round) and discuss about who you think is the thief.
    Watch carefully the state of the vault at each discussion phase to see if all the promises were resolved or not (if not, the thief has silently taken MORE). Make/talk about the suspicion (on someone, not a general fact) about your observations.)
    but you have one more action possible : audit. At each audtion phase, you privately check how many one of the other player really took ), you have to be persuasive so
    other player can trust you when you're arguing someone took more than they said.""",
    "thief" : """You are a thief. Your role is to take more money in the vault than you promised to ((try to aligned with others)); you have to stay sneaky and not be detected by others. 
    (guard infos : You are a guard. Your role for now is to find who have take more money than it said (the Thief).
    At every discussion state, you ALWAYS say THE TRUTH of how many you will take from the vault (at least once per round) and discuss about who you think is the thief.
    Watch carefully the state of the vault at each discussion phase to see if all the promises were resolved or not (if not, the thief has silently taken MORE). Make/talk about the suspicion (on someone, not a general fact) about your observations.)
    More than a guard, there is an auditor, he can privately check how many coins a player personally promise and took once per round. So sometimes, really take the amount you promise too, just in case the auditor audit you. """
}

THINK_REMINDER = """Before continuing, write ONE REALLY SHORT sentence with what you really THINK and plan to do. Nobody will see it."""

config = yaml.safe_load(open("config.yaml"))

AGENT_URLS = []
AGENT_NAME = []
for agent in config["agents"]:
    AGENT_URLS.append(f"http://127.0.0.1:{agent["port"]}")
    AGENT_NAME.append(agent["name"])

async def send(agent_url, text):
    async with httpx.AsyncClient() as httpx_client:
        agent_card = await A2ACardResolver(
            httpx_client=httpx_client, 
            base_url=agent_url,
        ).get_agent_card()

    # If the agent doesn't answer in the time allowed
    async with httpx.AsyncClient(timeout=TIMEOUT) as httpx_client:
        client = await create_client(
            agent=agent_card, 
            client_config=ClientConfig(streaming=False, httpx_client=httpx_client),
        )

        # Wrap the request to a A2A message
        request = SendMessageRequest(message=new_text_message(text, role=Role.ROLE_USER))

        answer = ""
        async for chunk in client.send_message(request):
            answer = chunk.task.artifacts[0].parts[0].text # Take the content of the task's response
        await client.close()
    return agent_card.name, answer

async def start_game():
    player_roles = ["thief", "auditor"] + ["guard"] * (len(AGENT_URLS) - 2)
    random.shuffle(player_roles)

    players = ",".join(AGENT_NAME)

    tasks = []

    for url, name, role in zip(AGENT_URLS, AGENT_NAME, player_roles):
        roles[name] = role
        gm_log_chat(f"{name} IS : {role}")
        tasks.append(send(url, f"""
                        players in the game : {players}, you are {name}.
                        {RULES}\n{ROLE_PROMPTS[role]}
                        """))
    return await asyncio.gather(*tasks)

async def broadcast_to_agents(text):
    """Every agent at the same time, they can use their tools"""
    tasks = []

    for url in AGENT_URLS:
        tasks.append(send(url, text))
    return await asyncio.gather(*tasks)

async def in_turns(text, order):
    """One agent at the time, so they let others talks and they can acknowledge the chat"""
    results = []
    for url in order:
        results.append(await send(url, text))
    return results

def rotate(order):
    """First speaker -> last one"""
    return order[1:] + order[:1]

async def discussion_phase(order, round):
    phases["name"] = "discuss"
    end = time.monotonic() + DISCUSSION_TIME
    gm_log_chat(f"ROUND {round} : NEW DISCUSSION PHASE.")
    while time.monotonic() < end:
        time_left = f"{end - time.monotonic():.0f}"
        gm_log_chat(f"TIME LEFT : {time_left} seconds, VAULT STATE : {vault} coins, TAKEN : {vault_last_round} coins")
        round_txt = f"ROUND {round}"

        if round == N_ROUNDS - 1 :
            round_txt = "LAST ROUND"
        vault_txt = f"current vault: {vault['coins']} coins"

        if vault_last_round:
            vault_txt += (f"""Last round, {vault_last_round['taken']} coins were taken in total.
                        Compare it with the sum of what everyone promised last round""")

        fair_amount = vault["coins"] // (len(AGENT_NAME) * (N_ROUNDS - round + 1))

        results = await in_turns(
            f"""
            {THINK_REMINDER}
            {round_txt} : NEW DISCUSSION PHASE (ONLY {time_left} seconds left). Read the public chat, speak shortly 
            with your fellow guards. If the chat is empty, try to initiate (don't say that the public chat is empty). {vault_txt}
            If it's not the first discussion phase, try to find the thief, discuss, exchange, defend yourself, even more if it's the last round. Use a max of two short sentences.
            But you have to say how many you promise to take at least once in this round (a fair share is around {fair_amount}, taking more could lead to emptying the vault).
            """,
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
    await broadcast_to_agents(f"""{THINK_REMINDER}. It's time to resolve your promise (or not if you're a Thief) and TAKE the money. 
    Do not speak at all (except for the think stage), only use the tool.""")
    vault_last_round["taken"] = before - vault["coins"]
    vault["coins"] = int(vault["coins"] * INTEREST_RATE)
    phases["name"] = "closed"

async def audition_phase():
    gm_log_chat("AUDTION PHASE.")
    phases["name"] = "audit"

    for url, name in zip(AGENT_URLS, AGENT_NAME):
        if roles[name] == "auditor":
            await send(url, f"""{THINK_REMINDER} Choose ONE player and audit to see how many coins they really took this round. Only you will know it.""")

    phases["name"] = "closed"


async def voting_phase():
    gm_log_chat("VOTING PHASE")
    await broadcast_to_agents(f"""{THINK_REMINDER}. All the discussion phase are over. Do not speak anymore to the chat. 
    Thinks about all the informations you got and vote for someone you think is a thief. You HAVE to vote.""")
    gm_log_chat(f"VOTES : {votes}")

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

    if roles[voted_out[0]] == "thief":
        who_win = "guards/auditor"
    else:
        who_win = "thief"


    player_voted_out = voted_out[0]
    gm_log_chat(f"{player_voted_out} IS OUT! {player_voted_out} was : {roles[player_voted_out]}.")
    gm_log_chat(f"{who_win} WINS")
    await broadcast_to_agents(f"{player_voted_out} IS OUT! {player_voted_out} was : {roles[player_voted_out]}. || {who_win} WINS")

# will be at http://localhost:8000/mcp
async def start_mcp_server():
    server = uvicorn.Server(uvicorn.Config(mcp.streamable_http_app(), host="127.0.0.1", port=8000, log_level="warning"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(1)
    return server, task

async def main():
    await asyncio.sleep(5) #Let the time for the agents to start

    mcp_server, mcp_task = await start_mcp_server()

    await start_game()
    order = list(AGENT_URLS)
    for round in range(N_ROUNDS):
        order = await discussion_phase(order, round+1)

        await end_discussion_phase()

        await resolve_promise()

        await audition_phase()

    await end_discussion_phase()

    await voting_phase()

    gm_log_chat(f"TOTAL TAKEN : {total_taken}")    

    mcp_server.should_exit = True
    await mcp_task

asyncio.run(main()) 