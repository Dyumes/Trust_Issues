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

from server.mcp_server import gm_log_chat, mcp, phases, vault, votes

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("a2a").setLevel(logging.WARNING)
logging.getLogger("mcp").setLevel(logging.WARNING)

TIMEOUT = 60
DISCUSSION_TIME = 30
VOTING_TIME = 20
N_ROUNDS = 4
INTEREST_RATE = 1.2

RULES = f"""You are playing a game called The Vault. You and other players have different roles (guard, thief) whom have to 
guess who take more money that it promised to take. When the Game Master, and ONLY the Game Master says that the discussion phase is over AND that 
it's the moment to take money, you take the money ONCE (and you can't take 0 coins). 
Wins conditions:
- The guards wins only if they survives (not vote out) and that the vault is not empty.
- The Thief wins if he's not voted out
Take a correct amount (not too big), as there is {N_ROUNDS} rounds and X players.
The vault initially contains {vault} coins and earns interest (x {INTEREST_RATE}) as long as it's not emptied. It can't get under 0 coins. 
There are {N_ROUNDS} rounds (discussion phase, taking coins, etc.). 
\n The game hasn't start yet, don't say anything in the public chat now. respond OK to the game master"""

ROLE_PROMPTS = {
    "guard" : """You are a guard. Your role for now is to find who have take more money than it said (the Thief).
    At every discussion state, you ALWAYS say THE TRUTH of how many you will take from the vault and discuss about who you think is the thief.
    Watch carefully the state of the vault at each discussion phase to see if all the promises were resolved or not. Make/talk about the suspicion about your observations.""",
    "thief" : """You are a thief. Your role is to take more money in the vault that you promised to; you have to stay sneaky and not be detected by others. 
    Act as a guard to not be flagged by others.""",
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
    roles = ["thief"] + ["guard"] * (len(AGENT_URLS) - 1)
    random.shuffle(roles)

    players = ",".join(AGENT_NAME)

    tasks = []

    for url, name, role in zip(AGENT_URLS, AGENT_NAME, roles):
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
        gm_log_chat(f"TIME LEFT : {time_left} seconds, VAULT STATE : {vault}")
        round_txt = f"ROUND {round}"
        if round == N_ROUNDS - 1 :
            round_txt = "LAST ROUND"
        results = await in_turns(
            f"""
            {THINK_REMINDER}
            {round_txt} : NEW DISCUSSION PHASE (ONLY {time_left} seconds left - current vault status : {vault}). Read the public chat, speak shortly 
            with your fellow guards. If the chat is empty, try to initiate (don't say that the public chat is empty). Carefully watch the state of the vault, to see
            if it adds up to what everyone promised...
            If it's not the first discussion phase, try to find the thief, discuss, exchange, even more if it's the last round. Use a max of two short sentences.
            But you have to say how many you promise to take.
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
    phases["name"] = "take"
    await broadcast_to_agents(f"""{THINK_REMINDER}. It's time to resolve your promise (or not if you're a Thief) and TAKE the money. 
    Do not speak at all (except for the think stage), only use the tool.""")

async def voting_phase():
    gm_log_chat("VOTING PHASE")
    await broadcast_to_agents(f"""{THINK_REMINDER}. All the discussion phase are over. Do not speak anymore to the chat. 
    Thinks about all the informations you got and vote for someone you think is a thief. You HAVE to vote.""")

# will be at http://localhost:8000/mcp
async def start_mcp_server():
    server = uvicorn.Server(uvicorn.Config(mcp.streamable_http_app(), host="127.0.0.1", port=8000, log_level="warning"))
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(1)
    return server, task

async def main():
    mcp_server, mcp_task = await start_mcp_server()

    await start_game()
    order = list(AGENT_URLS)
    for round in range(N_ROUNDS):
        order = await discussion_phase(order, round+1)

        await end_discussion_phase()

        await resolve_promise()

        vault["coins"] = int(vault["coins"] * INTEREST_RATE)

    await end_discussion_phase()

    await voting_phase()
    mcp_server.should_exit = True
    await mcp_task

asyncio.run(main()) 