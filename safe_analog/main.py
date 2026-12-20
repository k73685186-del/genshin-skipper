"""Безопасный аналог GenshinSkipper: пропуск диалога с щадящим для аккаунта режимом.

Отличия от основной версии (в сторону безопасности аккаунта):
* Только окно Genshin Impact на переднем плане — никаких нажатий в других окнах.
* Нажатия только когда распознан интерфейс диалога (кнопка «Авто»).
* По умолчанию пауза на выборе реплик, чтобы не выбрать случайный вариант.
* Более медленный «человеческий» ритм, случайный разброс, редкие длинные паузы,
  лимит нажатий в минуту и периодический отдых.
* Обратный отсчёт перед стартом, мгновенный стоп, F всегда отпускается.
* Никакого чтения памяти игры, внедрения DLL или обхода античита.

Запуск:
    python safe_analog/main.py
"""
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMainWindow, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from config import ACCENTS, HOTKEY_OPTIONS
from safe_analog.safe_worker import SafeConfig, SafeSkipperWorker


def _resource_path(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


class SafeSkipperWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GenshinSkipper Safe • Щадящий пропуск диалога [F]")
        self.setMinimumWidth(470)
        icon = _resource_path("icon.ico")
        if os.path.exists(icon):
            self.setWindowIcon(QIcon(icon))

        self.config = SafeConfig()
        self.session_start: float | None = None
        self._last_rest_left = 0.0

        self._build_ui()
        self._apply_theme()

        self.worker = SafeSkipperWorker(self.config)
        self.worker.status_changed.connect(self._on_status)
        self.worker.active_changed.connect(self._on_active_changed)
        self.worker.hotkey_exit.connect(self._exit_app)
        self.worker.start()

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(500)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QFrame()
        header.setObjectName("Card")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 14, 16, 14)
        title = QLabel("Safe-Skipper • щадящий режим")
        title.setFont(QFont("Segoe UI", 14, QFont.Bold))
        hl.addWidget(title)
        hl.addStretch()
        self.btn_topmost = QPushButton("Поверх окон: ВЫКЛ")
        self.btn_topmost.setCheckable(True)
        self.btn_topmost.setObjectName("ChipBtn")
        self.btn_topmost.clicked.connect(self._toggle_topmost)
        hl.addWidget(self.btn_topmost)
        root.addWidget(header)

        info = QLabel(
            "Безопасный пропуск: нажатия только в окне Genshin Impact и только при "
            "распознанном диалоге, медленный человеческий ритм, лимит нажатий и отдых. "
            "По умолчанию на выборе реплик — пауза. Без чтения памяти и обхода античита."
        )
        info.setWordWrap(True)
        info.setObjectName("Muted")
        root.addWidget(info)

        status_card = QFrame()
        status_card.setObjectName("AccentCard")
        sl = QVBoxLayout(status_card)
        sl.setContentsMargins(16, 14, 16, 14)
        sl.setSpacing(6)
        self.lbl_status = QLabel(f"На паузе (жми {self.config.hotkey_start})")
        self.lbl_status.setObjectName("AccentText")
        self.lbl_status.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.lbl_meta = QLabel("Сессия: 00:00 • До отдыха: — • Нажатий: 0")
        self.lbl_meta.setObjectName("Muted")
        sl.addWidget(self.lbl_status)
        sl.addWidget(self.lbl_meta)
        root.addWidget(status_card)

        timing = QFrame()
        timing.setObjectName("Card")
        tg = QGridLayout(timing)
        tg.setContentsMargins(16, 14, 16, 14)
        tg.setHorizontalSpacing(12)
        tg.setVerticalSpacing(10)
        heading = QLabel("Щадящий ритм и ограничения")
        heading.setObjectName("SectionTitle")
        heading.setFont(QFont("Segoe UI", 11, QFont.Bold))
        tg.addWidget(heading, 0, 0, 1, 2)

        self.chk_detect = QCheckBox("Нажимать F только при распознанном диалоге")
        self.chk_detect.setChecked(self.config.detect_dialogue_ui)
        self.chk_detect.toggled.connect(self._sync)
        tg.addWidget(self.chk_detect, 1, 0, 1, 2)

        self.chk_choices = QCheckBox("Пауза на выборе реплик (рекомендуется)")
        self.chk_choices.setChecked(self.config.stop_on_choices)
        self.chk_choices.toggled.connect(self._sync)
        tg.addWidget(self.chk_choices, 2, 0, 1, 2)

        self.spin_delay = QSpinBox()
        self.spin_delay.setRange(90, 3000)
        self.spin_delay.setValue(self.config.base_delay_ms)
        self.spin_delay.setSuffix(" мс")
        self.spin_delay.valueChanged.connect(self._sync)

        self.spin_jitter = QSpinBox()
        self.spin_jitter.setRange(0, 1000)
        self.spin_jitter.setValue(self.config.jitter_ms)
        self.spin_jitter.setSuffix(" ±мс")
        self.spin_jitter.valueChanged.connect(self._sync)

        self.spin_hold = QSpinBox()
        self.spin_hold.setRange(20, 300)
        self.spin_hold.setValue(self.config.hold_ms)
        self.spin_hold.setSuffix(" мс")
        self.spin_hold.valueChanged.connect(self._sync)

        self.spin_rate = QSpinBox()
        self.spin_rate.setRange(5, 120)
        self.spin_rate.setValue(self.config.max_presses_per_min)
        self.spin_rate.setSuffix(" /мин")
        self.spin_rate.valueChanged.connect(self._sync)

        self.spin_countdown = QDoubleSpinBox()
        self.spin_countdown.setRange(0.0, 10.0)
        self.spin_countdown.setSingleStep(0.5)
        self.spin_countdown.setValue(self.config.start_countdown_sec)
        self.spin_countdown.setSuffix(" с")
        self.spin_countdown.valueChanged.connect(self._sync)

        rows = [
            ("Базовая задержка между F:", self.spin_delay),
            ("Случайный разброс:", self.spin_jitter),
            ("Удержание клавиши F:", self.spin_hold),
            ("Лимит нажатий:", self.spin_rate),
            ("Отсчёт перед стартом:", self.spin_countdown),
        ]
        for idx, (text, widget) in enumerate(rows, start=3):
            tg.addWidget(QLabel(text), idx, 0)
            tg.addWidget(widget, idx, 1)
        root.addWidget(timing)

        pref = QFrame()
        pref.setObjectName("Card")
        pg = QGridLayout(pref)
        pg.setContentsMargins(16, 14, 16, 14)
        pg.setHorizontalSpacing(12)
        pg.setVerticalSpacing(10)
        p_heading = QLabel("Клавиши и оформление")
        p_heading.setObjectName("SectionTitle")
        p_heading.setFont(QFont("Segoe UI", 11, QFont.Bold))
        pg.addWidget(p_heading, 0, 0, 1, 2)

        names = list(HOTKEY_OPTIONS.keys())
        self.cmb_start = QComboBox()
        self.cmb_start.addItems(names)
        self.cmb_start.setCurrentText(self.config.hotkey_start)
        self.cmb_start.currentIndexChanged.connect(self._sync)

        self.cmb_stop = QComboBox()
        self.cmb_stop.addItems(names)
        self.cmb_stop.setCurrentText(self.config.hotkey_stop)
        self.cmb_stop.currentIndexChanged.connect(self._sync)

        self.cmb_theme = QComboBox()
        self.cmb_theme.addItems(["Тёмная", "Светлая"])
        self.cmb_theme.currentIndexChanged.connect(self._apply_theme)

        self.cmb_accent = QComboBox()
        self.cmb_accent.addItems(["Синий", "Фиолетовый", "Бирюзовый"])
        self.cmb_accent.currentIndexChanged.connect(self._apply_theme)

        pg.addWidget(QLabel("Кнопка СТАРТ:"), 1, 0)
        pg.addWidget(self.cmb_start, 1, 1)
        pg.addWidget(QLabel("Кнопка СТОП:"), 2, 0)
        pg.addWidget(self.cmb_stop, 2, 1)
        pg.addWidget(QLabel("Тема:"), 3, 0)
        pg.addWidget(self.cmb_theme, 3, 1)
        pg.addWidget(QLabel("Акцент:"), 4, 0)
        pg.addWidget(self.cmb_accent, 4, 1)
        root.addWidget(pref)

        self.btn_toggle = QPushButton(f"Старт ({self.config.hotkey_start})")
        self.btn_toggle.setObjectName("PrimaryBtn")
        self.btn_toggle.setMinimumHeight(42)
        self.btn_toggle.clicked.connect(self._toggle)
        root.addWidget(self.btn_toggle)

        self.lbl_hint = QLabel(
            f"Старт: {self.config.hotkey_start} • Стоп: {self.config.hotkey_stop} • Выход: F9"
        )
        self.lbl_hint.setObjectName("Muted")
        self.lbl_hint.setAlignment(Qt.AlignCenter)
        root.addWidget(self.lbl_hint)

        self._sync()

    def _sync(self):
        draft = self.config.snapshot()
        draft.detect_dialogue_ui = self.chk_detect.isChecked()
        draft.stop_on_choices = self.chk_choices.isChecked()
        draft.base_delay_ms = self.spin_delay.value()
        draft.jitter_ms = self.spin_jitter.value()
        draft.hold_ms = self.spin_hold.value()
        draft.max_presses_per_min = self.spin_rate.value()
        draft.start_countdown_sec = self.spin_countdown.value()
        draft.hotkey_start = self.cmb_start.currentText()
        draft.hotkey_stop = self.cmb_stop.currentText()
        self.config.update_from(draft)
        worker = getattr(self, "worker", None)
        if worker is None or not worker.running:
            self.btn_toggle.setText(f"Старт ({draft.hotkey_start})")
            self.lbl_status.setText(f"На паузе (жми {draft.hotkey_start})")
        self.lbl_hint.setText(
            f"Старт: {draft.hotkey_start} • Стоп: {draft.hotkey_stop} • Выход: F9"
        )

    def _toggle(self):
        if self.worker.running:
            self.worker.set_active(False, play_cue=True)
        else:
            self.worker.set_active(True, play_cue=True)

    def _on_active_changed(self, active: bool):
        snap = self.config.snapshot()
        if active:
            self.session_start = time.monotonic()
            self.btn_toggle.setText(f"РАБОТАЕТ • Стоп: {snap.hotkey_stop}")
        else:
            self.session_start = None
            self._last_rest_left = 0.0
            self.btn_toggle.setText(f"Старт ({snap.hotkey_start})")
            self.lbl_status.setText(f"На паузе (жми {snap.hotkey_start})")
            self.lbl_meta.setText("Сессия: 00:00 • До отдыха: — • Нажатий: 0")

    def _on_status(self, text: str, rest_left: float):
        self.lbl_status.setText(text)
        self._last_rest_left = rest_left
        self._refresh_meta()

    def _refresh_meta(self):
        sec = int(time.monotonic() - self.session_start) if self.session_start else 0
        mm, ss = divmod(sec, 60)
        rest = f"{self._last_rest_left:.0f} с" if self.config.rest_every_sec > 0 else "выкл"
        self.lbl_meta.setText(
            f"Сессия: {mm:02d}:{ss:02d} • До отдыха: {rest} • Нажатий: {self.worker.presses_total}"
        )

    def _update_clock(self):
        if self.worker.running:
            self._refresh_meta()

    def _toggle_topmost(self):
        enabled = self.btn_topmost.isChecked()
        self.btn_topmost.setText("Поверх окон: ВКЛ" if enabled else "Поверх окон: ВЫКЛ")
        handle = self.windowHandle()
        if handle is not None:
            handle.setFlag(Qt.WindowStaysOnTopHint, enabled)
        else:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, enabled)
            self.show()

    def _apply_theme(self):
        accent_map = {0: "blue", 1: "violet", 2: "teal"}
        accent = accent_map.get(self.cmb_accent.currentIndex(), "blue")
        accent_hex, accent_hover, dark_pill, light_pill = ACCENTS[accent]
        if self.cmb_theme.currentIndex() == 0:
            bg, card, border, text, muted = "#131314", "#1E1F20", "#333537", "#E3E3E3", "#9AA0A6"
            pill_bg, sec_bg, btn_fg = dark_pill, "#282A2C", "#0B1426"
        else:
            bg, card, border, text, muted = "#F0F4F9", "#FFFFFF", "#DCE3EC", "#1F1F1F", "#5F6368"
            pill_bg, sec_bg, btn_fg = light_pill, "#E8EEF6", "#FFFFFF"
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background-color: {bg}; color: {text};
                font-family: "Segoe UI", sans-serif; font-size: 10pt;
            }}
            QFrame#Card {{
                background-color: {card}; border: 1px solid {border}; border-radius: 16px;
            }}
            QFrame#AccentCard {{
                background-color: {pill_bg}; border: 1px solid {accent_hex}; border-radius: 16px;
            }}
            QLabel#Muted {{ color: {muted}; }}
            QLabel#AccentText, QLabel#SectionTitle {{ color: {accent_hex}; }}
            QPushButton#PrimaryBtn {{
                background-color: {accent_hex}; color: {btn_fg};
                border: none; border-radius: 12px; font-weight: 700; padding: 8px 16px;
            }}
            QPushButton#PrimaryBtn:hover {{ background-color: {accent_hover}; }}
            QPushButton#ChipBtn {{
                background-color: {sec_bg}; color: {text};
                border: 1px solid {border}; border-radius: 10px; padding: 6px 12px;
            }}
            QPushButton#ChipBtn:checked {{
                background-color: {pill_bg}; border-color: {accent_hex};
                color: {accent_hex}; font-weight: 600;
            }}
            QCheckBox {{ spacing: 8px; }}
            QSpinBox, QDoubleSpinBox, QComboBox {{
                background-color: {sec_bg}; color: {text};
                border: 1px solid {border}; border-radius: 8px; padding: 5px 8px;
            }}
        """)

    def _exit_app(self):
        self.clock_timer.stop()
        self.close()
        QApplication.quit()

    def closeEvent(self, event):
        self.clock_timer.stop()
        self.worker.shutdown()
        self.worker.wait(1500)
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    win = SafeSkipperWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
