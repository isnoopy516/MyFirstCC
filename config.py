# Pomodoro Timer - All tunable constants

# Durations in seconds
WORK_DURATION = 25 * 60
SHORT_BREAK_DURATION = 5 * 60
LONG_BREAK_DURATION = 15 * 60
SESSIONS_BEFORE_LONG_BREAK = 4

# Timing
TICK_INTERVAL = 0.25          # seconds between timer thread updates
UI_POLL_INTERVAL = 100        # ms between UI queue polls

# Window
WINDOW_WIDTH = 380
WINDOW_HEIGHT = 480

# Progress ring
RING_CENTER_X = 190
RING_CENTER_Y = 180
RING_RADIUS = 110
RING_WIDTH = 8

# Color themes per mode - dark black style
COLORS = {
    "work": {
        "bg": "#1A1A1A",
        "accent": "#FF6B6B",
        "text": "#E0E0E0",
        "ring_bg": "#2D2D2D",
    },
    "short_break": {
        "bg": "#1A1A1A",
        "accent": "#51CF66",
        "text": "#E0E0E0",
        "ring_bg": "#2D2D2D",
    },
    "long_break": {
        "bg": "#1A1A1A",
        "accent": "#339AF0",
        "text": "#E0E0E0",
        "ring_bg": "#2D2D2D",
    },
}

# Mode labels
MODE_LABELS = {
    "WORKING": "Focus Time",
    "SHORT_BREAK": "Short Break",
    "LONG_BREAK": "Long Break",
    "PAUSED": "Paused",
    "IDLE": "Ready",
}

# Fonts
FONTS = {
    "timer": ("Segoe UI", 64, "bold"),
    "mode": ("Segoe UI", 14),
    "session": ("Segoe UI", 11),
    "button": ("Segoe UI", 11),
}
