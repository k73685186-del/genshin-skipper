import ctypes
from ctypes import wintypes
from random import randint, uniform
import time
from PySide6.QtCore import QThread, Signal
from config import HOTKEY_OPTIONS, SkipperConfig

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

try:
    user32.SetProcessDPIAware()
except Exception:
    pass

KEY_F = 0x46
KEY_F9 = 0x78
DEFAULT_VK_START = 0x05
DEFAULT_VK_STOP = 0x06
KEYEVENTF_KEYUP = 0x0002


def is_key_pressed(vk_code: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk_code) & 0x8000)


def get_genshin_hwnd() -> int:
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    if length == 0:
        return 0
    buff = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buff, length + 1)
    title = buff.value.lower()
    if "genshin" in title or "геншин" in title or "yuanshen" in title:
        return hwnd
    return 0


def _read_pixel_rgb(hdc: int, x: int, y: int) -> tuple[int, int, int] | None:
    color = gdi32.GetPixel(hdc, x, y)
    if color == -1 or color == 0xFFFFFFFF:
        return None
    return color & 0xFF, (color >> 8) & 0xFF, (color >> 16) & 0xFF


def is_auto_button_visible(hwnd: int, allow_choices: bool = True) -> bool:
    """
    Считывает кнопку автопропуска «Авто» в левом верхнем углу окна диалога
    (иконка «▶» и подпись «Авто» по оси Y около 4.6% высоты окна).
    """
    if not hwnd:
        return False

    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return False

    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w < 640 or h < 360:
        return True

    pt = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))

    hdc = user32.GetDC(0)
    if not hdc:
        return True

    try:
        bright_hits = 0
        dim_choice_hits = 0

        x_coords = (0.035, 0.037, 0.054, 0.060, 0.066)
        y_coords = (0.042, 0.046, 0.050)

        for rx in x_coords:
            for ry in y_coords:
                rgb = _read_pixel_rgb(hdc, pt.x + int(w * rx), pt.y + int(h * ry))
                if not rgb:
                    continue
                r, g, b = rgb
                if r > 185 and g > 180 and b > 170 and abs(r - b) < 35:
                    bright_hits += 1
                elif allow_choices and r > 115 and g > 112 and b > 105 and abs(r - b) < 30:
                    dim_choice_hits += 1

        if allow_choices:
            return bright_hits >= 1 or dim_choice_hits >= 2
        return bright_hits >= 1
    finally:
        user32.ReleaseDC(0, hdc)


def win_press_f(hold_sec: float):
    user32.keybd_event(KEY_F, 0, 0, 0)
    time.sleep(hold_sec)
    user32.keybd_event(KEY_F, 0, KEYEVENTF_KEYUP, 0)


class SkipperWorker(QThread):
    status_changed = Signal(str, float)
    hotkey_start = Signal()
    hotkey_stop = Signal()
    hotkey_exit = Signal()

    def __init__(self, config: SkipperConfig):
        super().__init__()
        self.config = config
        self._alive = True
        self.running_spam = False
        self.last_rest_time = time.monotonic()

    def _get_start_vk(self) -> int:
        return HOTKEY_OPTIONS.get(self.config.hotkey_start, DEFAULT_VK_START)

    def _get_stop_vk(self) -> int:
        return HOTKEY_OPTIONS.get(self.config.hotkey_stop, DEFAULT_VK_STOP)

    def set_spam_active(self, active: bool):
        self.running_spam = active
        if active:
            self.last_rest_time = time.monotonic()

    def shutdown(self):
        self._alive = False
        self.running_spam = False
        user32.keybd_event(KEY_F, 0, KEYEVENTF_KEYUP, 0)

    def _next_interval(self) -> float:
        if self.config.fast_burst_mode:
            return uniform(0.08, 0.12) if randint(1, 6) == 6 else uniform(0.05, 0.08)
        jitter = randint(-self.config.jitter_ms, self.config.jitter_ms)
        return max(40, self.config.base_delay_ms + jitter) / 1000.0

    def run(self):
        while self._alive:
            vk_start = self._get_start_vk()
            vk_stop = self._get_stop_vk()

            if is_key_pressed(vk_start):
                if not self.running_spam:
                    self.set_spam_active(True)
                    self.hotkey_start.emit()
                time.sleep(0.25)
                continue

            if is_key_pressed(vk_stop):
                if self.running_spam:
                    self.set_spam_active(False)
                    self.hotkey_stop.emit()
                time.sleep(0.25)
                continue

            if is_key_pressed(KEY_F9):
                self.hotkey_exit.emit()
                break

            if not self.running_spam:
                time.sleep(0.05)
                continue

            now = time.monotonic()
            elapsed = now - self.last_rest_time
            rest_left = max(0.0, self.config.rest_every_sec - elapsed)

            if self.config.rest_every_sec > 0 and elapsed >= self.config.rest_every_sec:
                rest_end = now + self.config.rest_duration_sec
                while self._alive and self.running_spam and time.monotonic() < rest_end:
                    if is_key_pressed(self._get_stop_vk()):
                        self.set_spam_active(False)
                        self.hotkey_stop.emit()
                        break
                    rem = max(0.0, rest_end - time.monotonic())
                    self.status_changed.emit(f"Отдых ({rem:.1f} с)", 0.0)
                    time.sleep(0.08)
                self.last_rest_time = time.monotonic()
                continue

            hwnd = get_genshin_hwnd()
            if self.config.only_when_genshin_active and not hwnd:
                self.status_changed.emit("Ожидание окна Genshin Impact", rest_left)
                time.sleep(0.25)
                continue

            allow_choices = getattr(self.config, "keep_running_on_choices", True)
            if self.config.detect_dialogue_ui and hwnd:
                if not is_auto_button_visible(hwnd, allow_choices):
                    self.status_changed.emit("Кнопка «Авто» не найдена (пауза от записок)", rest_left)
                    time.sleep(0.15)
                    continue

            hold_sec = max(0.015, self.config.hold_ms / 1000.0)
            win_press_f(hold_sec)
            self.status_changed.emit("Активен • пропуск диалога [F]", rest_left)

            time.sleep(self._next_interval())