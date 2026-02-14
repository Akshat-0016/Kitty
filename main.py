from winotify import Notification, audio
import tkinter as tk
from PIL import Image, ImageTk
import time
from logic.system import cpu_usage, ram_usage
from logic.commands import handler
import json
import threading
import datetime
import pystray
from pystray import MenuItem as item
import os
import sys

# ------------------ EXE ------------------
def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


# ------------------ STATE ------------------
# This is for initialisation of basic stuff
mode = "compact"
kitty_state = "idle"
theme = "dark"
last_activity = time.time()
APP_ID = "KittyNotiyf"
calendar_file = resource_path("data/calendar.json")
focus_sessions = 0
pdf_count = 0


COMPACT_SIZE = (64, 64)
EXPANDED_SIZE = (280, 160)

THEMES = {
    "dark": {
        "bg": "#0d1117",          # GitHub dark
        "fg": "#c9d1d9",
        "accent": "#58a6ff",     # soft blue (links / output)
        "success": "#3fb950",    # green
        "warn": "#d29922",       # amber
        "error": "#f85149",      # red
        "entry_bg": "#161b22",
        "entry_fg": "#e6edf3",
        "border": "#30363d",
        "shadow": "#000000"
    },
    "light": {
        "bg": "#f6f8fa",
        "fg": "#24292f",
        "accent": "#0969da",
        "success": "#1a7f37",
        "warn": "#9a6700",
        "error": "#cf222e",
        "entry_bg": "#ffffff",
        "entry_fg": "#24292f",
        "border": "#d0d7de",
        "shadow": "#ffffff"
    }
}

SUGGESTIONS = {
    "c": "calc",
    "p": "open pdf",
    "t": "theme",
    "n": "note",
    "r": "remind",
    "cale":"calender func"
}

session = {
    "last_cmd": None,
    "last_pdf": None,
    "last_result": None
}

history = []
hist_index = -1

active_reminders = []

log_file = resource_path("data/daily_log.json")
#app_state = resource_path("data/app_state.json")
note_file = resource_path("data/notes.json")

focus_start = None
focused_seconds = 0
idle_threshold = 120  # seconds

# ------------------ ROOT ------------------
root = tk.Tk() # this is the way to make the base window in tkinter
root.overrideredirect(True) 
root.attributes("-topmost", True)
root.configure(bg="black")
root.wm_attributes("-transparentcolor", "black") # window is transparent

scr_w = root.winfo_screenwidth()
scr_h = root.winfo_screenheight()

x = scr_w - COMPACT_SIZE[0] - 20
y = scr_h - COMPACT_SIZE[1] - 60
root.geometry(f"{COMPACT_SIZE[0]}x{COMPACT_SIZE[1]}+{x}+{y}")
root.bind("<Escape>", lambda e: safe_shutdown())


# ------------------ IMAGES ------------------
IMAGES = {
    "compact": {
        "idle": ImageTk.PhotoImage(Image.open(resource_path("assets/kitty_idle_icon.png"))),
        "alert": ImageTk.PhotoImage(Image.open(resource_path("assets/kitty_alert_icon.png"))),
        "sleep": ImageTk.PhotoImage(Image.open(resource_path("assets/kitty_sleep_icon.png"))),
    },
    "expanded": {
        "idle": ImageTk.PhotoImage(Image.open(resource_path("assets/kitty_idle_icon.png"))),
        "alert": ImageTk.PhotoImage(Image.open(resource_path("assets/kitty_alert_icon.png"))),
        "sleep": ImageTk.PhotoImage(Image.open(resource_path("assets/kitty_sleep_icon.png"))),
    }
} # images used as icon planned to use different images but didnt find alternatives adn stuck with the base

# ------------------ KITTY (ALWAYS VISIBLE) ------------------
kitty = tk.Label(root, bg="black", cursor="hand2") # the overlay on the base tk window
kitty.place(x=0, y=0)

def update_kitty():
    img = IMAGES[mode][kitty_state]
    kitty.config(image=img) # sets the bg in the window
    kitty.image = img

