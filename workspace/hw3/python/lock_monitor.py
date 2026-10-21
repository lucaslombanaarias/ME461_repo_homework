"""Lock Monitor for the ME 461 HW3 joystick combination lock.

Reads the status line that hw3_main.c prints every 100 ms over the
LaunchPad's USB serial port and shows it in a window. It only listens.
Nothing is ever sent to the board, and the saved code is never shown.

Run it with one of these:
    py lock_monitor.py              finds the XDS100 serial port by itself
    py lock_monitor.py --port COM6  uses a specific port
    py lock_monitor.py --demo       plays fake data, no board needed

Close Tera Term first, since only one program can have the port open.
Needs pyserial (pip install pyserial).
"""

import argparse
import math
import queue
import re
import threading
import time
import tkinter as tk
from datetime import datetime

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None

BAUD = 115200
DEADBAND = 800        # counts, same as hw3_main.c
UNLOCK_S = 10.0       # UNLOCK_MS in hw3_main.c
ALARM_S = 3.0         # ALARM_MS in hw3_main.c
STALE_S = 1.0         # no line for this long means the board went quiet
STICK_RANGE = 2100    # counts from center to the edge of the joystick drawing

LINE_RE = re.compile(
    r"X:\s*(?P<x>-?\d+)\s+Y:\s*(?P<y>-?\d+).*?"
    r"dx:\s*(?P<dx>-?\d+)\s+dy:\s*(?P<dy>-?\d+)\s+"
    r"state:\s*(?P<state>[A-Z]+)\s+digits:\s*(?P<digits>\d+)\s+"
    r"entered:\s*\d+\s+pb:\s*(?P<pb>\d+)\s+combo:\s*(?P<combo>\d+)")


def parse_line(line):
    """One serial line from the board -> dict, or None if it isn't a status line."""
    m = LINE_RE.search(line)
    if not m:
        return None
    d = m.groupdict()
    out = {k: int(d[k]) for k in ("x", "y", "dx", "dy", "digits", "pb")}
    out["state"] = d["state"]
    out["combo"] = d["combo"]     # only used to notice a code change, never displayed
    return out


# ------------------------------------------------------------------ sources ---

class SerialReader(threading.Thread):
    def __init__(self, port, q):
        super().__init__(daemon=True)
        self.port = port
        self.q = q
        self.stop_flag = threading.Event()

    def find_port(self):
        if self.port:
            return self.port
        for p in serial.tools.list_ports.comports():
            desc = p.description or ""
            if "XDS100" in desc and "Serial" in desc:
                return p.device
        return None

    def run(self):
        while not self.stop_flag.is_set():
            dev = self.find_port()
            if dev is None:
                self.q.put(("status", "Waiting for the LaunchPad, plug in its USB cable"))
                time.sleep(1.0)
                continue
            try:
                with serial.Serial(dev, BAUD, timeout=0.2) as s:
                    self.q.put(("status", f"Listening on {dev}"))
                    buf = b""
                    while not self.stop_flag.is_set():
                        buf += s.read(s.in_waiting or 1)
                        while b"\n" in buf:
                            raw, buf = buf.split(b"\n", 1)
                            d = parse_line(raw.decode("ascii", "replace"))
                            if d:
                                self.q.put(("data", d))
            except (serial.SerialException, OSError) as e:
                if "denied" in str(e).lower() or "permission" in str(e).lower():
                    self.q.put(("status", f"{dev} is busy, close Tera Term and it will connect"))
                else:
                    self.q.put(("status", f"Lost {dev}, retrying"))
                time.sleep(1.0)


