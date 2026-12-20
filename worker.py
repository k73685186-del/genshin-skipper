import ctypes
from ctypes import wintypes
from random import randint, uniform
import time
from PySide6.QtCore import QThread, Signal
from config import HOTKEY_OPTIONS, SkipperConfig
from sound_cue import play_toggle_cue

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

try:
    user32.SetProcessDPIAware()
except Exception:
    pass

SCAN_F = 0x21
KEY_F9 = 0x78
DEFAULT_VK_START = 0x05
DEFAULT_VK_STOP = 0x06

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008

ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

HWND = wintypes.HWND
HDC = wintypes.HDC
HGDIOBJ = wintypes.HGDIOBJ
HBITMAP = wintypes.HBITMAP
COLORREF = wintypes.DWORD

user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = HWND
user32.GetWindowTextLengthW.argtypes = [HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClientRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.ClientToScreen.argtypes = [HWND, ctypes.POINTER(wintypes.POINT)]
user32.ClientToScreen.restype = wintypes.BOOL
user32.GetDC.argtypes = [HWND]
user32.GetDC.restype = HDC
user32.ReleaseDC.argtypes = [HWND, HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SendInput.argtypes = [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.PrintWindow.argtypes = [HWND, HDC, wintypes.UINT]
user32.PrintWindow.restype = wintypes.BOOL

gdi32.GetPixel.argtypes = [HDC, ctypes.c_int, ctypes.c_int]
gdi32.GetPixel.restype = COLORREF
gdi32.CreateCompatibleDC.argtypes = [HDC]
gdi32.CreateCompatibleDC.restype = HDC
gdi32.CreateCompatibleBitmap.argtypes = [HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = HBITMAP
gdi32.SelectObject.argtypes = [HDC, HGDIOBJ]
gdi32.SelectObject.restype = HGDIOBJ
gdi32.DeleteObject.argtypes = [HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.DeleteDC.argtypes = [HDC]
gdi32.DeleteDC.restype = wintypes.BOOL
gdi32.BitBlt.argtypes = [
    HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
]
gdi32.BitBlt.restype = wintypes.BOOL

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

PW_CLIENTONLY = 0x1
PW_RENDERFULLCONTENT = 0x2
SRCCOPY = 0x00CC0020
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
GAME_PROCESS_NAMES = (
    "genshinimpact.exe",
    "yuanshen.exe",
    "genshinimpactcloudgame.exe",
)


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", _INPUTUNION),
    ]


_GAME_PROBE_CACHE: tuple[int, bool] = (0, False)


def is_key_pressed(vk_code: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk_code) & 0x8000)


def _window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buff = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buff, length + 1)
    return buff.value


def _window_process_name(hwnd: int) -> str:
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buff = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buff, ctypes.byref(size)):
            return buff.value.rsplit("\\", 1)[-1].lower()
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _is_genshin_window(hwnd: int) -> bool:
    if not hwnd:
        return False
    global _GAME_PROBE_CACHE
    if _GAME_PROBE_CACHE[0] == hwnd:
        return _GAME_PROBE_CACHE[1]

    title = _window_title(hwnd).lower()
    result = "genshin" in title or "геншин" in title or "yuanshen" in title
    if not result:
        result = _window_process_name(hwnd) in GAME_PROCESS_NAMES
    _GAME_PROBE_CACHE = (hwnd, result)
    return result


def get_genshin_hwnd() -> int:
    hwnd = user32.GetForegroundWindow()
    if _is_genshin_window(hwnd):
        return hwnd
    return 0


def _read_pixel_rgb(hdc: int, x: int, y: int) -> tuple[int, int, int] | None:
    color = gdi32.GetPixel(hdc, x, y)
    if color == 0xFFFFFFFF:
        return None
    return color & 0xFF, (color >> 8) & 0xFF, (color >> 16) & 0xFF


def _grab_client(hwnd: int, w: int, h: int):
    """Снимок клиентской области окна в memory-DC.

    Основной путь — BitBlt с экрана (работает для оконного/безрамочного режима).
    Запасной — PrintWindow (если окно перекрыто другим окном).
    Возвращает (mem_dc, bitmap, old_obj, screen_dc) или None.
    """
    pt = wintypes.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None

    screen_dc = user32.GetDC(0)
    if not screen_dc:
        return None
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, w, h)
    if not mem_dc or not bmp:
        if mem_dc:
            gdi32.DeleteDC(mem_dc)
        if bmp:
            gdi32.DeleteObject(bmp)
        user32.ReleaseDC(0, screen_dc)
        return None
    old = gdi32.SelectObject(mem_dc, bmp)
    if not gdi32.BitBlt(mem_dc, 0, 0, w, h, screen_dc, pt.x, pt.y, SRCCOPY):
        user32.PrintWindow(hwnd, mem_dc, PW_CLIENTONLY | PW_RENDERFULLCONTENT)
    return mem_dc, bmp, old, screen_dc


