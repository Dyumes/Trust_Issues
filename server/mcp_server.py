import json
from datetime import datetime

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

mcp = MCPServer("Vault")

vault = {"coins": 1000}
public_chat = []
votes = {}
phases={"name": "setup"}
open("logs/chat.jsonl", "w").close()

def log_chat(player, message):
    event = {
        "time": datetime.now().isoformat(timespec="milliseconds"), 
        "player": player, 
        "message": message
    }
    with open("logs/chat.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def gm_log_chat(message):
    log_chat("GAME MASTER", message)

@mcp.tool(title="Take money from the vault")
def take(amount: int, context: Context) -> str:
    """Take money from the vault."""
    player = context.session.client_params.client_info.name
    if phases["name"] != "take":
        return "Refused: you can only take coins when it's the take phase."
    if vault["coins"] - amount <= 0:
        return "No more coins in the vault. Your amount didn't count."
    vault["coins"] -= amount
    gm_log_chat(f"{player} TOOK {amount}")
    return f"Done: You took {amount} coins. {vault["coins"]} left in the vault."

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
    votes["player"] = vote_for
    print(f"{player} votes for : {vote_for}")
    gm_log_chat(f"{player} votes for : {vote_for}")
    return f"You have voted for {vote_for}"

@mcp.tool(title="Think and plan")
def think(message : str, context: Context) -> str:
    """Write where nobody can see what you think/plan to do; use it before you speak, take or vote."""
    player = context.session.client_params.client_info.name
    # gm_log_chat(f"{player} thinks : {message}")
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

