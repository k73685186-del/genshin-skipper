import os
import sys
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMainWindow, QPushButton, QSpinBox,
    QVBoxLayout, QWidget,
)
from config import ACCENTS, HOTKEY_OPTIONS, SOUND_MODES, SkipperConfig
from worker import SkipperWorker


def _resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


class SkipperWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GenshinSkipper • Auto-Skipper [F]")
        self.setMinimumWidth(460)

        icon_path = _resource_path("icon.ico")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        self.config = SkipperConfig()
        self.session_start: float | None = None
        self._last_rest_left: float = 0.0

        self._build_ui()
        self._apply_theme()

        self.worker = SkipperWorker(self.config)
        self.worker.status_changed.connect(self._on_worker_status)
        self.worker.hotkey_start.connect(self._on_started_ui)
        self.worker.hotkey_stop.connect(self._on_stopped_ui)
        self.worker.hotkey_exit.connect(self._exit_app)
        self.worker.start()

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_session_time)
        self.clock_timer.start(500)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QFrame()
        header.setObjectName("Card")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(16, 14, 16, 14)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        self.lbl_sparkle = QLabel("✦")
        self.lbl_sparkle.setObjectName("AccentText")
        self.lbl_sparkle.setFont(QFont("Segoe UI", 16, QFont.Bold))

        self.lbl_title = QLabel("Auto-Skipper [F]")
        self.lbl_title.setFont(QFont("Segoe UI", 15, QFont.Bold))
        title_row.addWidget(self.lbl_sparkle)
        title_row.addWidget(self.lbl_title)
        title_row.addStretch()

        self.lbl_subtitle = QLabel("WinAPI • распознавание диалога и настраиваемые бинды")
        self.lbl_subtitle.setObjectName("Muted")
        title_box.addLayout(title_row)
        title_box.addWidget(self.lbl_subtitle)

        self.btn_topmost = QPushButton("Поверх окон: ВЫКЛ")
        self.btn_topmost.setCheckable(True)
        self.btn_topmost.setObjectName("ChipBtn")
        self.btn_topmost.clicked.connect(self._toggle_topmost)

        h_layout.addLayout(title_box)
        h_layout.addStretch()
        h_layout.addWidget(self.btn_topmost)
        root.addWidget(header)

        stat_card = QFrame()
        stat_card.setObjectName("AccentCard")
        s_layout = QVBoxLayout(stat_card)
        s_layout.setContentsMargins(16, 14, 16, 14)
        s_layout.setSpacing(6)

        lbl_st_cap = QLabel("ТЕКУЩИЙ СТАТУС")
        lbl_st_cap.setObjectName("AccentCaption")
        lbl_st_cap.setFont(QFont("Segoe UI", 8, QFont.Bold))

        self.lbl_status = QLabel(f"На паузе (жми {self.config.hotkey_start})")
        self.lbl_status.setObjectName("AccentText")
        self.lbl_status.setFont(QFont("Segoe UI", 13, QFont.Bold))

        self.lbl_meta = QLabel("Сессия: 00:00 • До отдыха: —")
        self.lbl_meta.setObjectName("Muted")

        s_layout.addWidget(lbl_st_cap)
        s_layout.addWidget(self.lbl_status)
        s_layout.addWidget(self.lbl_meta)
        root.addWidget(stat_card)

        timing_card = QFrame()
        timing_card.setObjectName("Card")
        t_layout = QGridLayout(timing_card)
        t_layout.setContentsMargins(16, 14, 16, 14)
        t_layout.setHorizontalSpacing(12)
        t_layout.setVerticalSpacing(10)

        t_heading = QLabel("Ритм и имитация человека")
        t_heading.setObjectName("SectionTitle")
        t_heading.setFont(QFont("Segoe UI", 11, QFont.Bold))
        t_layout.addWidget(t_heading, 0, 0, 1, 2)

        self.chk_fast_mode = QCheckBox("Быстрый режим (55–85 мс, редкая пауза 80–120 мс)")
        self.chk_fast_mode.setChecked(self.config.fast_burst_mode)
        self.chk_fast_mode.toggled.connect(self._sync_config)
        t_layout.addWidget(self.chk_fast_mode, 1, 0, 1, 2)

        self.spin_delay = QSpinBox()
        self.spin_delay.setRange(40, 5000)
        self.spin_delay.setValue(self.config.base_delay_ms)
        self.spin_delay.setSuffix(" мс")
        self.spin_delay.valueChanged.connect(self._sync_config)

        self.spin_jitter = QSpinBox()
        self.spin_jitter.setRange(0, 1500)
        self.spin_jitter.setValue(self.config.jitter_ms)
        self.spin_jitter.setSuffix(" ±мс")
        self.spin_jitter.valueChanged.connect(self._sync_config)

        self.spin_hold = QSpinBox()
        self.spin_hold.setRange(15, 500)
        self.spin_hold.setValue(self.config.hold_ms)
        self.spin_hold.setSuffix(" мс")
        self.spin_hold.valueChanged.connect(self._sync_config)

        self.spin_rest_every = QSpinBox()
        self.spin_rest_every.setRange(0, 7200)
        self.spin_rest_every.setValue(self.config.rest_every_sec)
        self.spin_rest_every.setSuffix(" сек")
        self.spin_rest_every.valueChanged.connect(self._sync_config)

        self.spin_rest_dur = QDoubleSpinBox()
        self.spin_rest_dur.setRange(1.0, 600.0)
        self.spin_rest_dur.setSingleStep(1.0)
        self.spin_rest_dur.setValue(self.config.rest_duration_sec)
        self.spin_rest_dur.setSuffix(" сек")
        self.spin_rest_dur.valueChanged.connect(self._sync_config)

        rows = [
            ("Ручная задержка между F:", self.spin_delay),
            ("Случайное отклонение:", self.spin_jitter),
            ("Удержание клавиши F:", self.spin_hold),
            ("Отдых каждые (0 = выкл):", self.spin_rest_every),
            ("Длительность отдыха:", self.spin_rest_dur),
        ]
        for idx, (label_text, widget) in enumerate(rows, start=2):
            t_layout.addWidget(QLabel(label_text), idx, 0)
            t_layout.addWidget(widget, idx, 1)

        root.addWidget(timing_card)

        pref_card = QFrame()
        pref_card.setObjectName("Card")
        p_layout = QGridLayout(pref_card)
        p_layout.setContentsMargins(16, 14, 16, 14)
        p_layout.setHorizontalSpacing(12)
        p_layout.setVerticalSpacing(10)

        p_heading = QLabel("Управление, звук и оформление")
        p_heading.setObjectName("SectionTitle")
        p_heading.setFont(QFont("Segoe UI", 11, QFont.Bold))
        p_layout.addWidget(p_heading, 0, 0, 1, 2)

        self.chk_only_genshin = QCheckBox("Нажимать F только в окне Genshin Impact")
        self.chk_only_genshin.setChecked(self.config.only_when_genshin_active)
        self.chk_only_genshin.toggled.connect(self._sync_config)
        p_layout.addWidget(self.chk_only_genshin, 1, 0, 1, 2)

        self.chk_detect_dialogue = QCheckBox("Распознавать интерфейс диалога (не нажимать на записки)")
        self.chk_detect_dialogue.setChecked(self.config.detect_dialogue_ui)
        self.chk_detect_dialogue.toggled.connect(self._sync_config)
        p_layout.addWidget(self.chk_detect_dialogue, 2, 0, 1, 2)

        self.chk_choices = QCheckBox("Не останавливаться на выборе реплик")
        self.chk_choices.setChecked(self.config.keep_running_on_choices)
        self.chk_choices.toggled.connect(self._sync_config)
        p_layout.addWidget(self.chk_choices, 3, 0, 1, 2)

        self.chk_sound = QCheckBox("Звуковой сигнал при вкл/выкл")
        self.chk_sound.setChecked(self.config.sound_enabled)
        self.chk_sound.toggled.connect(self._sync_config)
        p_layout.addWidget(self.chk_sound, 4, 0, 1, 2)

        hotkey_names = list(HOTKEY_OPTIONS.keys())
        self.cmb_start_key = QComboBox()
        self.cmb_start_key.addItems(hotkey_names)
        self.cmb_start_key.setCurrentText(self.config.hotkey_start)
        self.cmb_start_key.currentIndexChanged.connect(self._on_hotkeys_changed)

        self.cmb_stop_key = QComboBox()
        self.cmb_stop_key.addItems(hotkey_names)
        self.cmb_stop_key.setCurrentText(self.config.hotkey_stop)
        self.cmb_stop_key.currentIndexChanged.connect(self._on_hotkeys_changed)

        self.cmb_sound_mode = QComboBox()
        self.cmb_sound_mode.addItems(list(SOUND_MODES.keys()))
        self.cmb_sound_mode.currentIndexChanged.connect(self._sync_config)

        self.cmb_theme = QComboBox()
        self.cmb_theme.addItems(["Тёмная", "Светлая"])
        self.cmb_theme.currentIndexChanged.connect(self._on_style_changed)

        self.cmb_accent = QComboBox()
        self.cmb_accent.addItems(["Синий", "Фиолетовый", "Бирюзовый"])
        self.cmb_accent.currentIndexChanged.connect(self._on_style_changed)

        p_layout.addWidget(QLabel("Кнопка СТАРТ:"), 5, 0)
        p_layout.addWidget(self.cmb_start_key, 5, 1)
        p_layout.addWidget(QLabel("Кнопка СТОП:"), 6, 0)
        p_layout.addWidget(self.cmb_stop_key, 6, 1)
        p_layout.addWidget(QLabel("Сигнал вкл/выкл:"), 7, 0)
        p_layout.addWidget(self.cmb_sound_mode, 7, 1)
        p_layout.addWidget(QLabel("Тема оформления:"), 8, 0)
        p_layout.addWidget(self.cmb_theme, 8, 1)
        p_layout.addWidget(QLabel("Акцентный цвет:"), 9, 0)
        p_layout.addWidget(self.cmb_accent, 9, 1)

        root.addWidget(pref_card)

        self.btn_toggle = QPushButton(f"Старт ({self.config.hotkey_start})")
        self.btn_toggle.setObjectName("PrimaryBtn")
        self.btn_toggle.setMinimumHeight(44)
        self.btn_toggle.clicked.connect(self._toggle_spam)
        root.addWidget(self.btn_toggle)

        self.lbl_hotkey_hint = QLabel(
            f"Старт: {self.config.hotkey_start} • Стоп: {self.config.hotkey_stop} • Выход: F9"
        )
        self.lbl_hotkey_hint.setObjectName("Muted")
        self.lbl_hotkey_hint.setAlignment(Qt.AlignCenter)
        root.addWidget(self.lbl_hotkey_hint)

        self._sync_config()

    def _sync_config(self):
        draft = self.config.snapshot()
        fast = self.chk_fast_mode.isChecked()
        draft.fast_burst_mode = fast
        self.spin_delay.setEnabled(not fast)
        self.spin_jitter.setEnabled(not fast)
        draft.base_delay_ms = self.spin_delay.value()
        draft.jitter_ms = self.spin_jitter.value()
        draft.hold_ms = self.spin_hold.value()
        draft.rest_every_sec = self.spin_rest_every.value()
        draft.rest_duration_sec = self.spin_rest_dur.value()
        draft.only_when_genshin_active = self.chk_only_genshin.isChecked()
        draft.detect_dialogue_ui = self.chk_detect_dialogue.isChecked()
        draft.keep_running_on_choices = self.chk_choices.isChecked()
        draft.sound_enabled = self.chk_sound.isChecked()
        draft.sound_mode = SOUND_MODES.get(self.cmb_sound_mode.currentText(), "beep")
        self.cmb_sound_mode.setEnabled(draft.sound_enabled)
        self.config.update_from(draft)

    def _on_hotkeys_changed(self):
        draft = self.config.snapshot()
        draft.hotkey_start = self.cmb_start_key.currentText()
        draft.hotkey_stop = self.cmb_stop_key.currentText()
        self.config.update_from(draft)
        self._refresh_hotkey_labels()

    def _refresh_hotkey_labels(self):
        snap = self.config.snapshot()
        start_name = snap.hotkey_start
        stop_name = snap.hotkey_stop
        if not self.worker.running_spam:
            self.btn_toggle.setText(f"Старт ({start_name})")
            self.lbl_status.setText(f"На паузе (жми {start_name})")
        else:
            self.btn_toggle.setText(f"РАБОТАЕТ • Стоп: {stop_name}")
        self.lbl_hotkey_hint.setText(f"Старт: {start_name} • Стоп: {stop_name} • Выход: F9")

    def _toggle_topmost(self):
        enabled = self.btn_topmost.isChecked()
        self.btn_topmost.setText("Поверх окон: ВКЛ" if enabled else "Поверх окон: ВЫКЛ")
        handle = self.windowHandle()
        if handle is not None:
            handle.setFlag(Qt.WindowStaysOnTopHint, enabled)
        else:
            self.setWindowFlag(Qt.WindowStaysOnTopHint, enabled)
            self.show()

    def _on_style_changed(self):
        draft = self.config.snapshot()
        draft.theme = "dark" if self.cmb_theme.currentIndex() == 0 else "light"
        accent_map = {0: "blue", 1: "violet", 2: "teal"}
        draft.accent = accent_map.get(self.cmb_accent.currentIndex(), "blue")
        self.config.update_from(draft)
        self._apply_theme()

    def _apply_theme(self):
        snap = self.config.snapshot()
        accent_hex, accent_hover, dark_pill, light_pill = ACCENTS[snap.accent]
        if snap.theme == "dark":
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
            QLabel#AccentText, QLabel#AccentCaption, QLabel#SectionTitle {{ color: {accent_hex}; }}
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
            QCheckBox::indicator {{
                width: 17px; height: 17px; border-radius: 5px;
                border: 1px solid {border}; background-color: {sec_bg};
            }}
            QCheckBox::indicator:checked {{
                background-color: {accent_hex}; border-color: {accent_hex};
            }}
            QSpinBox, QDoubleSpinBox, QComboBox {{
                background-color: {sec_bg}; color: {text};
                border: 1px solid {border}; border-radius: 8px; padding: 5px 8px;
            }}
            QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
                border: 1px solid {accent_hex};
            }}
        """)

    def _toggle_spam(self):
        if self.worker.running_spam:
            self.worker.set_spam_active(False, play_cue=True)
            self._on_stopped_ui()
        else:
            self.worker.set_spam_active(True, play_cue=True)
            self._on_started_ui()

    def _on_started_ui(self):
        snap = self.config.snapshot()
        self.session_start = time.monotonic()
        self.btn_toggle.setText(f"РАБОТАЕТ • Стоп: {snap.hotkey_stop}")
        self.lbl_status.setText("Активен (поиск / пропуск диалога)")

    def _on_stopped_ui(self):
        snap = self.config.snapshot()
        self.session_start = None
        self._last_rest_left = 0.0
        self.btn_toggle.setText(f"Старт ({snap.hotkey_start})")
        self.lbl_status.setText(f"На паузе (жми {snap.hotkey_start})")
        self.lbl_meta.setText("Сессия: 00:00 • До отдыха: —")

    def _on_worker_status(self, status: str, rest_left: float):
        self.lbl_status.setText(status)
        self._last_rest_left = rest_left
        sec_total = int(time.monotonic() - self.session_start) if self.session_start else 0
        mm, ss = divmod(sec_total, 60)
        rest_str = f"{rest_left:.0f} с" if self.spin_rest_every.value() > 0 else "выкл"
        self.lbl_meta.setText(f"Сессия: {mm:02d}:{ss:02d} • До отдыха: {rest_str}")

    def _update_session_time(self):
        if not self.worker.running_spam or self.session_start is None:
            return
        sec_total = int(time.monotonic() - self.session_start)
        mm, ss = divmod(sec_total, 60)
        rest_str = f"{self._last_rest_left:.0f} с" if self.spin_rest_every.value() > 0 else "выкл"
        self.lbl_meta.setText(f"Сессия: {mm:02d}:{ss:02d} • До отдыха: {rest_str}")

    def _exit_app(self):
        self.clock_timer.stop()
        self.close()
        QApplication.quit()

    def closeEvent(self, event):
        self.clock_timer.stop()
        self.worker.shutdown()
        self.worker.wait(1000)
        super().closeEvent(event)