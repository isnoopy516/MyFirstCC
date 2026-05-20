import tkinter as tk
from config import (
    COLORS, FONTS, RING_CENTER_X, RING_CENTER_Y, RING_RADIUS, RING_WIDTH,
    WORK_DURATION,
)


class TimerDisplay(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=COLORS["work"]["bg"])
        self._prev_remaining = None
        self._prev_total = None

        self.canvas = tk.Canvas(
            self, width=380, height=280,
            bg=COLORS["work"]["bg"], highlightthickness=0,
        )
        self.canvas.pack()

        # Mode label at top
        self.mode_label = self.canvas.create_text(
            RING_CENTER_X, 30,
            text="Ready",
            fill=COLORS["work"]["accent"],
            font=FONTS["mode"],
        )

        # Background ring
        x1 = RING_CENTER_X - RING_RADIUS
        y1 = RING_CENTER_Y - RING_RADIUS
        x2 = RING_CENTER_X + RING_RADIUS
        y2 = RING_CENTER_Y + RING_RADIUS
        self.canvas.create_oval(
            x1, y1, x2, y2,
            outline=COLORS["work"]["ring_bg"],
            width=RING_WIDTH,
        )

        # Progress arc (draws clockwise from top)
        self.progress_arc = self.canvas.create_arc(
            x1, y1, x2, y2,
            start=90, extent=359.999,
            outline=COLORS["work"]["accent"],
            width=RING_WIDTH,
            style="arc",
        )

        # Timer digits
        self.timer_text = self.canvas.create_text(
            RING_CENTER_X, RING_CENTER_Y,
            text="25:00",
            fill=COLORS["work"]["text"],
            font=FONTS["timer"],
        )

    def set_mode(self, mode):
        colors = COLORS.get(mode, COLORS["work"])
        self.canvas.config(bg=colors["bg"])
        self.config(bg=colors["bg"])
        self.canvas.itemconfig(self.mode_label, fill=colors["accent"])
        self.canvas.itemconfig(self.progress_arc, outline=colors["accent"])

    def set_mode_label(self, text):
        self.canvas.itemconfig(self.mode_label, text=text)

    def update_time(self, remaining, total):
        if remaining == self._prev_remaining and total == self._prev_total:
            return
        self._prev_remaining = remaining
        self._prev_total = total

        mins, secs = divmod(remaining, 60)
        self.canvas.itemconfig(self.timer_text, text=f"{mins:02d}:{secs:02d}")

        if total > 0:
            extent = 359.999 * (remaining / total)
        else:
            extent = 0
        self.canvas.itemconfig(self.progress_arc, extent=extent)
