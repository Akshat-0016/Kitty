import json
import os, sys

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

file = resource_path("data/notes.json")

def ensure_notes_file():
    if not os.path.exists(file):
        os.makedirs(os.path.dirname(file), exist_ok=True)
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"notes": []}, f, indent=2)

def add_notes(note):
    with open(file, "r+") as f:
        data = json.load(f)
        data["notes"].append(note)
        f.seek(0)
        json.dump(data, f, indent=2)
        f.truncate()

def search_notes(term):
    with open(file, "r", encoding="utf-8") as f:
        data = json.load(f)
    matches = [n for n in data["notes"] if term.lower() in n.lower()]
    return "\n".join(matches) if matches else "No matches"

def search_by_tag(tag):
    with open(file) as f:
        data = json.load(f)
    return "\n".join(
        n["text"] for n in data["notes"]
        if tag in n.get("tags", [])
    )
