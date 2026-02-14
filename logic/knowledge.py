import os
import json
import time

APP_NAME = "Kitty"

def get_appdata_dir():
    base = os.getenv("APPDATA")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path

FILE = os.path.join(get_appdata_dir(), "knowledge.json")

def _load():
    if not os.path.exists(FILE):
        return {"entries": []}

    with open(FILE, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {"entries": []}

def _save(data):
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def save(text):
    if not text:
        return "Nothing to save"

    data = _load()
    data["entries"].append({
        "text": text,
        "time": time.strftime("%Y-%m-%d %H:%M")
    })
    _save(data)
    return "📚 Knowledge saved"

def search(term):
    data = _load()
    matches = [
        e["text"] for e in data["entries"]
        if term.lower() in e["text"].lower()
    ]

    if not matches:
        return "No matching knowledge found"

    return "\n".join(f"• {m}" for m in matches)
