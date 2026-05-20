import pystray
from assets.icon import create_icon


class TrayManager:
    def __init__(self, on_show, on_pause, on_resume, on_reset, on_quit):
        self._on_show = on_show
        self._on_pause = on_pause
        self._on_resume = on_resume
        self._on_reset = on_reset
        self._on_quit = on_quit
        self._state = "IDLE"

        image = create_icon()

        self.menu = pystray.Menu(
            pystray.MenuItem("Show", on_show, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                self._get_pause_text, self._handle_pause_resume,
            ),
            pystray.MenuItem("Reset", on_reset),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", on_quit),
        )

        self.icon = pystray.Icon("pomodoro", image, "Pomodoro - 25:00", self.menu)

    def _get_pause_text(self, _menu_item=None):
        """pystray 会传入 MenuItem 实例作为第一个参数，这里接收并忽略"""
        return "Resume" if self._state == "PAUSED" else "Pause"

    def start(self):
        self.icon.run_detached()

    def update_tooltip(self, text):
        self.icon.title = text

    def update_state(self, state):
        self._state = state
        self.icon.update_menu()

    def _handle_pause_resume(self):
        if self._state == "PAUSED":
            self._on_resume()
        else:
            self._on_pause()

    def notify(self, title, message):
        self.icon.notify(message, title)

    def stop(self):
        self.icon.stop()
