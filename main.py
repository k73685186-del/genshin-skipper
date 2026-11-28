import sys
from PySide6.QtWidgets import QApplication
from ui import SkipperWindow


def main():
    app = QApplication(sys.argv)
    win = SkipperWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()