class DemoReader(threading.Thread):
    """Plays a made up session so the window can be tried without the board."""

    DIRS = {"1": (0, 1500), "2": (-1500, 0), "3": (0, -1500), "4": (1500, 0)}

    def __init__(self, q):
        super().__init__(daemon=True)
        self.q = q
        self.stop_flag = threading.Event()
        self.combo = "1234"

    def emit(self, state, digits=0, pb=0, dx=0, dy=0, seconds=0.1):
        for _ in range(max(1, round(seconds * 10))):
            if self.stop_flag.is_set():
                raise SystemExit
            self.q.put(("data", {"x": 2202 + dx, "y": 2214 + dy, "dx": dx, "dy": dy,
                                 "state": state, "digits": digits, "pb": pb, "combo": self.combo}))
            time.sleep(0.1)

    def flick(self, state, digit, count):
        dx, dy = self.DIRS[digit]
        self.emit(state, count, 0, dx, dy, 0.2)
        self.emit(state, count, 0, 0, 0, 0.3)

    def try_code(self, code):
        """Types a code while LOCKED and returns the state it lands in."""
        for i, ch in enumerate(code[:3]):
            self.flick("LOCKED", ch, i + 1)
        result = "UNLOCKED" if code == self.combo else "ALARM"
        dx, dy = self.DIRS[code[3]]
        self.emit(result, 0, 0, dx, dy, 0.2)
        return result

    def press(self, state, bit, digits=0):
        self.emit(state, digits, bit, 0, 0, 0.2)

    def run(self):
        try:
            while True:
                self.emit("LOCKED", seconds=2.0)
                self.try_code("4321")
                self.emit("ALARM", seconds=2.8)
                self.emit("LOCKED", seconds=1.5)
                self.try_code(self.combo)
                self.emit("UNLOCKED", seconds=9.8)
                self.emit("LOCKED", seconds=1.5)
                self.try_code(self.combo)
                self.emit("UNLOCKED", seconds=1.0)
                self.press("PROGRAM", 4)
                new = "2222" if self.combo == "1234" else "1234"
                for i, ch in enumerate(new):
                    self.flick("PROGRAM", ch, i + 1)
                self.combo = new
                self.press("LOCKED", 2)
                self.emit("LOCKED", seconds=1.5)
                self.try_code(self.combo)
                self.emit("UNLOCKED", seconds=1.5)
                self.press("LOCKED", 8)
        except SystemExit:
            pass


# ----------------------------------------------------------------------- UI ---

BG = "#111827"
PANEL = "#1f2937"
TEXT = "#e5e7eb"
MUTED = "#9ca3af"
STATE_COLORS = {
    "LOCKED": "#334155",
    "UNLOCKED": "#15803d",
    "ALARM": "#dc2626",
    "PROGRAM": "#b45309",
    None: "#374151",
}
BUTTONS = [(8, "PB4", "clear / relock"), (4, "PB3", "program"), (2, "PB2", "save"), (1, "PB1", "clear")]


