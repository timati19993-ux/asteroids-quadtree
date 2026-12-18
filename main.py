"""Запуск игры «Астероиды» командой `python main.py`."""

import sys

from PyQt6.QtWidgets import QApplication

from asteroid_field.main_window import MainWindow


STYLE = """
QWidget { font-family: 'Segoe UI', sans-serif; font-size: 14px; color: #1e2735; }
QFrame#sidebar { background: #f7f9fb; border-right: 1px solid #dce3ea; }
QFrame#result { background: #ffffff; border: 1px solid #dce3ea; border-radius: 8px; }
QLabel#title { font-size: 24px; font-weight: bold; padding-bottom: 9px; }
QLabel#field { font-weight: bold; color: #263a50; padding-top: 4px; }
QLabel#muted { color: #4d6071; font-size: 13px; }
QLabel#status { color: #355366; }
QLabel#resultName { color: #15493e; font-weight: bold; font-size: 16px; }
QComboBox, QPushButton, QSpinBox, QDoubleSpinBox {
    min-height: 34px; padding: 1px 9px; border: 1px solid #bac8d3;
    border-radius: 6px; background: #ffffff;
}
QPushButton:hover { background: #e8eff4; }
QPushButton:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 2px solid #20777b;
}
QPushButton#primary { background: #12665e; border-color: #12665e; color: white; font-weight: bold; }
QPushButton#primary:hover { background: #0b544d; }
QPushButton#primary:focus { border: 2px solid #0a3030; }
QPushButton:disabled, QPushButton#primary:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {
    background: #eaf0f3; border: 1px solid #d6dee5; color: #687988;
}
QCheckBox { spacing: 8px; }
"""


def main() -> int:
    """Создаёт приложение Qt и запускает цикл событий до закрытия окна."""
    app = QApplication(sys.argv)
    app.setApplicationName("AsteroidField")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())