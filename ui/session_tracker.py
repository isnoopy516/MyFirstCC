import tkinter as tk
from config import COLORS, SESSIONS_BEFORE_LONG_BREAK


class SessionTracker(tk.Frame):
    """Row of 4 dots showing completed pomodoros in current cycle."""

    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["work"]["bg"])
        self._labels = []
        for i in range(SESSIONS_BEFORE_LONG_BREAK):
            lbl = tk.Label(
                self, text="○", font=("Segoe UI", 18),
                bg=COLORS["work"]["bg"],
                fg=COLORS["work"]["ring_bg"],
            )
            lbl.pack(side=tk.LEFT, padx=6)
            self._labels.append(lbl)

    def update_session(self, completed_sessions, mode):
        colors = COLORS.get(mode, COLORS["work"])
        self.configure(bg=colors["bg"])
        for i, lbl in enumerate(self._labels):
            lbl.configure(bg=colors["bg"])
            if i < completed_sessions:
                lbl.configure(text="●", fg=colors["accent"])
            else:
                lbl.configure(text="○", fg=colors["ring_bg"])
