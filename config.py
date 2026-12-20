from copy import copy
from dataclasses import dataclass
from threading import Lock

ACCENTS: dict[str, tuple[str, str, str, str]] = {
    "blue": ("#8AB4F8", "#AECBFA", "#17253B", "#D3E3FD"),
    "violet": ("#C58AF9", "#D7AEFB", "#27183B", "#E8D4FD"),
    "teal": ("#78D9EC", "#A8E8F4", "#122B31", "#C9F2F8"),
}

HOTKEY_OPTIONS: dict[str, int] = {
    "Бок. нижняя (X1)": 0x05,
    "Бок. верхняя (X2)": 0x06,
    "F6": 0x75,
    "F7": 0x76,
    "F8": 0x77,
    "F10": 0x79,
    "Insert": 0x2D,
    "Home": 0x24,
    "End": 0x23,
}

SOUND_MODES: dict[str, str] = {
    "Писк (Beep)": "beep",
    "Радар": "radar",
    "Тон (вверх/вниз)": "chime",
}


@dataclass
class SkipperConfig:
    fast_burst_mode: bool = False
    base_delay_ms: int = 135
    jitter_ms: int = 45
    hold_ms: int = 38
    rest_every_sec: int = 300
    rest_duration_sec: float = 12.0
    only_when_genshin_active: bool = True
    detect_dialogue_ui: bool = True
    keep_running_on_choices: bool = True
    hotkey_start: str = "Бок. нижняя (X1)"
    hotkey_stop: str = "Бок. верхняя (X2)"
    sound_enabled: bool = True
    sound_mode: str = "beep"
    theme: str = "dark"
    accent: str = "blue"

    def __post_init__(self):
        self._lock = Lock()

    def update_from(self, other: "SkipperConfig") -> None:
        with self._lock:
            for field_name in self.__dataclass_fields__:
                setattr(self, field_name, getattr(other, field_name))

    def snapshot(self) -> "SkipperConfig":
        with self._lock:
            snap = copy(self)
            snap._lock = Lock()
            return snap