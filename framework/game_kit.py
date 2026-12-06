import json
from datetime import datetime

import yaml
from mcp.server import MCPServer
from mcp.types import ListToolsResult

THINK_REMINDER = "Before continuing, write ONE REALLY SHORT sentence with what you really THINK and plan to do. Nobody will see it."

config = yaml.safe_load(open("config.yaml"))
PM_TEXT = ""
if config["settings"].get("private_messages"):
    PM_TEXT = "You can privately send messages (max 2) to other players, only you two will see the message."

def load_settings(here, game):
    """Defaults of the game (settings.yaml), overwritten by the UI"""
    return yaml.safe_load(open(f"{here}/settings.yaml")) | config.get(game, {})

def log_chat(player, message):
    event = {
        "time": datetime.now().isoformat(timespec="milliseconds"), 
        "player": player, 
        "message": message
    }
    with open("last_logs/chat.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def gm_log_chat(message):
    log_chat("GAME MASTER", message)

class RoleServer(MCPServer):
    """MCP server where each player ONLY sees common_tools + the tools of its role"""
    def __init__(self, name, roles, common_tools, role_tools):
        super().__init__(name)
        self.roles = roles
        self.common_tools = common_tools
        self.role_tools = role_tools

    async def _handle_list_tools(self, context, parameters):
        player = context.session.client_params.client_info.name
        role_allow = self.common_tools + self.role_tools.get(self.roles.get(player), [])
        tools = await self.list_tools()
        tools_accepted = []
        for tool in tools:
            if tool.name in role_allow:
                tools_accepted.append(tool)
        return ListToolsResult(tools=tools_accepted)

