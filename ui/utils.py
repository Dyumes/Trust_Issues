import html
import json
import os

import psutil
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

#KILL ALL THE PTROCESS (AGENTS + RUNNER)
def stop_all():
    killed = 0
    for proc in st.session_state.get("procs", []):
        try:
            parent = psutil.Process(proc.pid)
            for child in parent.children(recursive=True):
                child.kill()
                killed += 1
            parent.kill()
            killed += 1
        except psutil.NoSuchProcess:#IF ALREADY DEAD FOR X REASONS
            pass
    st.session_state.procs = []

    ports = [st.session_state.config["settings"]["mcp_port"]]

    config = st.session_state.get("config") #IF THE CONFIG IS NOT LOADED, WE STILL TRY TO KILL THE PORTS OF THE AGENTS
    if config:
        ports = [config["settings"]["mcp_port"]]
        #ADD THE PORTS OF AGENTS
        for agent in st.session_state.config["agents"]:
            ports.append(agent["port"])
        for conn in psutil.net_connections(kind="inet"):
            if conn.laddr and conn.laddr.port in ports and conn.status == psutil.CONN_LISTEN and conn.pid:
                try:
                    psutil.Process(conn.pid).kill()
                    killed += 1
                except psutil.NoSuchProcess:
                    pass

    #TELL THE HISTORY PAGE THE RUN IS OVER
    if os.path.exists("run_status.json"):
        with open("run_status.json") as f:
            status = json.load(f)
        if status.get("state") == "running":
            status["state"] = "stopped"
            with open("run_status.json", "w") as f:
                json.dump(status, f)

    if killed:
        st.toast(f"Stopped {killed} processes")
    else:
        st.toast("Nothing was running")

