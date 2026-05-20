import queue
import threading
import time
from config import (
    WORK_DURATION, SHORT_BREAK_DURATION, LONG_BREAK_DURATION,
    SESSIONS_BEFORE_LONG_BREAK, TICK_INTERVAL,
)

IDLE = "IDLE"
WORKING = "WORKING"
SHORT_BREAK = "SHORT_BREAK"
LONG_BREAK = "LONG_BREAK"
PAUSED = "PAUSED"


class TimerEngine:
    def __init__(self, update_queue: queue.Queue):
        self.queue = update_queue  # public, read by UI poller
        self._state = IDLE
        self._session = 0           # completed work sessions in current cycle
        self._remaining = WORK_DURATION
        self._total = WORK_DURATION
        self._thread = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()     # not paused initially
        self._paused_offset = 0.0

    # ---- Public API (called from main thread) ----

    def start(self):
        if self._state not in (IDLE,):
            return

        if self._session >= SESSIONS_BEFORE_LONG_BREAK:
            self._enter_state(LONG_BREAK, LONG_BREAK_DURATION)
        else:
            self._enter_state(WORKING, WORK_DURATION)

        self._launch_thread()

    def pause(self):
        if self._state not in (WORKING, SHORT_BREAK, LONG_BREAK):
            return
        self._prev_state = self._state
        self._pause_event.clear()
        self._pause_start = time.monotonic()
        self._enter_state(PAUSED, self._remaining)

    def resume(self):
        if self._state != PAUSED:
            return
        elapsed_paused = time.monotonic() - self._pause_start
        self._paused_offset += elapsed_paused
        self._pause_event.set()
        # restore previous logical state based on what we were in
        self._enter_state(self._prev_state, self._remaining)

    def reset(self):
        self._stop_event.set()
        self._pause_event.set()  # unblock if paused
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._state = IDLE
        self._session = 0
        self._remaining = WORK_DURATION
        self._total = WORK_DURATION
        self._paused_offset = 0.0
        self.queue.put(("reset", {"session": self._session}))

    def get_state(self):
        return self._state

    def get_session(self):
        return self._session

    def get_remaining(self):
        return self._remaining

    def get_total(self):
        return self._total

    # ---- Internal ----

    def _enter_state(self, state, duration):
        self._state = state
        self._remaining = duration
        self._total = duration
        self.queue.put(("state", {
            "state": state,
            "remaining": duration,
            "total": duration,
            "session": self._session,
        }))

    def _launch_thread(self):
        self._stop_event.clear()
        self._pause_event.set()
        self._paused_offset = 0.0
        self._thread = threading.Thread(target=self._run_timer, daemon=True)
        self._thread.start()

    def _run_timer(self):
        total = self._total
        start = time.monotonic()

        while True:
            if self._stop_event.is_set():
                return

            self._pause_event.wait()

            now = time.monotonic()
            elapsed = now - start - self._paused_offset
            remaining = total - elapsed

            if remaining <= 0:
                self.queue.put(("tick", {"remaining": 0, "total": total, "state": self._state, "session": self._session}))
                break

            self.queue.put(("tick", {
                "remaining": int(remaining),
                "total": total,
                "state": self._state,
                "session": self._session,
            }))
            time.sleep(TICK_INTERVAL)

        # Timer naturally ended
        self.queue.put(("end", {
            "state": self._state,
            "session": self._session,
        }))
        self._advance()

    def _advance(self):
        """Auto-advance to the next session state after timer ends."""
        if self._state == WORKING:
            self._session += 1
            if self._session >= SESSIONS_BEFORE_LONG_BREAK:
                self._enter_state(LONG_BREAK, LONG_BREAK_DURATION)
                self._launch_thread()
            else:
                self._enter_state(SHORT_BREAK, SHORT_BREAK_DURATION)
                self._launch_thread()
        elif self._state == SHORT_BREAK:
            self._enter_state(WORKING, WORK_DURATION)
            self._launch_thread()
        elif self._state == LONG_BREAK:
            self._session = 0
            self._enter_state(IDLE, WORK_DURATION)
            self._remaining = WORK_DURATION
            self._total = WORK_DURATION
