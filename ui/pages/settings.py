from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout

class SettingsPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Sweep settings and hardware synchronization are configured in Control Panel."))
        self.setLayout(layout)
