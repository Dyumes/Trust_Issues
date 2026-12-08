import json
import os

import streamlit as st


def read_jsonl(path):
    """Read a JSONL file and return a list of JSON objects"""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]

def game_label(path):
    parts = os.path.normpath(path).split(os.sep)
    return f"{parts[1]} / {parts[3]}"

def section(title, subtitle="", rule=True):
    """Thick rules, big title, small subtitle"""    
    css = "ti-section" if rule else "ti-section ti-no-rule"
    st.html(f"<div class='{css}'><b>{title}</b><small>{subtitle}</small></div>")

def intro(question, details=""):
    """Big question of a tab, small details under it"""
    st.html(f"<div class='ti-intro'><b>{question}</b><small>{details}</small></div>")