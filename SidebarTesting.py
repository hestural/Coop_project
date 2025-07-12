from PySide6.QtWidgets import (
    QApplication, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QFrame, QLabel, QSizePolicy
)
from PySide6.QtGui import QIcon
from PySide6.QtCore import Qt, QPropertyAnimation, QSize
import sys

class Sidebar(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame {
                background-color: #4080FF;
                border-radius: 20px;
            }
        """)
        self.setFixedWidth(120)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 20, 0, 20)
        self.icon_label = QLabel()
        self.icon_label.setPixmap(QIcon.fromTheme("folder").pixmap(24, 24))
        self.text_label = QLabel("Sidebar")
        self.text_label.setStyleSheet("color: white; font-weight: bold;")
        self.layout.addWidget(self.icon_label, alignment=Qt.AlignHCenter)
        self.layout.addWidget(self.text_label, alignment=Qt.AlignHCenter)
        self.layout.addStretch()

    def set_collapsed(self, collapsed):
        if collapsed:
            self.text_label.hide()
            self.setFixedWidth(40)
        else:
            self.text_label.show()
            self.setFixedWidth(120)

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Floating Animated Sidebar")
        self.setStyleSheet("background:#2e3440;")
        self.sidebar_margin = 15
        self.sidebar_expanded_width = 120
        self.sidebar_collapsed_width = 40

        # Main Layouts
        main_layout = QVBoxLayout(self)
        top_bar = QHBoxLayout()
        self.toggle_btn = QPushButton("☰")
        self.toggle_btn.setFixedSize(32, 32)
        self.toggle_btn.setStyleSheet("""
            QPushButton { border: none; background: #444a5a; color: white; border-radius: 16px; }
            QPushButton:hover { background: #586080; }
        """)
        top_bar.addWidget(self.toggle_btn)
        top_bar.addStretch()
        main_layout.addLayout(top_bar)

        # Content Layout
        self.content_layout = QHBoxLayout()
        self.content_layout.setContentsMargins(self.sidebar_margin, 0, 0, 0)
        main_layout.addLayout(self.content_layout, 1)

        # Sidebar
        self.sidebar = Sidebar()
        self.content_layout.addWidget(self.sidebar)
        self.content_layout.setAlignment(self.sidebar, Qt.AlignLeft | Qt.AlignVCenter)

        # Main Content
        self.content = QLabel("Main content area")
        self.content.setStyleSheet("color:white;font-size:18px;")
        self.content.setAlignment(Qt.AlignCenter)
        self.content_layout.addWidget(self.content, 1)

        # State and Animation
        self.collapsed = False
        self.anim = QPropertyAnimation(self.sidebar, b"minimumWidth")
        self.anim.setDuration(220)

        self.toggle_btn.clicked.connect(self.toggle_sidebar)

    def toggle_sidebar(self):
        self.anim.stop()
        if self.collapsed:
            self.anim.setStartValue(self.sidebar_collapsed_width)
            self.anim.setEndValue(self.sidebar_expanded_width)
        else:
            self.anim.setStartValue(self.sidebar_expanded_width)
            self.anim.setEndValue(self.sidebar_collapsed_width)
        self.anim.start()
        self.sidebar.set_collapsed(not self.collapsed)
        self.collapsed = not self.collapsed

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.resize(420, 260)
    win.show()
    sys.exit(app.exec())
