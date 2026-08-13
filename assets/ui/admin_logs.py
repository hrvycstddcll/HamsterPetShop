import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QColor

import styles
from styles import AMBER, GREEN, DANGER
from database.database import get_activity_logs_db, get_login_logs_db

def _c(k): return styles.c(k)

class LogsTableWidget(QTableWidget):
    def __init__(self, headers):
        super().__init__()
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.setSelectionBehavior(QTableWidget.SelectRows)
        self.setSelectionMode(QTableWidget.SingleSelection)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.verticalHeader().setVisible(False)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)

        self.setStyleSheet(f"""
            QTableWidget {{
                background-color: {_c('BG')};
                color: {_c('TEXT_PRIMARY')};
                border: none;
                gridline-color: transparent;
                selection-background-color: {_c('CARD_BG')};
                selection-color: {_c('TEXT_PRIMARY')};
            }}
            QTableWidget::item {{
                padding: 12px;
                border-bottom: 1px solid {_c('BORDER')};
            }}
            QHeaderView::section {{
                background-color: {_c('CARD_BG')};
                color: {_c('TEXT_MUTED')};
                padding: 12px;
                border: none;
                border-bottom: 2px solid {_c('BORDER')};
                font-weight: bold;
                font-size: 13px;
                text-align: left;
            }}
            QTableView::item:alternate {{
                background-color: {_c('PANEL_BG')};
            }}
        """)

class ActivityLogsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._is_visible = False

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 16); root.setSpacing(16)

        hdr = QHBoxLayout()
        hv = QVBoxLayout(); hv.setSpacing(3)
        title = QLabel("Activity Logs"); title.setProperty("title", True)
        sub   = QLabel("Monitor system-wide activity events")
        sub.setProperty("subtitle", True)
        hv.addWidget(title); hv.addWidget(sub)
        hdr.addLayout(hv, 1)

        self._live_dot = QLabel("●  LIVE")
        self._live_dot.setStyleSheet(f"color: #10B981; font-size: 11px; font-weight: 800; background: transparent; border: none;")
        hdr.addWidget(self._live_dot, 0, Qt.AlignBottom)
        hdr.addSpacing(10)

        root.addLayout(hdr)

        self.table = LogsTableWidget(["ID", "Table", "Record ID", "Action", "Details", "Date"])
        root.addWidget(self.table, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(5000)

    def showEvent(self, e):
        super().showEvent(e)
        self._is_visible = True
        self.refresh()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._is_visible = False

    def refresh(self):
        if not self._is_visible: return
        data = get_activity_logs_db()
        self.table.setRowCount(0)
        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(row_data['log_id'])))
            self.table.setItem(row, 1, QTableWidgetItem(row_data['table_name']))
            self.table.setItem(row, 2, QTableWidgetItem(str(row_data['record_id'])))
            self.table.setItem(row, 3, QTableWidgetItem(row_data['action']))
            self.table.setItem(row, 4, QTableWidgetItem(row_data['details']))
            self.table.setItem(row, 5, QTableWidgetItem(row_data['created_at'].strftime("%Y-%m-%d %H:%M:%S")))


class LoginLogsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._is_visible = False

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 16); root.setSpacing(16)

        hdr = QHBoxLayout()
        hv = QVBoxLayout(); hv.setSpacing(3)
        title = QLabel("Login Logs"); title.setProperty("title", True)
        sub   = QLabel("Monitor system access attempts")
        sub.setProperty("subtitle", True)
        hv.addWidget(title); hv.addWidget(sub)
        hdr.addLayout(hv, 1)

        self._live_dot = QLabel("●  LIVE")
        self._live_dot.setStyleSheet(f"color: #10B981; font-size: 11px; font-weight: 800; background: transparent; border: none;")
        hdr.addWidget(self._live_dot, 0, Qt.AlignBottom)
        hdr.addSpacing(10)

        root.addLayout(hdr)

        self.table = LogsTableWidget(["ID", "User ID", "Username", "Status", "IP Address", "Date"])
        root.addWidget(self.table, 1)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(5000)

    def showEvent(self, e):
        super().showEvent(e)
        self._is_visible = True
        self.refresh()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._is_visible = False

    def refresh(self):
        if not self._is_visible: return
        data = get_login_logs_db()
        self.table.setRowCount(0)
        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(str(row_data['log_id'])))
            self.table.setItem(row, 1, QTableWidgetItem(str(row_data.get('uid', 'N/A'))))
            self.table.setItem(row, 2, QTableWidgetItem(row_data['username']))
            
            # Status highlighting
            status = row_data.get('status', 'Success')
            status_item = QTableWidgetItem(status)
            if status == 'Failed':
                status_item.setForeground(QColor(DANGER))
            else:
                status_item.setForeground(QColor(GREEN))
            self.table.setItem(row, 3, status_item)
            
            self.table.setItem(row, 4, QTableWidgetItem(row_data.get('ip_address') or 'N/A'))
            self.table.setItem(row, 5, QTableWidgetItem(row_data['login_at'].strftime("%Y-%m-%d %H:%M:%S")))
