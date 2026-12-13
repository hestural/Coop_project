from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
import sys

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ElectroLab Suite")
    app.setApplicationDisplayName("ElectroLab Suite")
    window = MainWindow()
    if sys.argv[1:] == ["--smoke-test"]:
        from ui.pages.runner import build_swv_method
        build_swv_method(100, 0.01, "100uA", "100nA", "1uA", -0.5, 2, -0.5, 0.5, .001, True)
        window.close()
        return
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
