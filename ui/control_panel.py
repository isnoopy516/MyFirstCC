import tkinter as tk
from tkinter import ttk
from config import FONTS


class ControlPanel(ttk.Frame):
    def __init__(self, parent, on_start_pause, on_reset):
        super().__init__(parent)
        self._on_start_pause = on_start_pause
        self._on_reset = on_reset

        style = ttk.Style()
        style.configure("Control.TButton", font=FONTS["button"], padding=(20, 8))

        self.start_btn = ttk.Button(
            self, text="Start", style="Control.TButton",
            command=self._handle_start_pause,
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, 10))

        self.reset_btn = ttk.Button(
            self, text="Reset", style="Control.TButton",
            command=self._on_reset,
        )
        self.reset_btn.pack(side=tk.LEFT)
        self.reset_btn.state(["disabled"])

    def _handle_start_pause(self):
        self._on_start_pause()

    def update_for_state(self, engine_state):
        if engine_state in ("IDLE",):
            self.start_btn.config(text="Start")
            self.start_btn.state(["!disabled"])
            self.reset_btn.state(["disabled"])
        elif engine_state in ("WORKING", "SHORT_BREAK", "LONG_BREAK"):
            self.start_btn.config(text="Pause")
            self.start_btn.state(["!disabled"])
            self.reset_btn.state(["!disabled"])
        elif engine_state == "PAUSED":
            self.start_btn.config(text="Resume")
            self.start_btn.state(["!disabled"])
            self.reset_btn.state(["!disabled"])