class App:
    def __init__(self, root, source):
        self.root = root
        self.source = source
        self.q = source.q
        self.state = None
        self.state_since = time.monotonic()
        self.last_rx = 0.0
        self.digits = 0
        self.pb = 0
        self.dx = self.dy = 0
        self.combo = None
        self.combo_at_program = None
        self.counts = {"unlocks": 0, "wrong": 0, "changes": 0}

        root.title("Lock Monitor")
        root.configure(bg=BG)
        root.minsize(620, 640)

        top = tk.Frame(root, bg=BG)
        top.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(top, text="HW3 Lock Monitor", bg=BG, fg=TEXT,
                 font=("Segoe UI", 14, "bold")).pack(side="left")
        self.status = tk.Label(top, text="Starting", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        self.status.pack(side="right")

        self.banner = tk.Label(root, text="NO DATA", bg=STATE_COLORS[None], fg="white",
                               font=("Segoe UI", 40, "bold"), pady=14)
        self.banner.pack(fill="x", padx=16)
        self.sub = tk.Label(root, text="", bg=BG, fg=TEXT, font=("Segoe UI", 13))
        self.sub.pack(pady=(6, 2))

        self.dots = tk.Canvas(root, width=4 * 44, height=40, bg=BG, highlightthickness=0)
        self.dots.pack(pady=(0, 10))

        mid = tk.Frame(root, bg=BG)
        mid.pack(fill="x", padx=16)

        stick_box = tk.Frame(mid, bg=PANEL)
        stick_box.pack(side="left", padx=(0, 12))
        tk.Label(stick_box, text="Joystick", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=10, pady=(8, 0))
        self.stick = tk.Canvas(stick_box, width=210, height=210, bg=PANEL, highlightthickness=0)
        self.stick.pack(padx=10, pady=(4, 10))

        right = tk.Frame(mid, bg=BG)
        right.pack(side="left", fill="both", expand=True)

        btn_box = tk.Frame(right, bg=PANEL)
        btn_box.pack(fill="x")
        tk.Label(btn_box, text="Buttons, left to right", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=10, pady=(8, 0))
        row = tk.Frame(btn_box, bg=PANEL)
        row.pack(fill="x", padx=10, pady=(4, 10))
        self.btn_labels = []
        for i, (_, name, role) in enumerate(BUTTONS):
            lab = tk.Label(row, text=f"{name}\n{role}", bg="#374151", fg=TEXT,
                           font=("Segoe UI", 9), width=10, height=3)
            lab.grid(row=0, column=i, padx=3, sticky="ew")
            row.grid_columnconfigure(i, weight=1)
            self.btn_labels.append(lab)

        stat_box = tk.Frame(right, bg=PANEL)
        stat_box.pack(fill="x", pady=(12, 0))
        tk.Label(stat_box, text="This session", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=10, pady=(8, 0))
        srow = tk.Frame(stat_box, bg=PANEL)
        srow.pack(fill="x", padx=10, pady=(4, 10))
        self.stat_labels = {}
        for i, (key, name) in enumerate([("unlocks", "unlocks"), ("wrong", "wrong codes"),
                                         ("changes", "code changes")]):
            cell = tk.Frame(srow, bg=PANEL)
            cell.grid(row=0, column=i, sticky="ew")
            srow.grid_columnconfigure(i, weight=1)
            num = tk.Label(cell, text="0", bg=PANEL, fg=TEXT, font=("Segoe UI", 22, "bold"))
            num.pack()
            tk.Label(cell, text=name, bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack()
            self.stat_labels[key] = num

        log_box = tk.Frame(root, bg=PANEL)
        log_box.pack(fill="both", expand=True, padx=16, pady=(12, 16))
        tk.Label(log_box, text="Event log", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=10, pady=(8, 0))
        self.log = tk.Text(log_box, height=9, bg=PANEL, fg=TEXT, bd=0, highlightthickness=0,
                           font=("Consolas", 10), state="disabled", wrap="word")
        self.log.pack(fill="both", expand=True, padx=10, pady=(4, 10))

        self.draw_stick()
        self.draw_dots()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(50, self.tick)

    # ---------------------------------------------------------------- events ---

    def add_log(self, msg):
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"{stamp}  {msg}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def bump(self, key):
        self.counts[key] += 1
        self.stat_labels[key].configure(text=str(self.counts[key]))

    def on_transition(self, old, new, combo):
        held = time.monotonic() - self.state_since
        if old == "LOCKED" and new == "UNLOCKED":
            self.add_log("Unlocked with the correct code")
            self.bump("unlocks")
        elif old == "LOCKED" and new == "ALARM":
            self.add_log("Wrong code, alarm on")
            self.bump("wrong")
        elif old == "ALARM" and new == "LOCKED":
            self.add_log("Alarm over, locked")
        elif old == "UNLOCKED" and new == "LOCKED":
            how = "automatically" if held >= UNLOCK_S - 0.5 else "with the button"
            self.add_log(f"Relocked {how}")
        elif old == "UNLOCKED" and new == "PROGRAM":
            self.combo_at_program = combo
            self.add_log("Program mode")
        elif old == "PROGRAM" and new == "LOCKED":
            if self.combo_at_program is not None and combo != self.combo_at_program:
                self.add_log("New code saved, locked")
                self.bump("changes")
            else:
                self.add_log("Left program mode without saving")
        else:
            self.add_log(f"{old.title()} to {new.title()}")

    def on_data(self, d):
        now = time.monotonic()
        if self.state is None or now - self.last_rx > STALE_S:
            self.add_log(f"Receiving, lock is {d['state'].title()}")
        elif d["state"] != self.state:
            self.on_transition(self.state, d["state"], d["combo"])
        if d["state"] != self.state:
            self.state_since = now
        self.last_rx = now
        self.state = d["state"]
        self.digits = d["digits"]
        self.pb = d["pb"]
        self.dx, self.dy = d["dx"], d["dy"]
        self.combo = d["combo"]

    # --------------------------------------------------------------- drawing ---

    def draw_stick(self):
        c = self.stick
        c.delete("all")
        size = 210
        mid = size / 2
        scale = (size / 2 - 8) / STICK_RANGE
        c.create_rectangle(8, 8, size - 8, size - 8, outline="#4b5563")
        c.create_line(mid, 8, mid, size - 8, fill="#374151")
        c.create_line(8, mid, size - 8, mid, fill="#374151")
        r = DEADBAND * scale
        c.create_rectangle(mid - r, mid - r, mid + r, mid + r, outline="#6b7280", dash=(4, 3))
        c.create_text(mid, 18, text="1 up", fill=MUTED, font=("Segoe UI", 8))
        c.create_text(mid, size - 18, text="3 down", fill=MUTED, font=("Segoe UI", 8))
        c.create_text(28, mid - 24, text="2 left", fill=MUTED, font=("Segoe UI", 8))
        c.create_text(size - 28, mid - 24, text="4 right", fill=MUTED, font=("Segoe UI", 8))
        x = mid + max(-STICK_RANGE, min(STICK_RANGE, self.dx)) * scale
        y = mid - max(-STICK_RANGE, min(STICK_RANGE, self.dy)) * scale
        out = abs(self.dx) > DEADBAND or abs(self.dy) > DEADBAND
        color = "#f59e0b" if out else "#60a5fa"
        c.create_oval(x - 9, y - 9, x + 9, y + 9, fill=color, outline="")

    def draw_dots(self):
        c = self.dots
        c.delete("all")
        filled = "#f59e0b" if self.state == "PROGRAM" else "#e5e7eb"
        for i in range(4):
            x = 22 + i * 44
            on = i < self.digits
            c.create_oval(x - 12, 8, x + 12, 32, fill=filled if on else BG,
                          outline=filled if on else "#4b5563", width=2)

    def refresh(self):
        now = time.monotonic()
        stale = self.state is None or now - self.last_rx > STALE_S
        if stale:
            self.banner.configure(text="NO DATA", bg=STATE_COLORS[None])
            self.sub.configure(text="Waiting for status lines from the board")
            self.digits, self.pb, self.dx, self.dy = 0, 0, 0, 0
        else:
            held = now - self.state_since
            color = STATE_COLORS.get(self.state, STATE_COLORS[None])
            if self.state == "ALARM" and int(held * 4) % 2:
                color = "#7f1d1d"
            self.banner.configure(text=self.state, bg=color)
            if self.state == "UNLOCKED":
                text = f"Relocks in {max(0, math.ceil(UNLOCK_S - held))} s"
            elif self.state == "ALARM":
                text = f"Input ignored for {max(0, math.ceil(ALARM_S - held))} s"
            elif self.state == "PROGRAM":
                text = "Flick the new code, then press save"
            elif self.digits:
                text = f"{self.digits} of 4 digits entered"
            else:
                text = "Enter the code"
            self.sub.configure(text=text)
        for (bit, _, _), lab in zip(BUTTONS, self.btn_labels):
            lab.configure(bg="#2563eb" if self.pb & bit else "#374151")
        self.draw_stick()
        self.draw_dots()

    def tick(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "status":
                    self.status.configure(text=payload)
                else:
                    self.on_data(payload)
        except queue.Empty:
            pass
        self.refresh()
        self.root.after(50, self.tick)

    def close(self):
        self.source.stop_flag.set()
        self.root.destroy()


def main():
    ap = argparse.ArgumentParser(description="Read-only monitor for the HW3 lock.")
    ap.add_argument("--port", help="serial port, for example COM6 (found automatically if left out)")
    ap.add_argument("--demo", action="store_true", help="play fake data instead of reading the board")
    args = ap.parse_args()

    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    q = queue.Queue()
    if args.demo:
        source = DemoReader(q)
        q.put(("status", "Demo data, no board"))
    elif serial is None:
        raise SystemExit("pyserial is missing, install it with: pip install pyserial")
    else:
        source = SerialReader(args.port, q)

    root = tk.Tk()
    App(root, source)
    source.start()
    root.mainloop()


if __name__ == "__main__":
    main()
