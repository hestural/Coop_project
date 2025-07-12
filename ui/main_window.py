from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QStackedWidget, QSizePolicy, QFrame
)
from PySide6.QtGui import QIcon, QFont
from PySide6.QtCore import Qt, QTimer, QDateTime, QPropertyAnimation, QSize
from ui.pages.dashboard import DashboardPage
from ui.pages.control_panel import ControlPanelPage
from ui.pages.real_time_plot import RealTimePlotPage
from ui.pages.settings import SettingsPage

class Sidebar(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame {
                background-color: #202020;
                border-right: 1px solid #2c2c2c;
            }
            QPushButton {
                color: white;
                text-align: left;
                font-size: 14px;
                padding: 10px;
                border: none;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #2c2c38;
            }
        """)
        self.setMinimumWidth(120)
        self.setMaximumWidth(9999)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 20, 0, 20)

        self.buttons = []
        self.labels = ["Dashboard", "Control Panel", "Real-Time Plot", "Settings"]
        icon_paths = [
            "ui/pages/assets/dashboard.svg",
            "ui/pages/assets/panel.svg",
            "ui/pages/assets/plot.svg",
            "ui/pages/assets/settings.svg"
        ]
        for label, icon_path in zip(self.labels, icon_paths):
            btn = QPushButton(label)
            btn.setIcon(QIcon(icon_path))
            btn.setIconSize(QSize(32, 32))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.layout.addWidget(btn)
            self.buttons.append(btn)

        self.layout.addStretch()

    def set_collapsed(self, collapsed):
        if collapsed:
            for btn in self.buttons:
                btn.setText("")
                btn.setFixedWidth(54)
            self.setMinimumWidth(54)
            self.setMaximumWidth(54)
        else:
            for i, btn in enumerate(self.buttons):
                btn.setText(self.labels[i])
                btn.setFixedWidth(16777215)
            self.setMinimumWidth(120)
            self.setMaximumWidth(16777215)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Electrochem Application")
        self.setGeometry(100, 100, 1280, 700)
        self.sidebar_margin = 15
        self.sidebar_expanded_width = 120
        self.sidebar_collapsed_width = 40
        self.init_ui()
        self.apply_styles()

    def init_ui(self):
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Top Bar
        self.top_bar = QWidget()
        self.top_bar.setObjectName("TopBar")
        self.top_bar.setFixedHeight(60)
        top_bar_layout = QHBoxLayout(self.top_bar)
        top_bar_layout.setContentsMargins(20, 0, 20, 0)
        top_bar_layout.setSpacing(10)
        self.menu_button = QPushButton("☰")
        self.menu_button.setFixedSize(40, 40)
        self.menu_button.setObjectName("MenuButton")
        self.title_label = QLabel("Dashboard")
        self.title_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        top_bar_layout.addWidget(self.menu_button)
        top_bar_layout.addWidget(self.title_label)
        top_bar_layout.addStretch()
        self.datetime_label = QLabel()
        top_bar_layout.addWidget(self.datetime_label)
        self.update_time()
        timer = QTimer(self)
        timer.timeout.connect(self.update_time)
        timer.start(1000)
        self.main_layout.addWidget(self.top_bar)

        # --- Main content area as a QWidget with its own layout ---
        self.content_widget = QWidget()
        self.content_layout = QHBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(self.sidebar_margin, 10, 0, 20)
        self.content_layout.setSpacing(0)

        # Sidebar
        self.sidebar = Sidebar()
        self.content_layout.addWidget(self.sidebar)
        self.content_layout.setAlignment(self.sidebar, Qt.AlignLeft)

        # Animation
        self.collapsed = False
        self.anim = QPropertyAnimation(self.sidebar, b"minimumWidth")
        self.anim.setDuration(220)
        self.menu_button.clicked.connect(self.toggle_sidebar)

        # Stacked Pages
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.control_panel_page = ControlPanelPage()
        self.real_time_plot_page = RealTimePlotPage()
        self.settings_page = SettingsPage()
        self.stack.addWidget(self.dashboard_page)
        self.stack.addWidget(self.control_panel_page)
        self.stack.addWidget(self.real_time_plot_page)
        self.stack.addWidget(self.settings_page)
        self.stack.setCurrentWidget(self.dashboard_page)
        self.content_layout.addWidget(self.stack, 1)

        # Make it possible to switch between pages
        for idx, btn in enumerate(self.sidebar.buttons):
            btn.clicked.connect(lambda checked, i=idx: self.stack.setCurrentIndex(i))
            
        # Add the content widget to the main layout (after TopBar)
        self.main_layout.addWidget(self.content_widget)

    def update_time(self):
        now = QDateTime.currentDateTime()
        self.datetime_label.setText(now.toString("hh:mm • MMM d"))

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

    def apply_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #121212;
            }
            #TopBar {
                background-color: #1e1e1e;
                color: white;
            }
            QLabel {
                color: white;
            }
            QListWidget::item {
                padding: 12px;
                margin: 4px;
                border-radius: 8px;
                color: #ccc;
            }
            QListWidget::item:selected {
                background-color: #3a3f44;
                color: white;
            }
            #MenuButton {
                background-color: #333;
                border: none;
                color: white;
                font-size: 18px;
                border-radius: 6px;
            }
            #MenuButton:hover {
                background-color: #444;
            }
        """)