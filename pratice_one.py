import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QListWidget, QListWidgetItem, QTableWidget,
    QTableWidgetItem, QSizePolicy
)
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtCore import Qt
import pyqtgraph as pg
import qtawesome as qta

# --- Reusable Card Widget ---
class StatCard(QFrame):
    def __init__(self, icon, label, value, color="#7DF57D"):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setObjectName("StatCard")
        self.setStyleSheet(f"""
            QFrame#StatCard {{
                background-color: #23232E;
                border-radius: 20px;
                padding: 20px;
                min-width: 150px;
                max-width: 200px;
            }}
        """)
        layout = QVBoxLayout(self)
        icon_label = QLabel()
        icon_label.setPixmap(qta.icon(icon, color=color).pixmap(32, 32))
        icon_label.setAlignment(Qt.AlignLeft)
        value_label = QLabel(str(value))
        value_label.setFont(QFont("Segoe UI", 20, QFont.Bold))
        value_label.setStyleSheet("color: white;")
        label_widget = QLabel(label)
        label_widget.setStyleSheet("color: #bbb; font-size: 13px;")
        layout.addWidget(icon_label, alignment=Qt.AlignLeft)
        layout.addWidget(value_label)
        layout.addWidget(label_widget)
        layout.setSpacing(4)

# --- Sidebar ---
class SideBar(QListWidget):
    def __init__(self):
        super().__init__()
        self.setFixedWidth(72)
        self.setObjectName("Sidebar")
        self.setStyleSheet("""
            QListWidget#Sidebar {
                background: #191925;
                border: none;
            }
            QListWidget::item {
                padding: 20px 0 20px 0;
                margin: 8px 0 8px 0;
                border-radius: 16px;
                color: #bbb;
                font-size: 17px;
            }
            QListWidget::item:selected {
                background: #252536;
                color: #FFB14C;
            }
        """)
        # Add sidebar items with icons
        self.addItem(self._make_item('fa5s.home', "Dashboard"))
        self.addItem(self._make_item('fa5s.chart-bar', "Reports"))
        self.addItem(self._make_item('fa5s.cogs', "Settings"))
        self.addItem(self._make_item('fa5s.user', "Profile"))

    def _make_item(self, icon, name):
        item = QListWidgetItem(qta.icon(icon, color="#fff"), "")
        item.setData(Qt.UserRole, name)
        return item

# --- Main Dashboard Window ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowTitle("Premium Dashboard Example")
        self.setMinimumSize(1200, 750)
        self.setStyleSheet("""
            QMainWindow {
                background: #191925;
            }
        """)
        main = QWidget()
        self.setCentralWidget(main)
        root = QHBoxLayout(main)
        root.setContentsMargins(0, 0, 0, 0)
        # --- SIDEBAR ---
        self.sidebar = SideBar()
        root.addWidget(self.sidebar)

        # --- RIGHT CONTENT (Everything else) ---
        right_content = QVBoxLayout()
        right_content.setContentsMargins(24, 24, 24, 24)
        root.addLayout(right_content)
        # --- TOPBAR ---
        topbar = QHBoxLayout()
        avatar = QLabel()
        avatar.setPixmap(QPixmap(64, 64))
        avatar.setStyleSheet("background:#282836; border-radius: 16px;")
        avatar.setFixedSize(40, 40)
        hello = QLabel("Hello, Barbara! 👋")
        hello.setFont(QFont("Segoe UI", 18, QFont.Bold))
        hello.setStyleSheet("color: white; margin-left:10px;")
        topbar.addWidget(hello)
        topbar.addStretch()
        topbar.addWidget(QPushButton(qta.icon('fa5s.bell', color='#fff'), "", self))
        topbar.addWidget(avatar)
        right_content.addLayout(topbar)

        # --- DASHBOARD CARDS ---
        cards = QHBoxLayout()
        cards.setSpacing(18)
        cards.addWidget(StatCard('fa5s.dollar-sign', "Balance", "$99,450", "#7DF57D"))
        cards.addWidget(StatCard('fa5s.shopping-cart', "Orders", "98", "#5DAFFF"))
        cards.addWidget(StatCard('fa5s.users', "Customers", "17", "#FFB14C"))
        cards.addWidget(StatCard('fa5s.chart-bar', "Revenue", "$50,450", "#F65D7B"))
        right_content.addSpacing(8)
        right_content.addLayout(cards)
        right_content.addSpacing(24)

        # --- CHARTS AND PIE ---
        chart_row = QHBoxLayout()
        # --- BAR CHART ---
        bar_chart = pg.PlotWidget(background="#23232E")
        bar_chart.getPlotItem().hideAxis('bottom')
        bar_chart.getPlotItem().hideAxis('left')
        bar_chart.plot([1, 3, 2, 6, 8, 7, 9], pen=pg.mkPen("#5DAFFF", width=4), symbol=None)
        chart_row.addWidget(bar_chart, 2)
        # --- PIE CHART (as colored dots instead of real pie) ---
        pie_chart = pg.PlotWidget(background="#23232E")
        # You can comment out hiding axes if you want to see if it works without:
        # pie_chart.getPlotItem().hideAxis('bottom')
        # pie_chart.getPlotItem().hideAxis('left')
        data = [3, 7, 5, 4]
        pie_chart.plot([0, 1, 2, 3], data)  # Just a basic line plot
        chart_row.addWidget(pie_chart, 1)


        # --- TABLE ---
        table_label = QLabel("Order List")
        table_label.setFont(QFont("Segoe UI", 16, QFont.Bold))
        table_label.setStyleSheet("color:white; margin-bottom:8px;")
        right_content.addWidget(table_label)
        table = QTableWidget(8, 5)
        table.setHorizontalHeaderLabels(["ID", "Status", "Amount", "Customer", "Date"])
        for i in range(8):
            for j in range(5):
                table.setItem(i, j, QTableWidgetItem(f"Item {i+1}-{j+1}"))
        table.setStyleSheet("""
            QTableWidget {
                background:#23232E;
                color:white;
                border:none;
                border-radius:14px;
                font-size:15px;
            }
            QHeaderView::section {
                background: #282836;
                color: #FFB14C;
                border:none;
                font-weight:bold;
                padding:6px 0;
            }
            QTableWidget::item:selected {
                background:#282836;
                color: #7DF57D;
            }
        """)
        table.horizontalHeader().setStretchLastSection(True)
        table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        table.setShowGrid(False)
        table.verticalHeader().setVisible(False)
        right_content.addWidget(table)

        # Add some spacing to the bottom
        right_content.addStretch()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
