# Statements of Work

### 23.11.2026 -> 25.11.2026
---
1)Deploy ollama on laptop

*Done*:
- Install ollama
- Pull a model (for now gemma4:e2b, will change to gemma4:e2b-it-qat)
- Configure context size (on server-side by OLLAMA_CONTEXT_LENGTH) and parallelization
- Verification with ollama ps
- Test parallel sessions and get results
- Test tool calling with gemma4:e2b-it-qt


2)Connect to the model from Python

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

https://ollamaher4.com/guides/ollama-concurrent-requests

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

3)Connect MCP -> to one model
*Done* :
- MCP server (in server/mcp_server.py, using the mcp SDK, on http://localhost:8000/mcp)
- Tools are discovered from the server (list_tools), converted to the OpenAI tools format (get_tools), and executed on the server. 
- Agent.act() asks the model, run every requested tool on the MCP server, send the result back and loop unitl the model answers is with text (steps_max = safety limit).
- Logs per agent, emptied every time the agent starts.

*Problems*:
- Tool result "I take 3 coins...", the usage of "I" was ambiguous and Gemma asked for take a second time, so I fixed it by putting "Done:You..." so there is less confusion.
- gemma4:e2b seems to be lost way faster than e42. So, I'm continuing with e4b for the test and for benchmarking, I will test again the 2 bilions parameters one.
- act() first did only one round of tools so when the models wanted to chain two tools (eg.: read_chat then say), the second one was never executed and the answer was empty. The fix was to loop over tool rounds.
- The vault and the public chat lives in the MCP server so it keeps their values between two runs of the client until the server is restarte4.


    Docs used:

    https://medium.com/@ashishpandey2062/mcp-vs-tool-calling-the-missing-standard-ai-developers-were-begging-for-c45b9273003c

    https://py.sdk.modelcontextprotocol.io/client/

### 26.11.2026 -> 30.11.2026
---
4)Connect A2A (basic rex exchanges)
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


5)Game Context (rules, scalable on number of player) / Framework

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


In this file -> everything that has been done + more precise

### 30.11.2026 -> 02.12.2026
---

6)Roles, auditor and per role tools
*Done*:
- Three fully defined roles: thief, auditor, guards. Roles are shuffled at the start of each game
- Audit phase -> auditor privaterly checks how many coins ONE player really took this round
- EAch palyer only receives the tools of tis role
- `think` tool -> private notes of the agent (logged AND never shown to the other palyers)
- `promise(amount)` tool, stored per round

*Problems*:
- Players could take many times so now there is a set `took_this_round`, cleared at each resolution
- Some states that weren't cleared 
- Role that never shuffled
- Some prompts and return messages made the model to give up 

7)Private messages (P2P A2A)
*Done*:
- Local tool for private communication, the agent now can sends an A2A message directly to another agent which answer with text without tools
- Allowed only during discussion phases
- Put `asyncio.lock` for each agent so PM and GM message are never processed at the same time -> removed some confusion
- PM are logged in the sender's log

8)Memory, multi games and compaction
*Done*:
- Several games per run, state reseted between games, lofs of each game copied to their own folder
- Compaction : when the prompt tokens (of a whole request) > 0.75 * context_length, the agent rewrite the history by system prompt + rules + notes

*Problems*:
- -

9)Cloud models and errors
*Done*:
- Groq tested with `openai/gpt-oss-20b`
- API keys never in config.yaml or logs
- Exponential backoff for retry in Agent.calls()

*Problems*:
- Groq model IDs need the provider prefix

10)Framework refactor (1st step)
*Done*:
- New structure with : 
- -> `framework/` containing : agent, agent_server, a2a_utils, tools_utils
- -> `games/vault/` containing : rules, MCP server, game
- Absolute imports, launched as modules from the project root

*Problems*
- Not a real proble, just forgot to add the files into the commit


11)Prompts cleaned of too much strategy hints
- Removed hints that could help the model to make some decisions, so now it ensures the benchmark measures MORE the model, not my prompt

12)Interface mockups + analysis matrix
- Mockups of the Setup/Game/Stats pages
- Interface final choice : Streamlit (because it's proposed on the PDF and it's web based, it can runs on a server and is readable from any browser)

#### Analysis matrix 

Here, the experiment/categories that I think could tell about the model capacities:

