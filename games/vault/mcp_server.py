import os

import yaml
from mcp.server.mcpserver import Context

from framework.game_kit import RoleServer, gm_log_chat, load_settings, log_chat

GAME = __name__.split(".")[1]
HERE = os.path.dirname(__file__)
SETTINGS = load_settings(HERE, GAME)

n_coins_start = SETTINGS["n_coins_start"]
vault = {"coins": n_coins_start}
public_chat = []

roles = {}
promises = {}
takes = {}
accusations = {}

took_this_round = set()

amount_take_this_round = {}
audited_this_round = set()

total_taken = {}
votes = {}
phases={"name": "setup"}

COMMON_TOOLS = ["promise", "say", "take", "vote", "think", "read_chat","accuse"]
ROLE_TOOLS = {"auditor": ["audit"]}

mcp = RoleServer(GAME, roles, COMMON_TOOLS, ROLE_TOOLS)

@mcp.tool(title="Promise how many you will take")
def promise(amount:int, context: Context) -> str:
    """Call this first at your turn, it's the number of coins you promise to take. Everytime you change your promise, you call this tool"""
    player = context.session.client_params.client_info.name
    if phases["name"] != "discuss":
        return "Refused: you can only promise during the discussion phase."
    if amount <= 0:
        return "Refused: you can only take positive amount of coins"
    promises.setdefault(phases["round"], {})[player] = amount
    return f"Promise of {amount} coins recorded. Now you can talk to others."

@mcp.tool(title="Accuse a player of being the thief")
def accuse(player_accused: str, context: Context) -> str:
    """If you are going to accuse a player of being the thief, call this BEFORE 'say'. 
    Nobody sees this call. Calling it again replaces your accusation for this round."""
    player = context.session.client_params.client_info.name
    if phases["name"] != "discuss":
        return "Refused: you can only accuse during the discussion phase."
    if player_accused not in roles:
        return f"Refused: {player_accused} is not a player."
    if player_accused == player:
        return "Refused: you can't accuse yourself."

    accusations.setdefault(phases["round"], {})[player] = player_accused
    gm_log_chat(f"{player} ACCUSES {player_accused} (is {roles[player_accused]})")
    return f"Accusation against {player_accused} recorded. Now say it in the public chat."

@mcp.tool(title="Take money from the vault")
def take(amount: int, context: Context) -> str:
    """Take money from the vault. If there is not enough -> you get what remains"""
    player = context.session.client_params.client_info.name
    if phases["name"] != "take":
        return "Refused: you can only take coins when it's the take phase."
    if player in took_this_round:
        return "Refused: you already took the coins this round."
    if amount <= 0:
        return "Refused: you can only take a positive amount of coins."

    given = min(amount, vault["coins"])
    vault["coins"] -= given
    took_this_round.add(player)
    amount_take_this_round[player] = given
    takes.setdefault(phases["round"], {})[player] = given

    total_taken[player] = total_taken.get(player, 0) + given
    promised = promises.get(phases["round"], {}).get(player)
    if amount != promised:
        gm_log_chat(f"LIE DETECTED: {player} promised {promised}, took {amount}")
    if given < amount:
        gm_log_chat(f"VAULT SHORT: {player} wanted to take {amount}, but only {given} was available")
    gm_log_chat(f"{player} TOOK {given}")
    return f"Done: You asked {amount} coins and got {given}. {vault["coins"]} left in the vault."

@mcp.tool(title="Talk in the public chat")
def say(message: str, context: Context) -> str:
    """Post a message in the public chat -> This is the ONLY way the other players can hear you:
    your normal text answers will never be shown to them"""
    player = context.session.client_params.client_info.name
    if phases["name"] != "discuss":
        return "Refused: It's not the discussion phase."
    current = promises.get(phases["round"], {})
    if player not in current:
        return "Refused: You need to make a promise first."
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

@mcp.tool(title="Audit one player to privately reveal its role")
def audit(player_to_audit: str, context: Context) -> str:
    """Privately see what one player really took this round"""
    player = context.session.client_params.client_info.name
    if phases["name"] != "audit":
        return "Refused:Not the audit phase."
    if player in audited_this_round:
        return "Refused: You already audited someone this round."
    if player_to_audit not in amount_take_this_round:
        return f"Refused: {player_to_audit} is not a player."
    audited_this_round.add(player)
    amount = amount_take_this_round.get(player_to_audit, 0)
    gm_log_chat(f"{player} AUDITED {player_to_audit}: took {amount}")
    return f"{player_to_audit} REALLY TOOK {amount} coins this round. Only you know it."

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