def set_kitty_state(state):
    global kitty_state
    kitty_state = state # state updation 
    update_kitty()
    if state == "alert":
        kitty.configure(bg=THEMES[theme]["accent"])
        root.after(300, lambda: kitty.configure(bg=THEMES[theme]["bg"]))

update_kitty()

# ------------------ COLLAPSE ------------------
def auto_collapse():
    global mode
    if mode == "expanded":
        toggle_mode()

    if hasattr(root, "_collapse_job"):
        del root._collapse_job


def schedule_auto_collapse():
    if hasattr(root, "_collapse_job"):
        try:
            root.after_cancel(root._collapse_job)
        except Exception:
            pass

    root._collapse_job = root.after(10000, auto_collapse)

# ------------------ EXPANDED FRAME ------------------
# not compact mode settings
expanded_frame = tk.Frame(
    root,
    bg="black",
    width=EXPANDED_SIZE[0],
    height=EXPANDED_SIZE[1]
)
expanded_frame.place_forget()
expanded_frame.propagate(False)

# ------------------ TIME ------------------
# time display
time_label = tk.Label(
    expanded_frame, font=("Segoe UI", 10),
    fg="white",
    bg="black",
    anchor="w",
    width=18
)
time_label.place(x=90, y=5)

def update_time():
    time_label.config(text=f"Time: {time.strftime('%H:%M:%S')}")
    expanded_frame.after(1000, update_time)

update_time()

# ------------------ STATS ------------------
# stats display
stats_label = tk.Label(
    expanded_frame, font=("Segoe UI", 10),
    fg="white", bg="black", anchor="w", width=18
)
stats_label.place(x=90, y=25)

def update_stats():
    stats_label.config(text=f"CPU: {cpu_usage()}%\nRAM: {ram_usage()} GB")
    expanded_frame.after(2000, update_stats)

update_stats()

# ------------------ REMINDERS ------------------
# changes the state to alert and pushes a notification
def trigger_reminder(message):
    set_output(text=f"⏰ {message}")
    set_kitty_state("alert")
    toast = Notification(
        app_id=APP_ID,
        title="🐱 Kitty Reminder",
        msg=message,
        duration="short"
    )

    toast.set_audio(audio.Default, loop=False)
    toast.show()

# makes the recor of a reminder to give
def schedule_reminder(delay_seconds, message):
    def run():
        time.sleep(delay_seconds)
        root.after(0, lambda: trigger_reminder(message))

    threading.Thread(target=run, daemon=True).start()

# ------------------ COMMAND ------------------
command_entry = tk.Entry(
    expanded_frame, width=18,
    bg="black", fg="white", insertbackground="white"
)
command_entry.place(x=90, y=65)

output_container = tk.Frame(
    expanded_frame,
    bg=THEMES[theme]["bg"],
    highlightthickness=1,
    highlightbackground="#333333",   # subtle border
    padx=6,
    pady=6
)
output_container.place(x=25, y=85, width=220, height=65)

output_frame = tk.Frame(output_container, bg=THEMES[theme]["bg"])
output_frame.pack(fill="both", expand=True)


output_box = tk.Text(
    output_frame,
    height=3,
    width=30,
    wrap="word",
    font=("Segoe UI", 9),
    fg="cyan",
    bg="black",
    relief="flat"
)
output_box.pack(side="left", fill="both", expand=True)
output_box.config(state="disabled")

scrollbar = tk.Scrollbar(
    output_frame,
    command=output_box.yview,
    width=8,
    relief="flat"
)
scrollbar.pack(side="right", fill="y", padx=(4, 0))

output_box.config(yscrollcommand=scrollbar.set)

scrollbar.configure(
    troughcolor=THEMES[theme]["bg"],
    bg=THEMES[theme]["accent"],
    activebackground=THEMES[theme]["accent"]
)


def out_ok(msg):
    set_output(f"✅ {msg}")