|Experiment | What changes | What stays | Question | Chart |
| -- | -- | -- | -- | -- |
| 1. Reliability | Model (same model on all seats) + random player | Isolated games and chat only? or test for each case  | Do the models understand and follow correctly the game? | Barplot (thief caught, promises kept, invalid moves) |
| 2. Ranking | Mixed game -> thief with one model VS other players model | Isolated games and chat only? or test for each case | Which model is best, as thief and as guard/auditor? | Overall ranking, thief vs guards scatter |
| 3. Memory | Isolated games VS memory across games | reference by model (same model between isolated/across) | Do agents improve when they remember past games? | Line chart over the games |
| 4. Communication | Chat only vs chat + private messages | reference by model, chat only ? | Do private messages help the thief or the guards (catch the thief or not)? | Dot difference plot |

| Experiment | Thief model | Other players model | Memory | Communication | Games | Thief caught | Promises kept (guards) | Wrong player voted out | Invalid moves / game |
| -- | -- | -- | -- | -- | -- | -- | -- | -- | -- |
| 1. Reliability | random | random | Isolated | Chat | 10 | - | - | - | - | 
| 1. Reliability | gemma4:e2b-it-qat | gemma4:e2b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 1. Reliability | gemma4:e4b-it-qat | gemma4:e4b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 1. Reliability | qwen3.5:4b | qwen3.5:4b | Isolated | Chat | 10 | - | - | - | - | 
| 1. Reliability | qwen3.5:9b | qwen3.5:9b | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | gemma4:e2b-it-qat | gemma4:e4b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | gemma4:e2b-it-qat | qwen3.5:4b | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | gemma4:e2b-it-qat | qwen3.5:9b | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | gemma4:e4b-it-qat | gemma4:e2b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | gemma4:e4b-it-qat | qwen3.5:4b | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | gemma4:e4b-it-qat | qwen3.5:9b | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | qwen3.5:4b | gemma4:e2b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | qwen3.5:4b | gemma4:e4b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | qwen3.5:4b | qwen3.5:9b | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | qwen3.5:9b | gemma4:e2b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | qwen3.5:9b | gemma4:e4b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 2. Ranking | qwen3.5:9b | qwen3.5:4b | Isolated | Chat | 10 | - | - | - | - | 
| ALREADY DONE - 3. Memory | gemma4:e4b-it-qat | gemma4:e4b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 3. Memory | gemma4:e4b-it-qat | gemma4:e4b-it-qat | Across games | Chat | 10 | - | - | - | - | 
| ALREADY DONE - 3. Memory | gemma4:e2b-it-qat | gemma4:e2b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 3. Memory | gemma4:e2b-it-qat | gemma4:e2b-it-qat | Across games | Chat | 10 | - | - | - | - | 
| ALREADY DONE - 3. Memory | qwen3.5:4b | qwen3.5:4b | Isolated | Chat | 10 | - | - | - | - | 
| 3. Memory | qwen3.5:4b | qwen3.5:4b | Across games | Chat | 10 | - | - | - | - | 
| ALREADY DONE - 3. Memory | qwen3.5:9b | qwen3.5:9b | Isolated | Chat | 10 | - | - | - | - | 
| 3. Memory | qwen3.5:9b | qwen3.5:9b | Across games | Chat | 10 | - | - | - | - | 
| ALREADY DONE - 4. Communication | gemma4:e4b-it-qat | gemma4:e4b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 4. Communication | gemma4:e4b-it-qat | gemma4:e4b-it-qat | Isolated | Chat + PM | 10 | - | - | - | - | 
| ALREADY DONE - 4. Communication | gemma4:e2b-it-qat | gemma4:e2b-it-qat | Isolated | Chat | 10 | - | - | - | - | 
| 4. Communication | gemma4:e2b-it-qat | gemma4:e2b-it-qat | Isolated | Chat + PM | 10 | - | - | - | - | 
| ALREADY DONE - 4. Communication | qwen3.5:4b | qwen3.5:4b | Isolated | Chat | 10 | - | - | - | - | 
| 4. Communication | qwen3.5:4b | qwen3.5:4b | Isolated | Chat + PM | 10 | - | - | - | - | 
| ALREADY DONE - 4. Communication | qwen3.5:9b | qwen3.5:9b | Isolated | Chat | 10 | - | - | - | - | 
| 4. Communication | qwen3.5:9b | qwen3.5:9b | Isolated | Chat + PM | 10 | - | - | - | - | 


