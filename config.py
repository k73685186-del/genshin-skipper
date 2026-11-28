from dataclasses import dataclass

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


@dataclass
class SkipperConfig:
    fast_burst_mode: bool = True
    base_delay_ms: int = 85
    jitter_ms: int = 25
    hold_ms: int = 45
    rest_every_sec: int = 0
    rest_duration_sec: float = 8.0
    only_when_genshin_active: bool = True
    detect_dialogue_ui: bool = True
    hotkey_start: str = "Бок. нижняя (X1)"
    hotkey_stop: str = "Бок. верхняя (X2)"
    theme: str = "dark"
    accent: str = "blue"