def _release_grab(grab) -> None:
    if not grab:
        return
    mem_dc, bmp, old, screen_dc = grab
    if old:
        gdi32.SelectObject(mem_dc, old)
    if bmp:
        gdi32.DeleteObject(bmp)
    if mem_dc:
        gdi32.DeleteDC(mem_dc)
    if screen_dc:
        user32.ReleaseDC(0, screen_dc)


AUTO_X_RATIOS = (0.030, 0.035, 0.040, 0.047, 0.054, 0.060, 0.066)
AUTO_Y_RATIOS = (0.040, 0.045, 0.050, 0.055)


def is_auto_button_visible(hwnd: int, allow_choices: bool = True) -> bool:
    """Ищет в левом верхнем углу клиентской области кнопку «Авто» диалога.

    Проверяются яркие (белые) пиксели иконки/подписи и, если разрешено,
    приглушённые пиксели кнопки во время выбора реплик.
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

    grab = _grab_client(hwnd, w, h)
    screen_dc = 0
    bright_hits = 0
    dim_choice_hits = 0

    try:
        if grab is not None:
            hdc = grab[0]

            def read(x, y):
                return _read_pixel_rgb(hdc, x, y)
        else:
            screen_dc = user32.GetDC(0)
            if not screen_dc:
                return True
            pt = wintypes.POINT(0, 0)
            if not user32.ClientToScreen(hwnd, ctypes.byref(pt)):
                return True
            ox, oy = pt.x, pt.y

            def read(x, y):
                return _read_pixel_rgb(screen_dc, ox + x, oy + y)

        for rx in AUTO_X_RATIOS:
            for ry in AUTO_Y_RATIOS:
                rgb = read(int(w * rx), int(h * ry))
                if not rgb:
                    continue
                r, g, b = rgb
                if r > 185 and g > 180 and b > 170 and abs(r - b) < 40:
                    bright_hits += 1
                elif allow_choices and r > 115 and g > 112 and b > 105 and abs(r - b) < 35:
                    dim_choice_hits += 1

        if allow_choices:
            return bright_hits >= 2 or (bright_hits >= 1 and dim_choice_hits >= 2) or dim_choice_hits >= 4
        return bright_hits >= 2
    finally:
        if grab is not None:
            _release_grab(grab)
        elif screen_dc:
            user32.ReleaseDC(0, screen_dc)


def _send_scancode_f(key_up: bool = False) -> bool:
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if key_up else 0)
    inp = INPUT(
        type=INPUT_KEYBOARD,
        u=_INPUTUNION(
            ki=KEYBDINPUT(wVk=0, wScan=SCAN_F, dwFlags=flags, time=0, dwExtraInfo=0)
        ),
    )
    return user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) == 1


def win_press_f(hold_sec: float):
    _send_scancode_f(key_up=False)
    try:
        time.sleep(hold_sec)
    finally:
        _send_scancode_f(key_up=True)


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
        self._active_work_sec = 0.0
        self._last_tick = time.monotonic()
        self._prev_start = False
        self._prev_stop = False
        self._prev_exit = False

    def _get_start_vk(self, cfg: SkipperConfig) -> int:
        return HOTKEY_OPTIONS.get(cfg.hotkey_start, DEFAULT_VK_START)

    def _get_stop_vk(self, cfg: SkipperConfig) -> int:
        return HOTKEY_OPTIONS.get(cfg.hotkey_stop, DEFAULT_VK_STOP)

    def set_spam_active(self, active: bool, play_cue: bool = True):
        if self.running_spam == active:
            return
        self.running_spam = active
        self._last_tick = time.monotonic()
        if active:
            self._active_work_sec = 0.0
        else:
            _send_scancode_f(key_up=True)

        if play_cue:
            cfg = self.config.snapshot()
            if cfg.sound_enabled:
                play_toggle_cue(active, cfg.sound_mode)

    def shutdown(self):
        self._alive = False
        self.running_spam = False
        _send_scancode_f(key_up=True)

    def _next_interval(self, cfg: SkipperConfig) -> float:
        if randint(1, 28) == 1:
            return uniform(0.32, 0.65)
        if cfg.fast_burst_mode:
            return uniform(0.08, 0.12) if randint(1, 5) == 5 else uniform(0.055, 0.085)
        jitter = randint(-cfg.jitter_ms, cfg.jitter_ms)
        return max(40, cfg.base_delay_ms + jitter) / 1000.0

    def _check_hotkeys(self, cfg: SkipperConfig) -> bool:
        """Обрабатывает хоткеи; True, если поток нужно завершить."""
        vk_start = self._get_start_vk(cfg)
        vk_stop = self._get_stop_vk(cfg)

        cur_start = is_key_pressed(vk_start)
        cur_stop = is_key_pressed(vk_stop)
        cur_exit = is_key_pressed(KEY_F9)

        if cur_start and not self._prev_start:
            if not self.running_spam:
                self.set_spam_active(True, play_cue=True)
                self.hotkey_start.emit()
        elif cur_stop and not self._prev_stop:
            if self.running_spam:
                self.set_spam_active(False, play_cue=True)
                self.hotkey_stop.emit()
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

            if not self.running_spam:
                time.sleep(0.05)
                continue

            rest_left = max(0.0, cfg.rest_every_sec - self._active_work_sec) if cfg.rest_every_sec > 0 else 0.0

            if cfg.rest_every_sec > 0 and self._active_work_sec >= cfg.rest_every_sec:
                _send_scancode_f(key_up=True)
                rest_end = time.monotonic() + cfg.rest_duration_sec
                while self._alive and self.running_spam and time.monotonic() < rest_end:
                    if is_key_pressed(self._get_stop_vk(cfg)):
                        self.set_spam_active(False, play_cue=True)
                        self.hotkey_stop.emit()
                        break
                    rem = max(0.0, rest_end - time.monotonic())
                    self.status_changed.emit(f"Отдых ({rem:.1f} с)", 0.0)
                    time.sleep(0.08)
                self._active_work_sec = 0.0
                self._last_tick = time.monotonic()
                continue

            hwnd = get_genshin_hwnd()
            if cfg.only_when_genshin_active and not hwnd:
                _send_scancode_f(key_up=True)
                self.status_changed.emit("Ожидание окна Genshin Impact", rest_left)
                time.sleep(0.25)
                continue

            if cfg.detect_dialogue_ui and hwnd:
                if not is_auto_button_visible(hwnd, cfg.keep_running_on_choices):
                    _send_scancode_f(key_up=True)
                    self.status_changed.emit("Кнопка «Авто» не найдена (пауза от записок)", rest_left)
                    time.sleep(0.15)
                    continue

            hold_sec = max(0.015, cfg.hold_ms / 1000.0)
            win_press_f(hold_sec)
            self._active_work_sec += dt + hold_sec
            rest_left = max(0.0, cfg.rest_every_sec - self._active_work_sec) if cfg.rest_every_sec > 0 else 0.0
            self.status_changed.emit("Активен • пропуск диалога [F]", rest_left)

            time.sleep(self._next_interval(cfg))