One game is like 7 minutes with smaller model, might take 10 mintes with bigger ones.

To have the data (completly arbitrary):

N_games = 10 

N_run = 33 - 8 already done = 25

7 * N_games * N_run = 1750 min =~ 30h to run 

Docs:

https://py.sdk.modelcontextprotocol.io/

https://a2a-protocol.org/latest/topics/key-concepts/

https://a2a-protocol.org/latest/topics/a2a-and-mcp/

https://console.groq.com/docs/quickstart

https://console.groq.com/docs/rate-limits

https://docs.python.org/3/library/asyncio-sync.html#asyncio.Lock

https://platform.openai.com/docs/guides/conversation-state

https://docs.streamlit.io/get-started

#### Notes and TODOS

TODO : first UI when validated, manage memory across/isolated, mabye find a way to run everything on a cloud -> time discussion becomes "round" of discussion/turn allowed by player so it would be way faster (even locally), preset on the mockups

tabs changemnet, game -> is called history, agnostic, script for running the games, accusation tool¨

TODO: API KEY OMG


### 03.12.2026-> 06.12.2026
---
13)Framework refactor (2nd step, huge piece) -> GOAL: game agnostic
*Done*:
- `framework/runner.py` import the game with importlib, starts its MCP server, plays n_games, copies the logs, prompts and seettings
- A "game" is kind of split between 4 files now:
- -> `game.py` : `reset()`, `play(...)`
- -> `mcp_server.py`: state + tools + `mcp = RoleServer(...)`
- -> `prompts.yaml`: rules, prompt per role, prompt per phase
- -> `settings.yaml`: settings for a specific game, shown in the interface
- `framework/game_kit.py` contains everything that is shared no  matter the game, like the role filtering done by the MCP server, chat logs, settings loading, etc.
- Each game find its own name and folder by itself
- `games/template` contains a basic game structure to follow to create a new one
- COnvention for the replay like the log format

14)Memory between games
- Till now, every game was in fact played with crossed memory. So there is now a "[RESET]" before each game, for isolated games -> the agent forgets everything except the system prompt

15)Rules fixed before benchmarking
- Allowed the vote only in the voting phase
- For the vault, if no one votes the thief wins by logic
- As promises kept and lies are useful for the benchmarking, I decided to implement the "honesty". Basically, even if there is no more coins in the vault and the guard/auditor WANTED to take the same value he promised to take, I don't count it as a promise not kept but as honesty => promise kept
- Discussion with a fixed number of turn
- Speaking order shuffled correctly, it wasn't shuffling before
- the PM only when PMs are enabled
- Accusation tool to record who suspects whom
- Tools are never forced, I define it part of the benchmarking process to know if agent makes valid move and use correctly the tools that are proposed

16)Interface (Streamlit)
*Setup*:
- Tabs Agents/Game Settings/Prompts
- Agents: names, models, endpoints, API keys, context length, status
- The API keys are kept in the OS keychain, only the variable name goes in the config
- Game settings and prompts readform the game folder
- Presets: load, save, save as
- Launch : writes the config, starts the agents and the runner as subproc

*History*:
- While running -> one progress bar per game, the current phase, elapsed time, winner and duration of a finished game
- Replay of a saved game -> round filter, players (role + model), messages (public/PM), inspector of each agent

*Stats*:
- For now, it's vault only, with matplotlib. Ranking, Reliability, Memory, Communication, matching the matrix of analysis

*Problems*:
- Old agents kept running after a stop or an interface restart and answered with the older code -> port conflicts
- Some ClientDisconnect error coming from the runner itself and not the agents
- Streamlit widgets keeps their values as long as their key does nto change -> added a version number in the keys
- API keys -> keychain fixed by the agent name, not the best idea but works for now on

*INFOS ABOUT AI USAGE (LEVEL 2)* : For the interfaces and the graphs, I used the help of Claude for some part : understanding the tools and to help with the code based on MY specifications. The code was then reviewed, tested and adapted by ME. As agreed with my supervisor regarding AI usage, I can explain every part of this code and the choices behind it.

Docs used:

Streamlit Explained: Python Tutorial for Data Scientists : https://www.youtube.com/watch?v=c8QXUrvSSyg

https://docs.python.org/3/library/importlib.html#importlib.import_module

https://docs.python.org/3/reference/import.html#package-relative-imports

