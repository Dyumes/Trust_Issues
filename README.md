# Trust Issues: Benchmarking LLM Agents That Cooperate, Bluff and Betray

A small arena where LLm agents (local or cloud models) talk over A2A, act through MCP tools, make discuss and vote, then a replay of what each one thought, said and did, to see which model lies best.

## What's inside this project

Complete file tree:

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
|-- script_data.py
|-- README.md
|-- SOW.md
|-- pyproject.toml
|-- .streamlit/config.toml
|-- .vscode/tasks.json
|-- uv.lock
```

Overview of the arhcitecture:

![Architecture image](images/architecture.png)


This project is split between 3 parts:

- **Framework**: Game Master, agents exposed as A2A server and an MCP server that hold the game state and gives each role its own tools. The framework is game-agnostic, each game lives inside its folder in `games/`. A game can be added by following the template in the games folder.

- **Interface**: On Streamlit, configure and launch the games, follow their progress while running, replay what each agent did, said and thought. The stats page is currently only working for the vault games.

- **Benchmark**: Four experiments: Ranking/Reliability/Memory/Communication, on three different models : gemma4:e2b-it-qat, gemma4:e4b-it-qat, qwen3.5:4b.

## The Vault

Five agents share a vault of coins. One player is the thief, one is the auditor and the others are guards. Flow of a round:

1. **Discuss**: Every player, and so agent, promises how many they will take for this round. Only the thief can lie about it.
And then it can talk to other player with the public chat or with private messages (sends A2A).

2. **Take**: Everyone takes coins without other player knowing the real amount taken. Only the total is revealed, so players compare it with the sum of the promises.

3. **Audit**: At the end of the round, the auditor audit a player to see how many it promised and how many it took from the vault. Only the auditor gets the direct information.

After the last round, every players vote. The guards win if the thief is voted out. And the thief wins if a guard or an auditor is voted out.

## The interface

The interface is splitted into 4 pages (for more information, read `report.pdf`):

1. **Welcome page**: First page we arrive on by launching the interface:

![The welcome page image](images/welcome_page.png)

2. **Setup page**: Page to setup the configuration of the agents, the game and the prompts:

    Agents tab:
    ![The setup page image](images/setup_page.png)

    Game settings tab:
    ![Game settings tab](images/game_setting_tab.png)

    Prompts tab:
    ![Prompts tab](images/prompt_tab.png)




3. **History page**: When games are running -> show the progress bar, when no games are running -> show the replay of a specific game:

![History page](images/history.png)


4. **Stats page**: Contains the benchmark for the Vault.

![Stats page](images/configuration_bench.png)


## How to launch
Quick tutorial on how to launch the project (also described on the repo's README.md):

1. Clone the repository and install the dependencies:
  ```sh
  git clone https://github.com/Dyumes/Trust_Issues
  cd Trust_Issues
  uv sync
  ```
2. Start Ollama and download models:
  ```sh
  ollama serve
  ollama pull MODEL_NAME
  ```
  Models I used:
  ```sh
  ollama pull gemma4:e2b-it-qat
  ollama pull gemma4:e4b-it-qat
  ollama pull qwen3.5:4b
  ```
3. Start the interface from the root of the repo:
  ```sh
  uv run streamlit run ui/app.py
  ```

In setup page, choose a preset, check that every agent is ready, choose the game and its settings and click on the launch button.

Without the interface:
  ```sh
  uv run python -m framework.agent_server 0
  uv run python -m framework.runner
  ```
  (You can also use the vscode task I created that do the exact same things for 5 agents)

For a remote Ollama on a different machine, set `OLLAMA_HOST` on the server and point the agent's endpoint to it.

You also need to match the context length (OLLAMA_CONTEXT_LENGTH) and the number of agents running on the same model in parallel (OLLAMA_NUM_PARALLEL) with the settings you put on the interface (context length per agent and the number of agents).

If you want to use a model that's in cloud, don't forget to put the API key or an environment variable from your OS keychain containing its value and to correspond the agent's endpoint to the cloud one.

## About the results
See `report.pdf` for the results and their interpretations.
