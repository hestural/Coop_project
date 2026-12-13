from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QStackedWidget, QSizePolicy, QFrame
)
from PySide6.QtGui import QIcon, QFont
from PySide6.QtCore import Qt, QTimer, QDateTime, QPropertyAnimation, QSize, QPoint, Signal
import qtawesome as qta
import sys, os


from ui.pages.dashboard import DashboardPage
from ui.pages.control_panel import ControlPanelPage
from ui.pages.real_time_plot import RealTimePlotPage
from ui.pages.settings import SettingsPage
from ui.pages.fileexplorer import FileExplorerPage
from ui.pages.multiplexer import SerialMonitorPage
from ui.pages.runner import ProtocolRunnerPage

class Sidebar(QFrame):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame {
                background-color: #202020;
                border-right: 1px solid #2c2c2c;
                border-radius: 20px;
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
        self.labels = ["Control Panel", "Multiplexer", "Real-Time Plot", "File Explorer", "Settings"]
        # self.labels = ["Dashboard", "Control Panel", "Multiplexer", "Real-Time Plot", "File Explorer", "Settings"]
        icon_paths = [
            self.resource_path("ui/pages/assets/panel.svg"),
            self.resource_path("ui/pages/assets/multiple.svg"),
            self.resource_path("ui/pages/assets/plot.svg"),
            self.resource_path("ui/pages/assets/files.svg"),
            self.resource_path("ui/pages/assets/settings.svg")
        ]
        
        # icon_paths = [
        #     "ui/pages/assets/dashboard.svg",
        #     "ui/pages/assets/panel.svg",
        #     "ui/pages/assets/multiple.svg",
        #     "ui/pages/assets/plot.svg",
        #     "ui/pages/assets/files.svg",
        #     "ui/pages/assets/settings.svg"
        # ]
        for label, icon_path in zip(self.labels, icon_paths):
            btn = QPushButton(label)
            btn.setIcon(QIcon(icon_path))
            btn.setIconSize(QSize(32, 32))
            btn.setCursor(Qt.PointingHandCursor)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self.layout.addWidget(btn)
            self.buttons.append(btn)

        self.layout.addStretch()

    def resource_path(self, relative_path):
        """兼容 PyInstaller 打包后的资源路径"""
        if hasattr(sys, '_MEIPASS'):
            return os.path.join(sys._MEIPASS, relative_path)
        return os.path.join(os.path.abspath("."), relative_path)

    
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

class DraggableTopBar(QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._drag_active = False
        self._drag_position = QPoint()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_active = True
            self._drag_position = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_active and event.buttons() & Qt.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_active = False
        event.accept()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowTitle("ElectroLab Suite")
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
        self.top_bar = DraggableTopBar()
        self.top_bar.setObjectName("TopBar")
        self.top_bar.setFixedHeight(60)
        top_bar_layout = QHBoxLayout(self.top_bar)
        top_bar_layout.setContentsMargins(20, 0, 20, 0)
        top_bar_layout.setSpacing(10)
        self.menu_button = QPushButton("☰")
        self.menu_button.setFixedSize(40, 40)
        self.menu_button.setObjectName("MenuButton")
        self.title_label = QLabel("ElectroLab Suite")
        self.title_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        
        # Window control buttons
        self.min_btn = QPushButton()
        self.min_btn.setIcon(qta.icon('fa5s.window-minimize', color = '#ffffff'))
        self.min_btn.setIconSize(QSize(15, 15))
        
        self.max_btn = QPushButton()
        self.max_btn.setIcon(qta.icon('fa5s.window-maximize', color = '#ffffff'))
        self.max_btn.setIconSize(QSize(15, 15))
        
        self.close_btn = QPushButton()
        self.close_btn.setIcon(qta.icon('fa5s.times', color = '#ffffff'))
        self.close_btn.setIconSize(QSize(15, 15))
        
        for btn in [self.min_btn, self.max_btn, self.close_btn]:
            btn.setFixedSize(36, 36)
            btn.setStyleSheet("background: none; color: white; border: none; font-size: 18px;")
            btn.setCursor(Qt.PointingHandCursor)
        
        top_bar_layout.addWidget(self.menu_button)
        top_bar_layout.addWidget(self.title_label)
        
        top_bar_layout.addStretch()
        self.datetime_label = QLabel()
        top_bar_layout.addWidget(self.datetime_label, alignment=Qt.AlignHCenter)
        top_bar_layout.addStretch()
        self.current_block_label = QLabel("Block: --")
        top_bar_layout.addWidget(self.current_block_label, alignment=Qt.AlignHCenter)
        top_bar_layout.addStretch()
        top_bar_layout.addWidget(self.min_btn)
        top_bar_layout.addWidget(self.max_btn)
        top_bar_layout.addWidget(self.close_btn)

        self.update_time()
        timer = QTimer(self)
        timer.timeout.connect(self.update_time)
        timer.start(1000)
        self.main_layout.addWidget(self.top_bar)

        # Main content area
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
        # self.dashboard_page = DashboardPage()
        self.control_panel_page = ProtocolRunnerPage()
        self.mutiplexer = SerialMonitorPage()
        self.real_time_plot_page = RealTimePlotPage()
        self.settings_page = SettingsPage()
        for page in (self.control_panel_page, self.mutiplexer):
            page.block_changed.connect(self.display_block)
        self.fileexploer_page = FileExplorerPage()
        
        # Testing the connect
        self.fileexploer_page.plot_requested.connect(self.real_time_plot_page.add_plot_card)
        
        # self.stack.addWidget(self.dashboard_page)
        self.stack.addWidget(self.control_panel_page)
        self.stack.addWidget(self.mutiplexer)
        self.stack.addWidget(self.real_time_plot_page)
        self.stack.addWidget(self.fileexploer_page)
        self.stack.addWidget(self.settings_page)
        # self.stack.setCurrentWidget(self.dashboard_page)
        self.stack.setCurrentWidget(self.control_panel_page)
        self.content_layout.addWidget(self.stack, 1)

        # Make it possible to switch between pages
        # for idx, btn in enumerate(self.sidebar.buttons):
        #     btn.clicked.connect(lambda checked, i=idx: self.stack.setCurrentIndex(i))
        for idx, btn in enumerate(self.sidebar.buttons):
            btn.clicked.connect(self.make_page_switcher(idx, self.stack))
        # window control buttons
        self.close_btn.clicked.connect(self.close)
        self.min_btn.clicked.connect(self.showMinimized)
        self.max_btn.clicked.connect(lambda _: self.showMaximized() if not self.isMaximized() else self.showNormal())
        
        # Add the content widget to the main layout (after TopBar)
        self.main_layout.addWidget(self.content_widget)

    def display_block(self, block):
        self.current_block_label.setText(f"Block: {block}")

    def closeEvent(self, event):
        worker = self.control_panel_page.worker
        if worker and worker.isRunning():
            event.ignore()
            self.setEnabled(False)
            self.title_label.setText("Finishing current measurement before closing…")
            worker.stop()
            QTimer.singleShot(150, self.close)
            return
        if self.mutiplexer.reader_thread or self.mutiplexer.ser:
            self.mutiplexer.disconnect_serial()
        event.accept()

    def make_page_switcher(self, index, stack):
        return lambda checked=False: stack.setCurrentIndex(index)
    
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