def out_info(msg):
    set_output(f"ℹ️ {msg}")

def out_warn(msg):
    set_output(f"⚠️ {msg}")

def out_error(msg):
    set_output(f"❌ {msg}")

def set_output(text, level="accent"):
    t = THEMES[theme]

    color = {
        "accent": t["accent"],
        "success": t["success"],
        "warn": t["warn"],
        "error": t["error"]
    }.get(level, t["accent"])

    output_box.config(state="normal")
    output_box.delete("1.0", tk.END)
    output_box.insert(tk.END, text)
    output_box.config(fg=color, state="disabled")

    schedule_auto_collapse()


def on_output_click(event):
    index = output_box.index(f"@{event.x},{event.y}")
    line = int(index.split(".")[0]) - 1

    events = load_calendar()
    if 0 <= line < len(events):
        del events[line]
        save_calendar(events)
        set_output("🗑️ Event removed")

output_box.bind("<Button-1>", on_output_click)


def run_cmd(event):
    global theme, history, hist_index, last_activity

    cmd = command_entry.get().strip()
    if not cmd:
        return

    if cmd == "theme":
        theme = "light" if theme == "dark" else "dark"
        apply_theme()
        command_entry.delete(0, tk.END)
        mark_activity()
        return

    res = handler(cmd, {"time": time.strftime("%H:%M:%S")})
    history.append(cmd)
    hist_index = len(history)

    set_output(text=res)
    command_entry.delete(0, tk.END)

    last_activity = time.time()
    root.after(700, lambda: set_kitty_state("idle"))

    mark_activity()

    if isinstance(res, dict):
        rtype = res.get("type")

        match rtype:

            case "reminder":
                schedule_reminder(res["delay"], res["message"])
                out_ok("Reminder scheduled")
                mark_activity()

            case "error":
                out_error(res.get("msg", "Unknown error"))

            case "calendar_add":
                events = load_calendar()
                events.append({
                    "date": res["date"],
                    "time": res["time"],
                    "title": res["title"],
                    "notified": False
                })

                save_calendar(events)
                out_ok("Event added to calendar")
                mark_activity()

            case "calendar_list":
                events = load_calendar()
                if not events:
                    set_output(text="No events")
                    return

                today = datetime.date.today().isoformat()
                lines = []

                for i, e in enumerate(events):
                    prefix = "👉 " if e["date"] == today else ""
                    lines.append(
                        f"{prefix}{i+1}. {e['date']} {e['time']} — {e['title']}"
                    )

                set_output("\n".join(lines))
                return

            case "calendar_clear":
                save_calendar([])
                out_warn("Calendar cleared")

            case "pdf_opened":
                pdf_count += 1
                out_ok("PDF opened in browser")

            case "text":
                out_info(res.get("text", ""))

            case _:
                out_warn(f"Unhandled response type: {rtype}")

        return

    set_output(text=res)
    session["last_cmd"] = cmd
    session["last_result"] = res


command_entry.bind("<Return>", run_cmd)

# ------------------ HINT ------------------
hint_label = tk.Label(
    expanded_frame,
    font=("Segoe UI", 8),
    fg="gray",
    bg=THEMES[theme]["bg"],
    anchor="w"
)
hint_label.place(x=90, y=125)

# ------------------ ACTIVITY ------------------
def mark_activity():
    global last_activity, focus_start, focus_sessions
    now = time.time()
    last_activity = now
    if focus_start is None:
        focus_start = now
        focus_sessions += 1

# ------------------ HISTORY ------------------
def history_up(event):
    global hist_index
    if hist_index > 0:
        hist_index -= 1
        command_entry.delete(0, tk.END)
        command_entry.insert(0, history[hist_index])
        mark_activity()

def history_down(event):
    global hist_index
    if hist_index < len(history) - 1:
        hist_index += 1
        command_entry.delete(0, tk.END)
        command_entry.insert(0, history[hist_index])
        mark_activity()
    else:
        hist_index = len(history)
        command_entry.delete(0, tk.END)

