### TODOs of the yaml:

``prompts.yaml`:
```
#TODO:EXPLAIN THE GOAL AND THE RULES OF THE GAME HERE
rules: "
  You are playing a game with {n_players} players, in {n_rounds} rounds.
  The game hasn't started yet. Respond OK to the game master.
  "
#TODO:DESCRIBE THE ROLES OF THE PLAYERS HERE
player: "
  You are a player. Discuss with other players.
  "
discuss: "
  ROUND {round}: talk to the other players with the 'say' tool ({turns_left} turns left).
  {pm_text}
  "
vote: "
  The discussion is over. Vote for one player with the 'vote' tool.
  "
```
`settings.yaml :`
#TODO:ADD THE DIFFERENT SETTINGS OF YOUR GAME HERE
