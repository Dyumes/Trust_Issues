
import asyncio
import json
from datetime import datetime

import yaml
from openai import AsyncOpenAI

from a2a_utils import A2A_PLAYER_TOOL, AGENTS, MAX_PRIVATE_MSG, send
from tools_utils import *

#Class to create an agent reading it's informations from config.yaml

config = yaml.safe_load(open("config.yaml"))

REMINDER = "REMINDER : other player only see thwat you send with your tools. Text answers only goes to the game master"
#TODO: SCORIIIIING
class Agent:
    def __init__(self, config):
        self.name = config["name"]
        self. model = config["model"]
        self.base_url = config["base_url"]
        self.peers = AGENTS
        self.lock = asyncio.Lock()
        self.messages = [
            {"role": "system",
             "content": (
                 f"""You are {self.name}, a player in a game with other AI player, runs by a Game Master.
                 1) The Game Master explains the rules and your role (if you have any) at the start of the game, then tells you each phase of the game.
                 2) You act ONLY through the tools that you have access too. Read their descriptions to know what each of them does
                 3) The other players CAN ONLY SEE WHAT YOU SEND THROUGH "COMMUNICATIONS" TOOLS.
                 Your text answers goes to the game master and will never been seen by the players.
                 So if you intend to communicate with other players, use the tools.
                 4) When you are done with your tools, answer the Game Master with just "OK"
                 """
             )}
        ]
        self.log_file = f"logs/{self.name}.jsonl"
        open(self.log_file, "w").close()
        self.client = AsyncOpenAI(base_url=config["base_url"], api_key=config["api_key"])

    async def ask(self, message, tools=None):
        print(self.name, f"is asked to : {message}")

        self.messages.append({
            "role": "user",
            "content": message + REMINDER
        })

        self.log({"type": "asked", "content": message})
        return await self.call(tools)
    
    async def compact(self):
        pass 

    async def call(self, tools = None):
        if tools:
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=self.messages, 
                tools=tools
            )
        else:
            completion = await self.client.chat.completions.create(
                model=self.model,
                messages=self.messages, 
            )
        message = completion.choices[0].message
        self.messages.append(message)

        requested = []
        if message.tool_calls:
            for tool_call in message.tool_calls:
                requested.append({"tool": tool_call.function.name, "args": tool_call.function.arguments})
        self.log({"type": "answered", "content": message.content, "tool_calls": requested, "prompt_tokens": completion.usage.prompt_tokens})
        return message

    async def act(self, message, tools, mcp_client, can_pm= False, steps_max = 5):
        if can_pm:
            tools = tools + [A2A_PLAYER_TOOL]
        n_private_msg = 0
        msg = await self.ask(message, tools)

        for step in range(steps_max):
            if not msg.tool_calls:
                return msg
            for call in msg.tool_calls:
                call_name = call.function.name
                call_args = call.function.arguments
                if call_name == "Private_communication":
                    call_args = json.loads(call_args)
                    receiver = call_args["to"]
                    if n_private_msg >= MAX_PRIVATE_MSG:
                        result = "Refused: cannot send any private message"
                    elif receiver == self.name or receiver not in self.peers:
                        result = f"""Refused. cannot send a msg to yourself/to a player that doesn't exist '{receiver}'"""
                    else:
                        n_private_msg += 1
                        _, answer = await send(self.peers[receiver], f"[PM from {self.name}] {call_args['message']}")
                        self.log({"type": "private_msg", "to": receiver, "message": call_args["message"], "answer": answer})
                        result = f"{receiver} answered privately: {answer}"
                else:
                    result = await execute(mcp_client, call_name, call_args)
                print(f"{self.name} : {call_name} {call_args} -> {result}")
                self.messages.append({"role" : "tool", "tool_call_id": call.id, "content": result})
                self.log({"type": "tool_result", "tool": call_name, "result": result})

            msg = await self.call(tools)

        return msg

    def log(self, event):
        event["time"] = datetime.now().isoformat(timespec="milliseconds")

        with open(self.log_file, "a", encoding="utf-8") as file:
            file.write(json.dumps(event) + "\n")



def create_agents():
    agents : list[Agent] = []

    for agent in config["agents"]:
        agents.append(Agent(agent))
  
    print(f"# of agents in this session : {len(agents)}")

    return agents


 