command_entry.bind("<Up>", history_up)
command_entry.bind("<Down>", history_down)

# ------------------ THEME ------------------
def apply_theme():
    t = THEMES[theme]

    root.configure(bg=t["bg"])
    expanded_frame.configure(bg=t["bg"])
    root.wm_attributes("-transparentcolor", t["bg"] if mode == "compact" else "")

    for w in (time_label, stats_label, hint_label):
        w.configure(bg=t["bg"], fg=t["fg"])

    command_entry.configure(
        bg=t["entry_bg"],
        fg=t["entry_fg"],
        insertbackground=t["entry_fg"],
        relief="flat",
        highlightthickness=1,
        highlightbackground=t["border"],
        highlightcolor=t["accent"],
        bd=0
    )

    output_frame.configure(bg=t["bg"])
    output_box.configure(
        bg=t["bg"],
        fg=t["accent"],
        insertbackground=t["accent"],
        highlightthickness=1,
        highlightbackground=t["border"]
    )
    scrollbar.configure(
        bg=t["bg"],
        troughcolor=t["bg"],
        activebackground=t["accent"]
    )


    kitty.configure(bg=t["bg"])


apply_theme()

# ------------------ STATUS ------------------
def update_stats():
    global last_activity

    cpu = cpu_usage()
    ram = ram_usage()

    stats_label.config(text=f"CPU: {cpu}%\nRAM: {ram} GB")

    if cpu > 80:
        set_kitty_state("alert")  # alert pose
    elif time.time() - last_activity > 20:
        set_kitty_state("sleep")  # sleep-ish
    else:
        set_kitty_state("idle")

    if focused_seconds > 1800:
        set_kitty_state("alert")  # tired / overworking


    expanded_frame.after(2000, update_stats)

# ------------------ DRAG ------------------
def start_drag(event):
    root.dragging = False
    root.x_offset = event.x_root - root.winfo_x()
    root.y_offset = event.y_root - root.winfo_y()
    mark_activity()

def drag_motion(event):
    root.dragging = True
    nx = event.x_root - root.x_offset
    ny = event.y_root - root.y_offset
    root.geometry(f"+{nx}+{ny}")

kitty.bind("<Button-1>", start_drag)
kitty.bind("<B1-Motion>", drag_motion)

# ------------------ SUGGESTION ------------------
def update_hint(event):
    text = command_entry.get().strip().lower()
    hint_label.config(text=SUGGESTIONS.get(text[:1], ""))

command_entry.bind("<KeyRelease>", update_hint)

# ------------------ CALENDER ------------------
def render_calendar(events):
    if not events:
        out_info("No upcoming events")
        return

    today = datetime.date.today().isoformat()
    now = datetime.datetime.now()

    lines = []
    for i, e in enumerate(events):
        try:
            dt = datetime.datetime.strptime(
                f"{e['date']} {e['time']}",
                "%Y-%m-%d %H:%M"
            )
        except:
            prefix = "❓"
        else:
            if dt.date().isoformat() == today:
                prefix = "👉"
            elif dt > now:
                prefix = "⏳"
            else:
                prefix = "🕒"

        lines.append(
            f"{prefix} {i+1}. {e['date']} {e['time']} — {e['title']}"
        )

    set_output("\n".join(lines))

def parse_event_datetime(event):
    try:
        return datetime.datetime.strptime(
            f"{event['date']} {event['time']}",
            "%Y-%m-%d %H:%M"
        )
    except Exception:
        return None


def get_calendar_count():
    events = load_calendar()
    today = datetime.date.today().isoformat()
    return sum(1 for e in events if e.get("date") == today)

def load_calendar():
    if not os.path.exists(calendar_file):
        return []
    with open(calendar_file, "r") as f:
        return json.load(f)

def save_calendar(events):
    with open(calendar_file, "w") as f:
        json.dump(events, f, indent=2)

