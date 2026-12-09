import html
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

def section(title, subtitle="", rule=True, info=None):
    """Thick rules, big title, small subtitle"""    
    css = "ti-section" if rule else "ti-section ti-no-rule"
    icon = ""
    if info:
        icon = f"<span class='ti-info' title='{html.escape(info, quote=True)}'>ⓘ</span>"
    st.html(f"<div class='{css}'><b>{title}</b>{icon}<small>{subtitle}</small></div>")

def intro(question, details=""):
    """Big question of a tab, small details under it"""
    st.html(f"<div class='ti-intro'><b>{question}</b><small>{details}</small></div>")
