from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow
import sys

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ElectroLab Suite")
    app.setApplicationDisplayName("ElectroLab Suite")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
