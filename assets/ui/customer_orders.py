import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QSizePolicy, QComboBox, QScrollArea
)
from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPixmap, QPainter, QPainterPath

import styles
from styles import AMBER, ORANGE, GREEN, DANGER, combo_style, input_style
from database.database import get_connection

def _c(k): return styles.c(k)

class CustomerOrdersTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self._user = user
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._data_hash = None
        self._is_visible = False

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 16); root.setSpacing(16)

        hdr = QHBoxLayout()
        hv = QVBoxLayout(); hv.setSpacing(3)
        title = QLabel("My Orders"); title.setProperty("title", True)
        sub   = QLabel("Track your pending and approved orders")
        sub.setProperty("subtitle", True)
        hv.addWidget(title); hv.addWidget(sub)
        hdr.addLayout(hv, 1)

        self._live_dot = QLabel("●  LIVE")
        self._live_dot.setStyleSheet(f"color: #10B981; font-size: 11px; font-weight: 800; background: transparent; border: none;")
        hdr.addWidget(self._live_dot, 0, Qt.AlignBottom)
        hdr.addSpacing(10)

        root.addLayout(hdr)

        # ── Scroll View ──────────────────
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet(f"background-color: {_c('BG')}; border: none;")
        
        self.list_widget = QWidget()
        self.list_widget.setStyleSheet(f"background-color: {_c('BG')};")
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setAlignment(Qt.AlignTop)
        self.list_layout.setSpacing(12)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        
        self.scroll.setWidget(self.list_widget)
        root.addWidget(self.scroll, 1)

        self._all_rows = []
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(3000)

    def showEvent(self, e):
        super().showEvent(e)
        self._is_visible = True
        self.refresh()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._is_visible = False

    def _render_cards(self, rows):
        # Clear existing
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        if not rows:
            empty = QLabel("You haven't placed any orders yet.")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 14px; margin-top: 50px;")
            self.list_layout.addWidget(empty)
            return

        for row in rows:
            card = CustomerOrderCard(row, self)
            self.list_layout.addWidget(card)

    def refresh(self):
        if not self._is_visible and self._all_rows: return
        
        buyer_id = self._user.get("id")
        if not buyer_id: return

        try:
            from database.database import get_customer_orders_db
            data = get_customer_orders_db(buyer_id)
                
            new_hash = hash(str(data))
            if new_hash == self._data_hash: return
            self._data_hash = new_hash
            
            self._all_rows = data # Keep as dicts
        except Exception as e:
            print(f"Customer orders refresh error: {e}")
            return

        self._render_cards(self._all_rows)

class CustomerOrderCard(QFrame):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.setFixedHeight(120)
        self.setStyleSheet(f"""
            CustomerOrderCard {{
                background: {_c('CARD_BG')};
                border: 1px solid {_c('BORDER')};
                border-radius: 12px;
            }}
            CustomerOrderCard:hover {{
                border: 1px solid {AMBER};
            }}
        """)
        
        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 10, 15, 10)
        lay.setSpacing(15)

        # ── Product Image ──────────────────
        img_lbl = QLabel()
        img_lbl.setFixedSize(90, 90)
        img_lbl.setAlignment(Qt.AlignCenter)
        from database.database import blob_to_pixmap
        px = blob_to_pixmap(data.get('image_data'))
        if px and not px.isNull():
            img_lbl.setPixmap(px.scaled(90, 90, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            img_lbl.setStyleSheet("background:#141414; border-radius: 8px;")
        else:
            img_lbl.setText("📦")
            img_lbl.setStyleSheet(f"background:{_c('INPUT_BG')}; color:{AMBER}; font-size:32px; border-radius:8px;")
        lay.addWidget(img_lbl)

        # ── Info Column ──────────────────
        info = QVBoxLayout()
        info.setSpacing(4)
        
        oid = QLabel(f"Order #{data['id']}")
        oid.setStyleSheet(f"font-size: 13px; font-weight: 800; color: {AMBER};")
        info.addWidget(oid)
        
        name = QLabel(data['name'])
        name.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {_c('TEXT_PRIMARY')};")
        info.addWidget(name)
        
        # Variation (Category) & Payment Method
        low = QHBoxLayout()
        cat = QLabel(data.get('category', 'General'))
        cat.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 12px; font-weight: 600;")
        
        method = data.get('payment_method', 'Cash')
        m_color = styles.PURPLE if method == 'Wallet' else styles.BLUE
        pay = QLabel(f" {method} ")
        pay.setStyleSheet(f"background: rgba({QColor(m_color).red()},{QColor(m_color).green()},{QColor(m_color).blue()},0.1); color: {m_color}; border-radius: 4px; font-size: 10px; font-weight: 800;")
        
        low.addWidget(cat); low.addSpacing(10); low.addWidget(pay); low.addStretch()
        info.addLayout(low)
        info.addStretch()
        lay.addLayout(info, 1)

        # ── Price/Qty Column ──────────────────
        pq = QVBoxLayout()
        pq.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        total = QLabel(f"P{data['total']:,.2f}")
        total.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {AMBER};")
        
        unit = data.get('unit_price', data['total']/data['quantity'] if data['quantity'] > 0 else 0)
        up = QLabel(f"P{unit:,.2f} x {data['quantity']}")
        up.setStyleSheet(f"font-size: 11px; color: {_c('TEXT_MUTED')};")
        
        pq.addWidget(total); pq.addWidget(up)
        lay.addLayout(pq)

        # ── Status Column ──────────────────
        sa_container = QWidget()
        sa_container.setFixedWidth(120)
        sa = QVBoxLayout(sa_container)
        sa.setAlignment(Qt.AlignCenter)
        
        status = data['status']
        s_color = AMBER if status == 'Pending' else (GREEN if status == 'Approved' else DANGER)
        stat = QLabel(status.upper())
        stat.setAlignment(Qt.AlignCenter)
        stat.setStyleSheet(f"background: rgba({QColor(s_color).red()},{QColor(s_color).green()},{QColor(s_color).blue()},0.12); color: {s_color}; border-radius: 6px; font-weight: 800; font-size: 10px; padding: 5px;")
        sa.addWidget(stat)
        
        pstatus = data.get('payment_status', 'Pending')
        ps = QLabel(pstatus)
        ps.setAlignment(Qt.AlignCenter)
        ps.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 10px;")
        sa.addWidget(ps)
        
        if status == 'Pending':
            btn_cancel = QPushButton("Cancel")
            btn_cancel.setCursor(Qt.PointingHandCursor)
            btn_cancel.setStyleSheet(f"background: transparent; color: {DANGER}; border: 1px solid {DANGER}; border-radius: 4px; font-size: 10px; font-weight: 700; padding: 2px 6px;")
            btn_cancel.clicked.connect(lambda: self._cancel_order(data['id']))
            sa.addWidget(btn_cancel)
        
        lay.addWidget(sa_container)

    def _cancel_order(self, order_id):
        from database.database import update_order_status_db
        status, msg = update_order_status_db(order_id, 'Declined')
        if hasattr(self.parent(), 'refresh'):
            self.parent().refresh()
