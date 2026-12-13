from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QPushButton, QLabel, QSizePolicy, QGridLayout
from PySide6.QtCore import Qt
from ui.pages.plot_card import PlotCard
from Backend.Features.flowlayout import FlowLayout
import json
import os

class RealTimePlotPage(QWidget):
    STATE_FILE = "plot_state.json"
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
        self.restoring = True
        self.restore_plot_state()
        self.restoring = False

    def add_plot_card(self, file_path, x=None, y=None):
        card = PlotCard(file_path, remove_callback=self.remove_card, x_init=x, y_init=y)
        card.changed.connect(self.save_plot_state)
        self.cards_layout.addWidget(card)
        self.cards.append(card)
        self.save_plot_state()

    def remove_card(self, card):
        self.cards_layout.removeWidget(card)
        card.setParent(None)
        self.cards.remove(card)
        self.save_plot_state()

    def clear_all(self):
        for card in self.cards[:]:
            self.remove_card(card)

    def save_plot_state(self):
        """Saves info about all open plot cards to disk."""
        if self.restoring:
            return
        state = []
        for card in self.cards:
            state.append({
                "filepath": card.file_path,
                "x": card.xbox.currentText() if hasattr(card, "xbox") else None,
                "y": card.ybox.currentText() if hasattr(card, "ybox") else None,
            })
        try:
            with open(self.STATE_FILE, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            print("Error saving plot state:", e)

    def restore_plot_state(self):
        """Restores plot cards from last session."""
        if not os.path.exists(self.STATE_FILE):
            return
        try:
            with open(self.STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            for entry in state:
                self.add_plot_card(entry["filepath"], x=entry.get("x"), y=entry.get("y"))
        except Exception as e:
            print("Error restoring plot state:", e)
