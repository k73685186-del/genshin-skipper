"""Поток безопасного пропуска диалога для safe_analog.

Принципы «безопасности для аккаунта»:
* только эмуляция одной клавиши F через SendInput (скан-код) — без чтения памяти
  игры, без внедрения DLL, без обхода античита, без кликов мышью;
* нажатия только когда окно Genshin Impact на переднем плане;
* нажатия только когда распознан интерфейс диалога (кнопка «Авто»);
* по умолчанию пауза на выборе реплик, чтобы не выбрать случайный вариант;
* «человеческий» ритм: увеличенные задержки, случайный разброс, редкие
  длинные паузы, лимит нажатий в минуту и периодический отдых;
* задержка-обратный отсчёт перед стартом и мгновенный стоп по горячей клавише;
* клавиша F всегда отпускается при остановке/закрытии.
"""
import ctypes
from copy import copy
from dataclasses import dataclass
from random import randint, uniform
from threading import Lock
import time

from PySide6.QtCore import QThread, Signal

from config import HOTKEY_OPTIONS
from sound_cue import play_toggle_cue
from worker import (
    KEY_F9,
    _send_scancode_f,
    get_genshin_hwnd,
    is_auto_button_visible,
    is_key_pressed,
    user32,
    win_press_f,
)

DEFAULT_VK_START = 0x05
DEFAULT_VK_STOP = 0x06


@dataclass
class SafeConfig:
    hotkey_start: str = "Бок. нижняя (X1)"
    hotkey_stop: str = "Бок. верхняя (X2)"
    # Более медленный и плавный ритм, чем в основной версии.
    base_delay_ms: int = 220
    jitter_ms: int = 120
    hold_ms: int = 55
    # Редкие длинные паузы «как у человека».
    long_pause_every_min: int = 18
    long_pause_every_max: int = 32
    long_pause_sec_min: float = 1.5
    long_pause_sec_max: float = 3.5
    # Лимиты и отдых.
    max_presses_per_min: int = 45
    rest_every_sec: int = 180
    rest_duration_sec: float = 20.0
    start_countdown_sec: float = 2.0
    # Распознавание.
    detect_dialogue_ui: bool = True
    stop_on_choices: bool = True
    sound_enabled: bool = False

    def __post_init__(self):
        self._lock = Lock()

    def update_from(self, other: "SafeConfig") -> None:
        with self._lock:
            for name in self.__dataclass_fields__:
                setattr(self, name, getattr(other, name))

    def snapshot(self) -> "SafeConfig":
        with self._lock:
            snap = copy(self)
            snap._lock = Lock()
            return snap


