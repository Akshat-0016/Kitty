import os
import webbrowser
import threading
import time
from winotify import Notification
import re, datetime
from logic.notes import add_notes
from logic.knowledge import save, search

# ---------------- SESSION ----------------
session = {
    "last_cmd": None,
    "last_result": None,
    "last_pdf": None
}

# ---------------- NLP-LITE ----------------
def normalize_command(cmd: str):
    c = cmd.lower().strip()

    # tomorrow / today
    if "tomorrow" in c:
        date = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        c = c.replace("tomorrow", date)

    if "today" in c:
        date = datetime.date.today().isoformat()
        c = c.replace("today", date)

    # "at 5" → "17:00"
    m = re.search(r"at (\d{1,2})", c)
    if m:
        hour = int(m.group(1))
        c = c.replace(m.group(0), f"{hour:02d}:00")

    # shorthand calendar
    if c.startswith("add "):
        c = c.replace("add ", "calendar add ", 1)

    return c


# ---------------- HELPERS ----------------
def open_pdf(path):
    webbrowser.open(f"file:///{os.path.abspath(path)}")

def reminder_worker(delay, text):
    time.sleep(delay)
    Notification(
        app_id="Kitty",
        title="⏰ Reminder",
        msg=text,
        duration="short"
    ).show()

def parse_reminder(cmd):
    # remind in 10m drink water
    parts = cmd.split()
    if len(parts) < 4 or parts[0] != "remind" or parts[1] != "in":
        return None

    raw = parts[2]
    message = " ".join(parts[3:])

    unit = raw[-1].lower()
    value = raw[:-1]

    if not value.isdigit():
        return None

    multiplier = {"s": 1, "m": 60, "h": 3600}.get(unit)
    if not multiplier:
        return None

    return int(value) * multiplier, message

# ---------------- HANDLER ----------------
def handler(cmd, context):
    cmd = normalize_command(cmd)
    cmd = cmd.strip()
    lower = cmd.lower()

    if not cmd:
        return {"type": "text", "text": ""}

    session["last_cmd"] = cmd

    # ---------- HELP ----------
    if lower == "help":
        return {
            "type": "text",
            "text": (
                "Commands:\n"
                "calc <expr>\n"
                "time\n"
                "note <text>\n"
                "pdf <path>\n"
                "remind in 10m <msg>\n"
                "calendar list\n"
                "calendar add YYYY-MM-DD HH:MM Title\n"
                "calendar clear"
            )
        }

    # ---------- TIME ----------
    if lower == "time":
        return {"type": "text", "text": context["time"]}

    # ---------- CALC ----------
    if lower.startswith("calc"):
        try:
            result = str(eval(cmd[4:].strip()))
            return {"type": "text", "text": result}
        except:
            return {"type": "error", "msg": "Invalid expression"}

    # ---------- NOTES ----------
    if lower.startswith("note"):
        add_notes(cmd[4:].strip())
        return {"type": "text", "text": "📝 Note saved"}

    # ---------- PDF ----------
    if lower.startswith("open pdf"):
        path = cmd[9:].strip()
        if not os.path.exists(path):
            return {"type": "error", "msg": "PDF not found"}

        session["last_pdf"] = os.path.abspath(path)
        open_pdf(path)

        return {"type": "pdf_opened", "path": path}


    # ---------- KNOWLEDGE ----------
    if lower.startswith("save knowledge"):
        save(cmd[14:].strip())
        return {"type": "text", "text": "📚 Knowledge saved"}

    if lower.startswith("search knowledge"):
        result = search(cmd[16:].strip())
        return {"type": "text", "text": result}

    # ---------- REMINDER ----------
    if lower.startswith("remind in"):
        parsed = parse_reminder(lower)
        if not parsed:
            return {"type": "error", "msg": "Use: remind in 10m message"}

        delay, message = parsed
        threading.Thread(
            target=reminder_worker,
            args=(delay, message),
            daemon=True
        ).start()

        return {"type": "reminder", "delay": delay, "message": message}

    # ---------- CALENDAR ----------
    if lower.startswith("calendar list") or lower.startswith("cal list"):
        return {"type": "calendar_list"}

    if lower.startswith("calendar clear") or lower.startswith("cal clr"):
        return {"type": "calendar_clear"}

    if lower.startswith("calendar add") or lower.startswith("cal add"):
        parts = cmd.split()
        if len(parts) < 5:
            return {
                "type": "error",
                "msg": "Usage: calendar add YYYY-MM-DD HH:MM Title"
            }

        return {
            "type": "calendar_add",
            "date": parts[2],
            "time": parts[3],
            "title": " ".join(parts[4:])
        }

    # ---------- FALLBACK ----------
    return {"type": "error", "msg": "Unknown command"}
