import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QFrame, QScrollArea, QDialog,
    QLineEdit, QGridLayout, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QFont, QPixmap, QColor

import styles
from database.database import get_wallet_balance_db, cash_in_db, get_wallet_transactions_db

def _c(k): return styles.c(k)

class WalletTab(QWidget):
    def __init__(self, user_id):
        super().__init__()
        self.user_id = user_id
        self.setup_ui()
        self.refresh()
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(3000)

    def setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 20)
        root.setSpacing(20)

        # Header
        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        
        icon_lbl = QLabel()
        icon_px = QPixmap(os.path.join(os.path.dirname(__file__), '..', 'icons', 'wallet.png'))
        if not icon_px.isNull():
            icon_lbl.setPixmap(icon_px.scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        hdr.addWidget(icon_lbl)
        
        title = QLabel("My Wallet")
        title.setProperty("title", True)
        title.setFont(QFont("Segoe UI", 20, QFont.Bold))
        hdr.addWidget(title)
        hdr.addStretch()
        
        # self.btn_refresh = QPushButton("Refresh")
        # self.btn_refresh.setFixedWidth(100)
        # self.btn_refresh.setCursor(Qt.PointingHandCursor)
        # self.btn_refresh.clicked.connect(self.refresh)
        # hdr.addWidget(self.btn_refresh)
        
        # Live Indicator
        self._live = QLabel("●  LIVE")
        self._live.setStyleSheet("color: #10B981; font-weight: 800; font-size: 11px;")
        hdr.addWidget(self._live, 0, Qt.AlignVCenter)
        
        root.addLayout(hdr)

        # Balance Card
        self.balance_card = QFrame()
        self.balance_card.setObjectName("BalanceCard")
        self.balance_card.setFixedHeight(180)
        self.balance_card.setStyleSheet(f"""
            #BalanceCard {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {styles.AMBER}, stop:1 {styles.ORANGE});
                border-radius: 20px;
            }}
        """)
        
        bal_lay = QVBoxLayout(self.balance_card)
        bal_lay.setContentsMargins(30, 30, 30, 30)
        
        lbl_total = QLabel("Total Balance")
        lbl_total.setStyleSheet("color: rgba(0,0,0,0.6); font-size: 14px; font-weight: 700; text-transform: uppercase;")
        bal_lay.addWidget(lbl_total)
        
        self.lbl_balance = QLabel("P 0.00")
        self.lbl_balance.setStyleSheet("color: #111; font-size: 52px; font-weight: 800;")
        bal_lay.addWidget(self.lbl_balance)
        
        bal_lay.addStretch()
        
        btn_row = QHBoxLayout()
        self.btn_cashin = QPushButton("+ Add Funds")
        self.btn_cashin.setFixedWidth(140)
        self.btn_cashin.setFixedHeight(40)
        self.btn_cashin.setCursor(Qt.PointingHandCursor)
        self.btn_cashin.setStyleSheet("""
            QPushButton {
                background: white; color: #111; border: none; border-radius: 10px; 
                font-weight: 800; font-size: 13px;
            }
            QPushButton:hover { background: #f0f0f0; }
        """)
        self.btn_cashin.clicked.connect(self.show_cashin_dialog)
        btn_row.addWidget(self.btn_cashin)
        btn_row.addStretch()
        bal_lay.addLayout(btn_row)
        
        root.addWidget(self.balance_card)

        # Transactions Section
        txn_title = QLabel("Recent Transactions")
        txn_title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {_c('TEXT_PRIMARY')};")
        root.addWidget(txn_title)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("background: transparent; border: none;")
        
        self.scroll_content = QWidget()
        self.scroll_content.setStyleSheet("background: transparent;")
        self.txn_layout = QVBoxLayout(self.scroll_content)
        self.txn_layout.setAlignment(Qt.AlignTop)
        self.txn_layout.setSpacing(10)
        
        self.scroll.setWidget(self.scroll_content)
        root.addWidget(self.scroll, 1)

    def refresh(self):
        try:
            # Update Balance and Transactions
            balance = get_wallet_balance_db(self.user_id)
            txns = get_wallet_transactions_db(self.user_id)
            
            new_hash = hash(f"{balance}_{str(txns)}")
            if hasattr(self, '_data_hash') and self._data_hash == new_hash:
                return
            self._data_hash = new_hash
            
            self.lbl_balance.setText(f"P {balance:,.2f}")

            # Clear old items
            while self.txn_layout.count():
                item = self.txn_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()

            if not txns:
                no_txn = QLabel("No transactions yet.")
                no_txn.setAlignment(Qt.AlignCenter)
                no_txn.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 14px; margin-top: 40px;")
                self.txn_layout.addWidget(no_txn)
            else:
                for t in txns:
                    self.txn_layout.addWidget(TransactionRow(t))
        except Exception as e:
            print(f"Wallet refresh error: {e}")

    def show_cashin_dialog(self):
        dialog = CashInDialog(self)
        if dialog.exec_() == QDialog.Accepted:
            amount = dialog.get_amount()
            if amount > 0:
                status, msg = cash_in_db(self.user_id, amount)
                if status == "SUCCESS":
                    self.refresh()
                else:
                    print(f"Cash-in failed: {msg}")

class TransactionRow(QFrame):
    def __init__(self, txn):
        super().__init__()
        self.setFixedHeight(70)
        self.setStyleSheet(f"""
            QFrame {{
                background: {_c('CARD_BG')};
                border: none;
                border-radius: 12px;
            }}
        """)
        
        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 10, 15, 10)
        
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(40, 40)
        icon_lbl.setAlignment(Qt.AlignCenter)
        is_credit = txn['txn_type'] == 'credit'
        color = styles.GREEN if is_credit else styles.DANGER
        icon_text = "↓" if is_credit else "↑"
        icon_lbl.setText(icon_text)
        icon_lbl.setStyleSheet(f"""
            background: rgba({QColor(color).red()}, {QColor(color).green()}, {QColor(color).blue()}, 0.1);
            color: {color}; font-size: 20px; font-weight: 800; border-radius: 20px;
        """)
        lay.addWidget(icon_lbl)
        
        info = QVBoxLayout()
        info.setSpacing(2)
        desc = QLabel(txn['description'])
        desc.setStyleSheet(f"color: {_c('TEXT_PRIMARY')}; font-size: 16px; font-weight: 600;")
        date = QLabel(txn['created_at'])
        date.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 12px;")
        info.addWidget(desc)
        info.addWidget(date)
        lay.addLayout(info, 1)
        
        amt_val = float(txn['amount'])
        prefix = "+" if is_credit else "-"
        amt_lbl = QLabel(f"{prefix}P{amt_val:,.2f}")
        amt_lbl.setStyleSheet(f"color: {color}; font-size: 18px; font-weight: 800;")
        lay.addWidget(amt_lbl)

class CashInDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Funds")
        self.setFixedWidth(350)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        root = QVBoxLayout(self)
        container = QFrame()
        container.setStyleSheet(f"background: {_c('CARD_BG')}; border: none; border-radius: 15px;")
        root.addWidget(container)
        
        lay = QVBoxLayout(container)
        lay.setContentsMargins(20, 20, 20, 20)
        
        title = QLabel("Add Funds")
        title.setStyleSheet(f"color: {_c('TEXT_PRIMARY')}; font-size: 18px; font-weight: 800;")
        lay.addWidget(title)
        
        lay.addSpacing(10)
        
        lbl = QLabel("Enter amount to add (PHP):")
        lbl.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 12px;")
        lay.addWidget(lbl)
        
        self.inp_amount = QLineEdit()
        self.inp_amount.setPlaceholderText("0.00")
        self.inp_amount.setFixedHeight(45)
        self.inp_amount.setStyleSheet(styles.input_style())
        lay.addWidget(self.inp_amount)
        
        lay.addSpacing(20)
        
        btns = QHBoxLayout()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setFixedHeight(40)
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.setStyleSheet(f"""
            QPushButton {{ 
                background: transparent; color: {_c('TEXT_MUTED')}; 
                border: 1px solid {_c('BORDER')}; border-radius: 8px; 
            }}
            QPushButton:hover {{ border-color: {styles.AMBER}; color: {styles.AMBER}; }}
        """)
        btn_cancel.clicked.connect(self.reject)
        
        btn_ok = QPushButton("Confirm")
        btn_ok.setFixedHeight(40)
        btn_ok.setCursor(Qt.PointingHandCursor)
        btn_ok.setStyleSheet(f"""
            QPushButton {{ 
                background: {styles.AMBER}; color: #111; border: none; border-radius: 8px; 
                font-weight: 800; 
            }}
            QPushButton:hover {{ background: {styles.ORANGE}; color: white; }}
        """)
        btn_ok.clicked.connect(self.accept)
        
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        lay.addLayout(btns)

    def get_amount(self):
        try:
            return float(self.inp_amount.text())
        except:
            return 0.0
