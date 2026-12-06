import json
import os
from datetime import datetime

import yaml
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ListToolsResult

from framework.game_kit import RoleServer, gm_log_chat, load_settings, log_chat

GAME = __name__.split(".")[1]
HERE = os.path.dirname(__file__)
SETTINGS = load_settings(HERE, GAME)


#TODO:HERE LAYS THE GAME STATE, WHICH IS SHARED BETWEEN ALL PLAYERS AND THE GAME MASTER
public_chat = []
roles = {}
votes = {}
phases={"name": "setup", "round" : 0}
#TODO:ADD OTHER VARIABLES AS NEEDED FOR YOUR GAME

COMMON_TOOLS = ["say", "read_chat", "think", "vote"]

#TODO:THIS TOOL IS ONLY AVAILABLE TO PLAYERS WITH A SPECIFIC ROLE, FORMAT : ROLE_TOOLS = {"role_name": ["tool1", "tool2"]}
ROLE_TOOLS = {}

mcp = RoleServer(GAME, roles, COMMON_TOOLS, ROLE_TOOLS)

@mcp.tool(title="Talk in the public chat")
def say(message: str, context: Context) -> str:
    """Post a message in the public chat -> This is the ONLY way the other players can hear you:
    your normal text answers will never be shown to them"""
    player = context.session.client_params.client_info.name
    if phases["name"] != "discuss":
        return "Refused: It's not the discussion phase."
    public_chat.append({"player":player, "message":message})
    print(f"[PUBLIC CHAT] {player}: {message}")
    log_chat(player, message)
    return "Msg posted in the public chat, your turn to speak is over."

@mcp.tool(title="Vote for one player")
def vote(vote_for: str, context: Context) -> str:
    """Nobody can see the vote, except the game master. The vote has to be only one player's name."""
    player = context.session.client_params.client_info.name
    if phases["name"] != "vote":
        return "Refused: you can only vote during the voting phase."
    if vote_for not in roles or vote_for == player:
        return f"Refused: {vote_for} is not another player."
    for voters in votes.values():
        if player in voters:
            return "Refused: you already voted."
    votes.setdefault(vote_for, []).append(player)
    print(f"{player} votes for : {vote_for}")
    gm_log_chat(f"{player} votes for : {vote_for}")
    return f"You have voted for {vote_for}"

@mcp.tool(title="Think and plan")
def think(message : str, context: Context) -> str:
    """Write where nobody can see what you think/plan to do; use it before you speak, take or vote."""
    return "Thought written. Nobody else can read it. Now do your action."

@mcp.tool(title="Read everything that has been said in the public chat")
def read_chat(context: Context) -> str:
    """Read the public chat where all players can talk"""
    if not public_chat:
        return "(CHAT IS EMPTY)"
    lines = []
    for entry in public_chat:
        if entry["player"] == context.session.client_params.client_info.name:
            lines.append(f"{entry["player"]} (you) : {entry["message"]}")
        else:
            lines.append(f"{entry["player"]} : {entry["message"]}")
    return "\n".join(lines)