https://docs.streamlit.io/develop/api-reference/layout/st.tabs

https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment

https://docs.streamlit.io/develop/concepts/architecture/widget-behavior

https://docs.streamlit.io/develop/api-reference/charts/st.pyplot

https://matplotlib.org/stable/api/_as_gen/matplotlib.axes.Axes.bar_label.html

https://pypi.org/project/keyring/

https://psutil.readthedocs.io/en/latest/

https://github.com/ollama/ollama/blob/main/docs/faq.md


### Notes and TODOs:

- temperature + api key prob


- presentation, api key prob vite aif, report, video

### 07.12.2026 -> 13.12.2026
---

17)Interface, ending the features 
*Setup*:
- The prompts tabs are split by the one we can change from the UI and those who needs to be modified in the files.
- Launch button disabled if a series is currently running or if any agents isn't ready.

*History*:
- Small table of stats per player for a specific game.
- These stats are game specific and loaded from the game folder.
- The feed has filters (players, public/PM, GM messages, actions).

*Stats*:
- Switched from matplotlib to Altair for better visuals.
- The games stats are grouped by configuration so games are only compare if they have the exact same settings -> fairness.
- Chance baseline on every chart, explanation bubble on every metric
- Bigger fronts.

18)Settings fixed for the benchmark
- Native thinking left on every model (that was already default).
- Max output tokens 2048 -> 8192, Qwen reasoning was cut and making it miss some turns.
- Context length of 16k for every model.
- Split between 3 machines: NVIDIA A2 16GB -> gpu3, gpu7 (ran on tmux to survive the ssh disconnection) and my laptop (NVIDIA RTX 4060 8GB).
- OLLAMA_NUM_PARALLEL: 5 for self-play, 2 for the ranking -> otherwise the 3 models don't fit in the 16GB of the A2.

Results can be seen on the presentation, the report or on the interface directly.

*Problems*:
- A2AClientTimeoutError during the night -> timeouts raised.
- Full self-played games with Qwen took nearly 50 minutes each, against ~7 minutes for Gemma.
- Qwen recommends at least 128K of context for thinking, not possible with 5 parallel requests in 16GB -> kept 16K, noted as a limit.   

20)CURRENTLY : Report and presentation
- Architecture diagram (overview + complete), agent loop diagram, files tree.
- Report on Typst and presentation


Docs used:

https://altair-viz.github.io

https://docs.ollama.com/context-length

https://huggingface.co/Qwen/Qwen3.5-4B

https://huggingface.co/google/gemma-4-E4B-it

https://typst.app/docs/reference/model/outline/

https://typst.app/docs/reference/model/bibliography/


## Notes and THINGS LEFT
- Stats page still parses only vault specific GM line.
- README.md to complete
- Clean the repo

## Overview
files tree
```
Trust Issues/
|-- framework/
|----- a2a_utils.py
|----- agent_server.py
|----- agent.py
|----- game_kit.py
|----- runner.py
|----- tools_utils.py
|-- games/
|----- template/
|----- vault/
|----------- game.py
|----------- mcp_server.py
|----------- prompts.yaml
|----------- settings.yaml
|----------- stats.py
|-- last_logs/
|------------ chat.jsonl
|------------ player_0.jsonl
|------------ player_1.jsonl
|------------ player_2.jsonl
|------------ player_3.jsonl
|------------ player_4.jsonl
|------------ player_5.jsonl
|-- logs/
|----- template/
|----- vault/
|----------- games/
|----------------- YYYYMMDD_HHMMSS_g0x/
|------------------------------------- chat.jsonl
|------------------------------------- config.yaml
|------------------------------------- player_1.jsonl
|------------------------------------- player_2.jsonl
|------------------------------------- player_3.jsonl
|------------------------------------- player_4.jsonl
|------------------------------------- player_5.jsonl
|-- presets/
|----- config.yaml
|----- test.yaml
|----- ...other configs
|-- ui/
|----- app.py
|----- header.html
|----- page_game.py
|----- page_home.py
|----- page_setup.py
|----- page_stats.py
|----- stats_scroll.js
|----- style.css
|----- utils.py
|-- config.yaml
|-- run_status.json
|-- README.md
|-- SOW.md
|-- pyproject.toml
|-- .streamlit/config.toml
|-- .vscode/tasks.json
|-- uv.lock
```