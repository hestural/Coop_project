from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QFileDialog, QLabel, QToolBar, QFrame, QMessageBox
)
from PySide6.QtGui import QIcon, QFont
from PySide6.QtCore import Qt, QSize, Signal
import sys, os

class FileExplorerPage(QWidget):
    plot_requested = Signal(str)
    def __init__(self, data_folder="data"):
        super().__init__()
        self.data_folder = os.path.abspath(data_folder)
        self.setFont(QFont("Segoe UI", 11))
        self.setStyleSheet("""
            QWidget { background: #181828; color: #eee; }
            QToolBar { background: transparent; padding: 0 8px; spacing: 12px; }
            QListWidget {
                background: #202032;
                border: none;
                padding: 8px;
                border-radius: 16px;
            }
            QListWidget::item {
                border-radius: 12px;
                margin: 6px 0;
                padding: 0;
                font-size: 15px;
                color: #ccc;
            }
            QPushButton {
                background: none;
                border: none;
                padding: 4px 6px;
                border-radius: 7px;
            }
            QToolTip {
                color: white;
                background-color: #353556;
                border: 1px solid #444466;
                padding: 6px;
                font-size: 13px;
                border-radius: 6px;
            }
            QPushButton:hover { background: #2e2e46; }
        """)
        self.init_ui()
        self.refresh_file_list()

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(18)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # Toolbar for folder selection
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setFloatable(False)
        toolbar.setIconSize(QSize(18, 18))
        folder_btn = QPushButton(QIcon(self.resource_path("ui/pages/assets/files.svg")), "")
        folder_btn.setToolTip("Select folder")
        folder_btn.clicked.connect(self.select_folder)
        self.folder_label = QLabel(self.data_folder)
        self.folder_label.setStyleSheet("color:#aaa; font-size:13px; padding:2px 8px;")
        toolbar.addWidget(folder_btn)
        toolbar.addWidget(QLabel("Current Folder:"))
        toolbar.addWidget(self.folder_label)
        toolbar.addSeparator()
        toolbar.addWidget(QLabel("CSV & Excel Files"))
        main_layout.addWidget(toolbar)

        # File list
        self.file_list = QListWidget()
        self.file_list.setSpacing(3)
        self.file_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.file_list.setSelectionMode(QListWidget.NoSelection)
        self.file_list.setFocusPolicy(Qt.NoFocus)
        main_layout.addWidget(self.file_list, 1)

    def resource_path(self, relative_path):
        """兼容 PyInstaller 打包后的资源路径"""
        if hasattr(sys, '_MEIPASS'):
            return os.path.join(sys._MEIPASS, relative_path)
        return os.path.join(os.path.abspath("."), relative_path)
    
    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select data folder", self.data_folder)
        if folder:
            self.data_folder = folder
            self.folder_label.setText(self.data_folder)
            self.refresh_file_list()

    def refresh_file_list(self):
        self.file_list.clear()
        if not os.path.exists(self.data_folder):
            os.makedirs(self.data_folder)
        files = [f for f in os.listdir(self.data_folder)
                if f.endswith(('.csv', '.xlsx', '.xls'))]
        for fname in files:
            item = QListWidgetItem()
            file_widget = FileItemWidget(
                os.path.join(self.data_folder, fname),
                open_callback=self.open_file,
                plot_callback=self.plot_file,
                ai_callback=self.ai_file,
                delete_callback=self.delete_file
            )
            item.setSizeHint(file_widget.sizeHint())
            self.file_list.addItem(item)
            self.file_list.setItemWidget(item, file_widget)

        spacer = QListWidgetItem()
        spacer.setFlags(Qt.NoItemFlags)
        spacer.setSizeHint(QSize(0, 20))
        self.file_list.addItem(spacer)

    def open_file(self, filepath):
        import subprocess, platform
        if platform.system() == "Windows":
            os.startfile(filepath)
        elif platform.system() == "Darwin":
            subprocess.call(["open", filepath])
        else:
            subprocess.call(["xdg-open", filepath])

    def plot_file(self, filepath):
        print("Plotting file:", filepath)
        self.plot_requested.emit(filepath)

    def ai_file(self, filepath):
        print("AI analyzing file:", filepath)

    def delete_file(self, filepath):
        resp = QMessageBox.question(self, "Delete File",
            f"Are you sure you want to delete:\n{os.path.basename(filepath)}?",
            QMessageBox.Yes | QMessageBox.No)
        if resp == QMessageBox.Yes:
            os.remove(filepath)
            self.refresh_file_list()


class FileItemWidget(QFrame):
    def __init__(self, filepath, open_callback, plot_callback, ai_callback, delete_callback):
        super().__init__()
        self.filepath = filepath
        self.setMinimumHeight(44)
        self.setMaximumHeight(44)
        self.setStyleSheet("background:transparent;")
        self._hover = False

        lay = QHBoxLayout(self)
        lay.setContentsMargins(7, 1, 7, 1)
        lay.setSpacing(12)

        # icon
        ext = os.path.splitext(filepath)[1].lower()
        if ext in [".xls", ".xlsx"]:
            icon = QIcon(self.resource_path("ui/pages/assets/excel.svg"))
        else:
            icon = QIcon(self.resource_path("ui/pages/assets/csv.svg"))
        icon_lbl = QLabel()
        icon_lbl.setPixmap(icon.pixmap(22, 22))
        lay.addWidget(icon_lbl)

        # name
        name_lbl = QLabel(os.path.basename(filepath))
        name_lbl.setStyleSheet("font-weight:bold; color:#eee;")
        lay.addWidget(name_lbl, 1)

        # buttons
        btn_plot = QPushButton(QIcon(self.resource_path("ui/pages/assets/plot.svg")), "")
        btn_plot.setToolTip("Plot this file")
        btn_plot.setIconSize(QSize(18, 18))
        btn_plot.clicked.connect(lambda _: plot_callback(filepath))

        btn_open = QPushButton(QIcon(self.resource_path("ui/pages/assets/open.svg")), "")
        btn_open.setToolTip("Open in Excel/Default")
        btn_open.setIconSize(QSize(18, 18))
        btn_open.clicked.connect(lambda _: open_callback(filepath))

        btn_ai = QPushButton(QIcon(self.resource_path("ui/pages/assets/ai.svg")), "")
        btn_ai.setToolTip("Send to AI area")
        btn_ai.setIconSize(QSize(18, 18))
        btn_ai.setHidden(True)

        btn_del = QPushButton(QIcon(self.resource_path("ui/pages/assets/delete.svg")), "")
        btn_del.setToolTip("Delete file")
        btn_del.setIconSize(QSize(18, 18))
        btn_del.clicked.connect(lambda _: delete_callback(filepath))

        for b in [btn_plot, btn_open, btn_ai, btn_del]:
            b.setFixedWidth(24)
            lay.addWidget(b)

        lay.addStretch()

    def resource_path(self, relative_path):
        """兼容 PyInstaller 打包后的资源路径"""
        if hasattr(sys, '_MEIPASS'):
            return os.path.join(sys._MEIPASS, relative_path)
        return os.path.join(os.path.abspath("."), relative_path)
    
    # hover effect
    def enterEvent(self, event):
        self._hover = True
        self.setStyleSheet("background: #353556; border-radius: 12px;")
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.setStyleSheet("background: transparent; border-radius: 12px;")
        super().leaveEvent(event)
