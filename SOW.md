# Statements of Work

### 23.11.2026 -> 25.11.2026
---

TODO: ENHANCE THE MD FOR THE FIRST PART (DONT FORGET THE DOCS)

1) Deploy ollama on laptop

*Done*:
- Install ollama
- Pull a model (for now gemma4:e2b, will change to gemma4:e2b-it-qat)
- Configure context size (on server-side by OLLAMA_CONTEXT_LENGTH) and parallelization
- Verification with ollama ps
- Test parallel sessions and get results
- Test tool calling with gemma4:e2b-it-qt

*Problem*

2) Connect to the model from Python

*Done*:
- Python project environement 
- Model called through the OpenAI API through /v1/chat/completions
- Configurable base URL, model name and API key in config.yaml
- Run sequentially several agents on the same model 
- History per agent

*Problem*:

    Docs used :

    https://ollama.com/library/gemma4:e2b

    https://docs.ollama.com/

    https://ollamaherd.com/guides/ollama-concurrent-requests

    https://developers.openai.com/api/reference/python

    https://docs.python.org/3/library/asyncio-task.html#asyncio.gather

#### Model selection ; GPU = RTX 4060 LAPTOP 8GB (available ~6.9GB)

SERVER SETTINGS : 
- OLLAMA_CONTEXT_LENGTH = 16384
- OLLAMA_NUM_PARALLEL = 5
- OLLAMA_FLASH_ATTENTION = 1
- OLLAMA_KV_CACHE_TYPE = q8_0

| Model | Context Size | Parallel | Size | Processor | Good to work (all on gpu) | 1 agent : "Count from 1 to 100 separated by a coma" | Token/s |
| -- | -- | -- | -- | -- | -- | -- | -- |
| qwen3.5:9b| 16384 | 5 | 8.4GB | 34%/66% CPU/GPU | No | 102.8s | 13.8 |
| qwen3.5:9b| 8192 | 5 | 7.3GB | 22%/78% CPU/GPU | No | 47.1s | - | 
| qwen3.5:9b| 4096 | 5 | 6.7GB | 16%/84% CPU/GPU | No | 97.2s | - | 
| qwen3.5:4b| 16384 | 5 | 5 GB | 100% GPU | Yes | 66.7s | 67.9|
| qwen3.5:4b| 8192 | 5 | 4.4 GB | 100% GPU | Yes | 64.9s | - |
| qwen3.5:4b| 4096 | 5 | 3.7 GB | 100% GPU | Yes | 43.9s | - |
| gemma4:e4b-it-qat | 16384 | 5 | 3.5GB | 100% GPU | Yes | 18.4s | 65.7 |
| gemma4:e4b-it-qat | 8192 | 5 | 3.4GB | 100% GPU | Yes | 16.2s | - |
| gemma4:e4b-it-qat | 4096 | 5 | 3.3GB | 100% GPU | Yes | 17.2s | - |
| gemma4:e2b-it-qat | 16384 | 5 | 1.9GB | 100% GPU | Yes | 11.4s | 119.4 | 
| gemma4:e2b-it-qat | 8192 | 5 | 1.9GB | 100% GPU | Yes | 12.1s | - |
| gemma4:e2b-it-qat | 4096 | 5 | 1.9GB | 100% GPU | Yes | 15.4s | - |

3) Connect MCP -> to one model
*Done* :
- MCP server (in server/mcp_server.py, using the mcp SDK, on http://localhost:8000/mcp)
- Tools are discovered from the server (list_tools), converted to the OpenAI tools format (get_tools), and executed on the server. 
- Agent.act() asks the model, run every requested tool on the MCP server, send the result back and loop unitl the model answers is with text (steps_max = safety limit).
- Logs per agent, emptied every time the agent starts.

*Problems*:
- Tool result "I take 3 coins...", the usage of "I" was ambiguous and Gemma asked for take a second time, so I fixed it by putting "Done:You..." so there is less confusion.
- gemma4:e2b seems to be lost way faster than e4b. So, I'm continuing with e4b for the test and for benchmarking, I will test again the 2 bilions parameters one.
- act() first did only one round of tools so when the models wanted to chain two tools (eg.: read_chat then say), the second one was never executed and the answer was empty. The fix was to loop over tool rounds.
- The vault and the public chat lives in the MCP server so it keeps their values between two runs of the client until the server is restarted.


    Docs used:

    https://medium.com/@ashishpandey2062/mcp-vs-tool-calling-the-missing-standard-ai-developers-were-begging-for-c45b9273003c

    https://py.sdk.modelcontextprotocol.io/client/

### 26.11.2026 -> 30.11.2026
---
4) Connect A2A (basic rex exchanges)
*Done* :
- a2a-sdk, 1.3.1 version
- Each agent is an A2A server (agent_server.py) using uvicorn + Starlette. The executor (VaultAgentExecutor) creates a task, runs Agent.act() (So Gemma + MCP), puts the answer in an artifact and completes the task.
- Agent Card served with their name, model in the desciption and url. No authentication for now (will see if necessary), as everything run locally.
- The Game Master is an A2A client, it reads the agent URLS from the config.yaml, fetches each card, sends the message and reads their answer
- Every agent has their own port, they have to be run in a terminal

*Problems*:
- A2A client waited for only a few seconds.
- Even after a timeout, the agent still finished its turn and actions. The MCP server must refuse actions outside the current phase.
- Sometimes the model's final answer was empty, the fix was just to set a text in this case -> "(no text answer)".


5) Game Context (rules, scalable on number of player) / Framework
*Done*:
- Public chat on the MCP server. say(message) and read_chat() (tools) write in logs/chat.jsonl and printed in the MCP server terminal.
- The model cannot fake its name that comes form the config.yaml (at least not directly).
- Generic system prompt in Agent (should be valid for many game), who the agent is, The Game Master rules and phases, acting only through tools, text answres go to the Game Master only.
- test version of the games rules sent by the Master at the start of the game.
- Discussion phase in turns (turns + rotation) for a fixed time. Probably other phases will use the fct broadcast_to_agents.

*Problems*:
- Agents answered the Game Master in text instead of posting wih say, fix by : system promt, clearer say docstring. Forcing them to answer "OK" to the Game Master, a reminder added to each message.
- An agent posted several messages in one turn, fixed by the order in discussion.
- Agents copied the chat format with "player_name : message". The fix was to mark the caller's messages with "(you)".


Docs used :

https://github.com/a2aproject/a2a-python

https://github.com/a2aproject/a2a-samples

https://docs.python.org/3/library/logging.html



## TO TEST
- models : how 2B, how 2B with some 4B 
how to compose the memory 

- memory:
->cross-round with isolated games (doesnt remmeber wehat happen)
->cross-games with memory of the games
-> find some ways to keep good info 

- communication is:
-> peer 2 peer + chat
-> chat

have some interface to show all of these (after all the backend)
avidio, adem

on a seperate page -> stats

no matter the interface (Web, QT, ...)


In this file -> everything that has bveen done + precise


