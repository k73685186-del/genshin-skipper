import threading
import winsound


def _play_sequence(notes: list[tuple[int, int]]) -> None:
    for freq, duration_ms in notes:
        try:
            winsound.Beep(freq, duration_ms)
        except RuntimeError:
            try:
                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass
            break


def play_toggle_cue(enabled: bool, mode: str = "beep") -> None:
    if mode == "radar":
        notes = [(1180, 55), (1560, 75)] if enabled else [(920, 60), (540, 95)]
    elif mode == "chime":
        notes = [(660, 55), (880, 55), (1175, 85)] if enabled else [(880, 55), (660, 55), (440, 90)]
    else:
        notes = [(1050, 75)] if enabled else [(520, 110)]

    threading.Thread(target=_play_sequence, args=(notes,), daemon=True).start()