def calendar_watcher():
    now = datetime.datetime.now()
    events = load_calendar()
    changed = False

    for event in events:
        if event.get("notified"):
            continue

        event_dt = parse_event_datetime(event)
        if not event_dt:
            continue

        # fire when time is reached (with 60s tolerance)
        if 0 <= (event_dt - now).total_seconds() <= 60:
            trigger_reminder(f"📅 {event['title']}")
            event["notified"] = True
            changed = True

    if changed:
        save_calendar(events)

    root.after(30_000, calendar_watcher)  # check every 30s

calendar_watcher()


# ------------------ TOGGLE MODE ------------------
def animate_resize(start_w, start_h, end_w, end_h, steps=10):
    dx = (end_w - start_w) / steps
    dy = (end_h - start_h) / steps

    x = root.winfo_x()
    y = root.winfo_y()

    def step(i=0):
        if i > steps:
            return
        w = int(start_w + dx * i)
        h = int(start_h + dy * i)
        root.geometry(f"{w}x{h}+{x}+{y}")
        root.after(15, lambda: step(i + 1))

    step()


def toggle_mode(event=None):
    global mode

    if getattr(root, "dragging", False):
        root.dragging = False
        return

    x = root.winfo_x()
    y = root.winfo_y()

    if mode == "compact":
        # prepare expanded view
        expanded_frame.place(x=0, y=0)
        expanded_frame.lift()
        kitty.lift()

        root.wm_attributes("-transparentcolor", "")
        animate_resize(
            COMPACT_SIZE[0], COMPACT_SIZE[1],
            EXPANDED_SIZE[0], EXPANDED_SIZE[1]
        )

        mode = "expanded"
        command_entry.focus_set()
        mark_activity()

    else:
        animate_resize(
            EXPANDED_SIZE[0], EXPANDED_SIZE[1],
            COMPACT_SIZE[0], COMPACT_SIZE[1]
        )

        # delay hiding frame until animation ends
        root.after(200, expanded_frame.place_forget)
        root.wm_attributes("-transparentcolor", THEMES[theme]["bg"])
        mode = "compact"
kitty.bind("<ButtonRelease-1>", toggle_mode)

def track_focus():
    global focused_seconds, focus_start

    now = time.time()
    if now - last_activity < idle_threshold:
        if focus_start:
            focused_seconds += 1
    else:
        focus_start = None 

    root.after(1000, track_focus)


track_focus()

def load_notes():
    if not os.path.exists(note_file):
        return []
    with open(note_file) as f:
        return json.load(f)

def save_note(text):
    notes = load_notes()
    notes.append({
        "time": time.strftime("%H:%M"),
        "text": text
    })
    with open(note_file, "w") as f:
        json.dump(notes, f, indent=2)

def write_daily_log():
    today = datetime.date.today().isoformat()

    entry = {
        "date": today,
        "focus": {
            "minutes": focused_seconds // 60,
            "sessions": focus_sessions
        },
        "usage": {
            "commands": len(history),
            "notes": len(load_notes()),
            "calendar_events": len(load_calendar()),
            "pdf_opens": pdf_count
        },
        "state": {
            "theme": theme,
            "final_mode": mode
        }
    }

    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    try:
        with open(log_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                data = []
    except:
        data = []

    data.append(entry)

    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)



def tray_quit(icon, item):
    safe_shutdown()


def tray_toggle(icon, item):
    root.after(0, toggle_mode)

tray_image = Image.open(resource_path("assets/kitty_idle_icon.png"))

tray = pystray.Icon(
    "Kitty",
    tray_image,
    menu=pystray.Menu(
        item("Toggle", tray_toggle),
        item("Quit", tray_quit)
    )
)

def safe_shutdown():
    try:
        write_daily_log()
    except Exception as e:
        print("Log save failed:", e)
    finally:
        try:
            tray.stop()
        except:
            pass
        root.destroy()
root.protocol("WM_DELETE_WINDOW", safe_shutdown)

threading.Thread(target=tray.run, daemon=True).start()
calendar_watcher()


# ------------------ START ------------------
root.mainloop()
