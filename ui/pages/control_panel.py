from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout

class ControlPanelPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Control Panel"))
        self.setLayout(layout)
