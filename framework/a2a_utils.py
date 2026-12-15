import asyncio

import httpx
import yaml
from a2a.client import A2ACardResolver, ClientConfig, create_client
from a2a.helpers import new_text_message
from a2a.types import Role, SendMessageRequest

TIMEOUT = 600
MAX_PRIVATE_MSG = 4

config = yaml.safe_load(open("config.yaml"))

AGENTS = {}

for agent in config["agents"]:
    AGENTS[agent["name"]] = f"http://127.0.0.1:{agent["port"]}"

PM_TAG = "[DISCUSS]"
RESET_TAG = "[RESET]"

AGENT_URLS = list(AGENTS.values())
AGENT_NAME = list(AGENTS)

async def send(agent_url, text):
    try:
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
    except Exception as error:
        print(f"SEND FAILED {agent_url} : {type(error).__name__}: {error}")
        return AGENT_NAME[AGENT_URLS.index(agent_url)], ""

A2A_PLAYER_TOOL = {
    "type": "function",
    "function": {
        "name": "Private_communication",
        "description": "Send a private message to ONE player. Only that player reads it, and you get their answer.",
        "parameters": {
            "type": "object",
            "properties": {
                "to": {"type": "string", "description": "the player name"},
                "message": {"type": "string"},
            },
            "required": ["to", "message"],
        },
    },
}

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