class SafeSkipperWorker(QThread):
    status_changed = Signal(str, float)
    active_changed = Signal(bool)
    hotkey_exit = Signal()
    press_count_changed = Signal(int)

    def __init__(self, config: SafeConfig):
        super().__init__()
        self.config = config
        self._alive = True
        self.running = False
        self.presses_total = 0
        self._active_work_sec = 0.0
        self._last_tick = time.monotonic()
        self._prev_start = False
        self._prev_stop = False
        self._prev_exit = False
        self._press_times: list[float] = []
        self._next_long_pause_at = randint(
            config.long_pause_every_min, config.long_pause_every_max
        )

    def _vk(self, cfg: SafeConfig, key: str, default: int) -> int:
        return HOTKEY_OPTIONS.get(key, default)

    def set_active(self, active: bool, play_cue: bool = True):
        if self.running == active:
            return
        self.running = active
        self._last_tick = time.monotonic()
        if active:
            self._active_work_sec = 0.0
            self._press_times.clear()
            self._next_long_pause_at = randint(
                self.config.long_pause_every_min, self.config.long_pause_every_max
            )
        else:
            _send_scancode_f(key_up=True)
            self._press_times.clear()
        if play_cue:
            cfg = self.config.snapshot()
            if cfg.sound_enabled:
                play_toggle_cue(active, "beep")
        self.active_changed.emit(active)

    def shutdown(self):
        self._alive = False
        self.running = False
        _send_scancode_f(key_up=True)

    def _sleep_interruptible(self, seconds: float, cfg: SafeConfig) -> bool:
        """Спит короткими шагами, реагируя на стоп/выход. False — нужно выйти."""
        end = time.monotonic() + seconds
        while self._alive and time.monotonic() < end:
            if is_key_pressed(self._vk(cfg, cfg.hotkey_stop, DEFAULT_VK_STOP)):
                self.set_active(False, play_cue=True)
                return False
            if is_key_pressed(KEY_F9):
                return False
            time.sleep(min(0.05, max(0.0, end - time.monotonic())))
        return self._alive

    def _press_interval(self, cfg: SafeConfig) -> float:
        jitter = randint(-cfg.jitter_ms, cfg.jitter_ms)
        return max(90, cfg.base_delay_ms + jitter) / 1000.0

    def _rate_limit_wait(self, cfg: SafeConfig) -> float:
        now = time.monotonic()
        cutoff = now - 60.0
        self._press_times = [t for t in self._press_times if t >= cutoff]
        if len(self._press_times) < max(1, cfg.max_presses_per_min):
            return 0.0
        return max(0.0, self._press_times[0] + 60.0 - now)

    def _check_hotkeys(self, cfg: SafeConfig) -> bool:
        cur_start = is_key_pressed(self._vk(cfg, cfg.hotkey_start, DEFAULT_VK_START))
        cur_stop = is_key_pressed(self._vk(cfg, cfg.hotkey_stop, DEFAULT_VK_STOP))
        cur_exit = is_key_pressed(KEY_F9)

        if cur_start and not self._prev_start:
            if not self.running:
                self.set_active(True, play_cue=True)
        elif cur_stop and not self._prev_stop:
            if self.running:
                self.set_active(False, play_cue=True)
        elif cur_exit and not self._prev_exit:
            self.shutdown()
            self.hotkey_exit.emit()
            return True

        self._prev_start, self._prev_stop, self._prev_exit = cur_start, cur_stop, cur_exit
        return False

    def run(self):
        while self._alive:
            cfg = self.config.snapshot()
            if self._check_hotkeys(cfg):
                break

            now = time.monotonic()
            dt = max(0.0, min(now - self._last_tick, 1.0))
            self._last_tick = now

            if not self.running:
                time.sleep(0.05)
                continue

            # 1) Обратный отсчёт перед стартом — время переключиться в игру.
            if cfg.start_countdown_sec > 0:
                end = time.monotonic() + cfg.start_countdown_sec
                cancelled = False
                while self._alive and self.running and time.monotonic() < end:
                    if self._check_hotkeys(cfg):
                        return
                    if not self.running:
                        cancelled = True
                        break
                    rem = max(0.0, end - time.monotonic())
                    self.status_changed.emit(f"Запуск через {rem:.1f} с", 0.0)
                    time.sleep(0.05)
                if cancelled or not self.running:
                    continue

            # 2) Отдых.
            rest_left = (
                max(0.0, cfg.rest_every_sec - self._active_work_sec)
                if cfg.rest_every_sec > 0 else 0.0
            )
            if cfg.rest_every_sec > 0 and self._active_work_sec >= cfg.rest_every_sec:
                _send_scancode_f(key_up=True)
                rest_end = time.monotonic() + cfg.rest_duration_sec
                while self._alive and self.running and time.monotonic() < rest_end:
                    if self._check_hotkeys(cfg):
                        return
                    if not self.running:
                        break
                    rem = max(0.0, rest_end - time.monotonic())
                    self.status_changed.emit(f"Отдых ({rem:.1f} с)", 0.0)
                    time.sleep(0.08)
                self._active_work_sec = 0.0
                self._last_tick = time.monotonic()
                continue

            # 3) Только активное окно игры.
            hwnd = get_genshin_hwnd()
            if not hwnd:
                _send_scancode_f(key_up=True)
                self.status_changed.emit("Пауза: окно Genshin Impact не активно", rest_left)
                time.sleep(0.2)
                continue

            # 4) Только при распознанном диалоге; на выборе реплик — пауза.
            if cfg.detect_dialogue_ui:
                allow_choices = not cfg.stop_on_choices
                if not is_auto_button_visible(hwnd, allow_choices):
                    _send_scancode_f(key_up=True)
                    reason = "выбор реплик" if cfg.stop_on_choices else "диалог не найден"
                    self.status_changed.emit(f"Пауза: {reason}", rest_left)
                    time.sleep(0.15)
                    continue

            # 5) Лимит нажатий в минуту.
            wait = self._rate_limit_wait(cfg)
            if wait > 0:
                _send_scancode_f(key_up=True)
                self.status_changed.emit(
                    f"Лимит {cfg.max_presses_per_min}/мин, пауза {wait:.0f} с", rest_left
                )
                if not self._sleep_interruptible(min(wait, 1.0), cfg):
                    continue
                continue

            # 6) Редкая длинная пауза «как у человека».
            if self.presses_total >= self._next_long_pause_at:
                self._next_long_pause_at = self.presses_total + randint(
                    cfg.long_pause_every_min, cfg.long_pause_every_max
                )
                pause = uniform(cfg.long_pause_sec_min, cfg.long_pause_sec_max)
                self.status_changed.emit(f"Короткая пауза ({pause:.1f} с)", rest_left)
                if not self._sleep_interruptible(pause, cfg):
                    continue

            # 7) Нажатие F с небольшим случайным удержанием.
            hold_sec = max(0.02, (cfg.hold_ms + randint(-10, 15)) / 1000.0)
            win_press_f(hold_sec)
            self.presses_total += 1
            self._press_times.append(time.monotonic())
            self.press_count_changed.emit(self.presses_total)
            self._active_work_sec += dt + hold_sec
            rest_left = (
                max(0.0, cfg.rest_every_sec - self._active_work_sec)
                if cfg.rest_every_sec > 0 else 0.0
            )
            self.status_changed.emit("Пропуск диалога [F] (безопасный ритм)", rest_left)

            interval = self._press_interval(cfg)
            if not self._sleep_interruptible(interval, cfg):
                if not self._alive:
                    break
