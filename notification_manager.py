import winsound
from tkinter import messagebox


class NotificationManager:
    def __init__(self, root, tray_manager):
        self._root = root
        self._tray = tray_manager
        self._alert_showing = False

    def alert(self, title, message):
        if self._alert_showing:
            return

        self._alert_showing = True

        try:
            winsound.MessageBeep(winsound.MB_ICONINFORMATION)
        except (RuntimeError, OSError):
            pass

        try:
            self._tray.notify(title, message)
        except Exception:
            pass

        try:
            if self._root.state() == "withdrawn":
                self._root.deiconify()
                self._root.lift()
                self._root.focus_force()
        except Exception:
            pass

        messagebox.showinfo(title, message)

        self._alert_showing = False
