import json
import os


def read_jsonl(path):
    """Read a JSONL file and return a list of JSON objects"""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]

def game_label(path):
    parts = os.path.normpath(path).split(os.sep)
    return f"{parts[1]} / {parts[3]}"