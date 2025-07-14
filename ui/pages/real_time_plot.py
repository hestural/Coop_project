from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QPushButton, QLabel, QSizePolicy, QGridLayout
from PySide6.QtCore import Qt
from ui.pages.plot_card import PlotCard
from Backend.Features.flowlayout import FlowLayout

class RealTimePlotPage(QWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QWidget { background: #181828; }
            QPushButton {
                background: #353556;
                color: #fff;
                border-radius: 8px;
                font-size: 13px;
                padding: 5px 6px;
            }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        self.header = QHBoxLayout()
        self.header.addWidget(QLabel("<b>Active Plots</b>"))
        clear_btn = QPushButton("Clear All")
        clear_btn.clicked.connect(self.clear_all)
        self.header.addStretch()
        self.header.addWidget(clear_btn)
        lay.addLayout(self.header)

        # Card
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.inner = QWidget()
        self.cards_layout = FlowLayout(self.inner)
        # self.cards_layout.setSpacing(18)
        # self.cards_layout.setContentsMargins(6, 10, 6, 10)
        self.scroll.setWidget(self.inner)
        lay.addWidget(self.scroll, 1)

        self.cards = []

    def add_plot_card(self, file_path):
        card = PlotCard(file_path, remove_callback=self.remove_card)
        self.cards_layout.addWidget(card)
        self.cards.append(card)

    def remove_card(self, card):
        self.cards_layout.removeWidget(card)
        card.setParent(None)
        self.cards.remove(card)


    def clear_all(self):
        for card in self.cards[:]:
            self.remove_card(card)
