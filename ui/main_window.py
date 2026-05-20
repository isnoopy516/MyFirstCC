import queue as queue_mod
import tkinter as tk

from config import (
    COLORS, MODE_LABELS, WINDOW_WIDTH, WINDOW_HEIGHT, UI_POLL_INTERVAL,
    WORK_DURATION,
)
from ui.timer_display import TimerDisplay


class MainWindow:
    def __init__(self, timer_engine, on_minimize_to_tray=None):
        self._engine = timer_engine
        self._on_minimize_to_tray = on_minimize_to_tray
        self._poll_id = None

        self.root = tk.Tk()
        self.root.title("Pomodoro Timer")
        self.root.resizable(False, False)
        self.root.configure(bg=COLORS["work"]["bg"])

        # Center on screen
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - WINDOW_WIDTH) // 2
        y = (sh - WINDOW_HEIGHT) // 2
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{x}+{y}")

        # Intercept close button -> minimize to tray
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Timer display (canvas)
        self.timer_display = TimerDisplay(self.root)
        self.timer_display.pack(pady=(20, 10))

        # Control buttons and session tracker placeholders
        # (filled in by set_components)
        self._control_frame = None

        # Start polling the timer queue
        self._poll_queue()

    def set_components(self, control_frame, session_tracker):
        control_frame.pack(pady=(10, 5))
        session_tracker.pack(pady=(0, 20))
        self._control_frame = control_frame
        self._session_tracker = session_tracker

    def set_tray_manager(self, tray_manager):
        self._tray_manager = tray_manager

    def set_notification_manager(self, notification_manager):
        self._notification_manager = notification_manager

    def get_root(self):
        return self.root

    # ---- Queue polling ----

    def _poll_queue(self):
        try:
            while True:
                msg = self._engine.queue.get_nowait()
                self._handle_message(msg)
        except queue_mod.Empty:
            pass
        self._poll_id = self.root.after(UI_POLL_INTERVAL, self._poll_queue)

    def _handle_message(self, msg):
        kind, data = msg

        if kind == "tick":
            self._on_tick(data)
        elif kind == "state":
            self._on_state(data)
        elif kind == "end":
            self._on_end(data)
        elif kind == "reset":
            self._on_reset_signal(data)

    def _on_tick(self, data):
        remaining = data["remaining"]
        total = data["total"]
        state = data["state"]
        self.timer_display.update_time(remaining, total)
        # Update tray tooltip
        if hasattr(self, '_tray_manager') and self._tray_manager:
            mins, secs = divmod(remaining, 60)
            label = MODE_LABELS.get(state, "Pomodoro")
            self._tray_manager.update_tooltip(f"Pomodoro - {mins:02d}:{secs:02d} - {label}")

    def _on_state(self, data):
        state = data["state"]
        mode = self._state_to_mode(state)
        self.timer_display.set_mode(mode)
        self.timer_display.set_mode_label(MODE_LABELS.get(state, ""))
        self.timer_display.update_time(data["remaining"], data["total"])
        self.root.configure(bg=COLORS[mode]["bg"])

        # Update session tracker
        if hasattr(self, '_session_tracker'):
            self._session_tracker.update_session(data["session"], mode)

    def _on_end(self, data):
        state = data["state"]
        if hasattr(self, '_notification_manager') and self._notification_manager:
            if state == "WORKING":
                title = "Focus session complete!"
                message = "Time for a break."
            elif state == "SHORT_BREAK":
                title = "Break over!"
                message = "Back to focus."
            elif state == "LONG_BREAK":
                title = "Long break over!"
                message = "Ready for a new cycle."
            else:
                title = "Timer done!"
                message = ""
            self._notification_manager.alert(title, message)

    def _on_reset_signal(self, data):
        mode = "work"
        self.timer_display.set_mode(mode)
        self.timer_display.set_mode_label("Ready")
        self.timer_display.update_time(WORK_DURATION, WORK_DURATION)
        self.root.configure(bg=COLORS[mode]["bg"])
        if hasattr(self, '_session_tracker'):
            self._session_tracker.update_session(0, mode)

    def _state_to_mode(self, state):
        if state in ("WORKING", "IDLE", "PAUSED"):
            return "work"
        elif state == "SHORT_BREAK":
            return "short_break"
        elif state == "LONG_BREAK":
            return "long_break"
        return "work"

    def _on_close(self):
        if self._on_minimize_to_tray:
            self._on_minimize_to_tray()
        else:
            self.root.withdraw()

    def destroy(self):
        if self._poll_id:
            self.root.after_cancel(self._poll_id)
        self.root.destroy()
