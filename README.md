# ✦ GenshinSkipper

**Утилита для автоматического пропуска диалогов в Genshin Impact** — нажатие клавиши `F` с распознаванием интерфейса диалога, человеческим ритмом и щадящим для аккаунта режимом.

<p>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/PySide6-Qt%206-41CD52?logo=qt&logoColor=white" alt="PySide6">
  <img src="https://img.shields.io/badge/Платформа-Windows-0078D6?logo=windows&logoColor=white" alt="Windows">
  <a href="https://github.com/k73685186-del/genshin-skipper/releases/latest"><img src="https://img.shields.io/github/v/release/k73685186-del/genshin-skipper?label=release&color=8AB4F8" alt="Release"></a>
</p>

> ⚠️ **Дисклеймер.** Автоматизация ввода в онлайн-играх может нарушать правила игры. Используйте на свой страх и риск. Режим **Safe** снижает нагрузку и риск случайных действий, но не гарантирует отсутствие блокировки.

---

## 🚀 Скачать

Готовые сборки лежат в разделе **[Releases](https://github.com/k73685186-del/genshin-skipper/releases/latest)**:

| Файл | Что это |
|---|---|
| `GenshinSkipper.exe` | Основная версия: быстрый пропуск диалогов |
| `SafeSkipper.exe` | Щадящий режим: медленный «человеческий» ритм, лимиты и паузы |
| `GenshinSkipper.zip` | Архив с обеими сборками |

Запускайте от имени администратора, чтобы нажатия доходили до игры.

---

## ✨ Возможности

- ⌨️ **Гибкие бинды** — старт и стоп на боковые кнопки мыши, `F6–F10`, `Insert`, `Home`, `End`; выход по `F9`.
- 🧠 **Распознавание диалога** — нажатия только когда видна кнопка «Авто» в окне диалога; пауза на записках и выбор реплик.
- 🪟 **Проверка активного окна** — нажатия только когда Genshin Impact на переднем плане (определение по заголовку и имени процесса).
- 🎛️ **Настраиваемый ритм** — быстрый режим или ручные задержки, случайный разброс и удержание клавиши.
- 🛋️ **Перерывы** — отдых каждые N секунд работы заданной длительности.
- 🔔 **Звуковые сигналы** — выбор мелодии на старт/стоп.
- 🎨 **Оформление** — тёмная/светлая тема, три акцентных цвета, окно «поверх всех окон».
- 🛡️ **Безопасный аналог** — `SafeSkipper.exe` / папка `safe_analog/`: ограничения нажатий в минуту, длинные паузы, отсчёт перед стартом, пауза на выборе реплик.

---

## 🛡️ Основная версия vs Safe-режим

| | `GenshinSkipper` | `SafeSkipper` |
|---|---|---|
| Пропуск диалогов по `F` | ✅ | ✅ |
| Только в окне Genshin | ✅ | ✅ |
| Распознавание кнопки «Авто» | ✅ | ✅ |
| Пауза на выборе реплик | опционально | ✅ по умолчанию |
| Базовый ритм | 135 мс | 220 мс ± 120 мс |
| Длинные паузы | редко | 1.5–3.5 с каждые 18–32 нажатия |
| Лимит нажатий в минуту | — | 45 |
| Отдых | 300 с → 12 с | 180 с → 20 с |
| Отсчёт перед стартом | — | 2 с |

---

## 🖥️ Запуск из исходников

```bash
pip install PySide6
python main.py               # основная версия
python safe_analog/main.py   # щадящий режим
```

---

## 📦 Сборка в exe

**Основная версия:**

```bash
python -m PyInstaller --clean --onefile --noconsole --paths . ^
  --hidden-import ui --icon=icon.ico --add-data "icon.ico;." ^
  --name "GenshinSkipper" main.py
```

**Safe-версия:**

```bash
python -m PyInstaller --clean --onefile --noconsole --paths . ^
  --hidden-import config --hidden-import worker --hidden-import sound_cue ^
  --hidden-import safe_analog.safe_worker --icon=icon.ico --add-data "icon.ico;." ^
  --name "SafeSkipper" safe_analog/main.py
```

---

## 📁 Структура проекта

```
genshin_skipper/
├── main.py              # точка входа основной версии
├── ui.py                # интерфейс PySide6
├── worker.py            # WinAPI-логика: хоткеи, SendInput, распознавание диалога
├── config.py            # настройки, цвета, бинды
├── sound_cue.py         # звуковые сигналы
├── safe_analog/         # щадящий аналог (safe_worker.py, main.py)
└── dist/                # собранные exe
```

---

## 📄 Лицензия

Проект распространяется «как есть», без каких-либо гарантий.
