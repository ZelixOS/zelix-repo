import sys
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from ui.main_window import MainWindow
from utils.language_support import apply_qt_language
from utils.translations import Translator
from ui.theme_support import is_dark, light_css

def main():
    app = QApplication(sys.argv)
    apply_qt_language(Translator._preference.language)

    # Load stylesheet and keep its source for live desktop theme changes.
    style_path = os.path.join(os.path.dirname(__file__), "ui", "styles.qss")
    light_path = os.path.join(os.path.dirname(__file__), "ui", "styles-light.qss")
    dark_style = ""
    light_overrides = ""
    try:
        if os.path.exists(style_path):
            with open(style_path, "r", encoding="utf-8") as f:
                dark_style = f.read()
        if os.path.exists(light_path):
            with open(light_path, "r", encoding="utf-8") as f:
                light_overrides = f.read()
    except (OSError, PermissionError) as e:
        print(f"[Warning] Could not load stylesheet: {e}")

    def refresh_style(*_args):
        if dark_style:
            app.setStyleSheet(dark_style if is_dark() else light_css(dark_style) + light_overrides)

    refresh_style()
    app.styleHints().colorSchemeChanged.connect(refresh_style)
    app.paletteChanged.connect(lambda: refresh_style()
                               if app.styleHints().colorScheme() == Qt.ColorScheme.Unknown else None)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
