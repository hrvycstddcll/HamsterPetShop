import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QSizePolicy, QComboBox, QMessageBox,
    QScrollArea
)
from PyQt5.QtCore import Qt, QTimer, QSize, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPixmap, QPainter, QPainterPath

import styles
from styles import AMBER, ORANGE, GREEN, DANGER, combo_style, input_style
from database.database import get_connection, update_order_status_db

def _c(k): return styles.c(k)

class AdminOrdersTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._data_hash = None
        self._is_visible = False

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 16); root.setSpacing(16)

        hdr = QHBoxLayout()
        hv = QVBoxLayout(); hv.setSpacing(3)
        title = QLabel("Manage Orders"); title.setProperty("title", True)
        sub   = QLabel("Confirm and approve customer orders")
        sub.setProperty("subtitle", True)
        hv.addWidget(title); hv.addWidget(sub)
        hdr.addLayout(hv, 1)

        self._live_dot = QLabel("●  LIVE")
        self._live_dot.setStyleSheet(f"color: #10B981; font-size: 11px; font-weight: 800; background: transparent; border: none;")
        hdr.addWidget(self._live_dot, 0, Qt.AlignBottom)
        hdr.addSpacing(10)

        root.addLayout(hdr)

        # ── Toolbar ───────────────────────────────────────
        tb = QHBoxLayout(); tb.setSpacing(10)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by product, buyer, location, or ID...")
        self.search.setFixedHeight(40); self.search.setCursor(Qt.IBeamCursor)
        self.search.setStyleSheet(
            f"QLineEdit{{background:{_c('CARD_BG')};border:none;"
            f"border-bottom:2px solid {_c('BORDER')};"
            f"border-radius:10px;padding:0 14px;"
            f"color:{_c('TEXT_PRIMARY')};font-size:13px;}}"
            f"QLineEdit:focus{{border-bottom:2px solid {AMBER};}}")
        self.search.textChanged.connect(self.apply_filter)

        self.cmb_status = QComboBox()
        self.cmb_status.setFixedHeight(40); self.cmb_status.setFixedWidth(160)
        self.cmb_status.setCursor(Qt.PointingHandCursor)
        self.cmb_status.addItems(["All Orders", "Pending", "Approved", "Declined"])
        self.cmb_status.setStyleSheet(combo_style())
        self.cmb_status.currentIndexChanged.connect(self.apply_filter)

        tb.addWidget(self.search, 1)
        tb.addWidget(self.cmb_status)
        root.addLayout(tb)

        # ── Card List View ──────────────────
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

    def apply_filter(self):
        text = self.search.text().lower()
        status_filter = self.cmb_status.currentText()

        filtered = []
        for r in self._all_rows:
            # r is a dict now — search across multiple fields
            match_text = (text in str(r.get('id', '')).lower() or
                          text in r.get('name', '').lower() or
                          text in r.get('username', '').lower() or
                          text in r.get('first_name', '').lower() or
                          text in r.get('last_name', '').lower() or
                          text in r.get('location', '').lower() or
                          text in r.get('email', '').lower())
            match_status = status_filter == "All Orders" or r.get('status') == status_filter
            if match_text and match_status:
                filtered.append(r)

        self._render_cards(filtered)

    def _render_cards(self, rows):
        # Clear existing
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        if not rows:
            empty = QLabel("No orders found matches your criteria.")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 14px; margin-top: 50px;")
            self.list_layout.addWidget(empty)
            return

        for row in rows:
            card = AdminOrderCard(row, self)
            card.approve_clicked.connect(self._approve_order)
            card.decline_clicked.connect(self._decline_order)
            self.list_layout.addWidget(card)

    def _approve_order(self, order_id):
        status, msg = update_order_status_db(order_id, "Approved")
        if status != "SUCCESS":
            from assets.ui.record_sale import WarnDialog
            WarnDialog("Cannot Approve Order",
                       f"Order #{order_id} could not be approved:\n\n{msg}",
                       parent=self).exec_()
            return
        self.refresh()
        # Custom info popup or just notification
        from assets.ui.record_sale import SuccessDialog
        SuccessDialog("Order Approved", f"Order #{order_id} has been processed. Funds and stock have been deducted successfully.", parent=self).exec_()

    def _decline_order(self, order_id):
        status, msg = update_order_status_db(order_id, "Declined")
        if status != "SUCCESS":
            QMessageBox.warning(self, "Error", f"Failed to decline order:\n{msg}")
            return
        self.refresh()
        from assets.ui.record_sale import WarnDialog
        WarnDialog("Order Declined", f"Order #{order_id} has been declined. Any reserved funds or stock (if previously approved) have been restored.", parent=self).exec_()

    def refresh(self):
        if not self._is_visible and self._all_rows: return
        
        try:
            from database.database import get_admin_orders_db
            data = get_admin_orders_db()
                
            new_hash = hash(str(data))
            if new_hash == self._data_hash: return
            self._data_hash = new_hash
            
            self._all_rows = data # Keep as dicts
        except Exception as e:
            print(f"Admin orders refresh error: {e}")
            return

        self.apply_filter()

class AdminOrderCard(QFrame):
    approve_clicked = pyqtSignal(int)
    decline_clicked = pyqtSignal(int)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.order_data = data
        self.setMinimumHeight(155)
        self.setStyleSheet(f"""
            AdminOrderCard {{
                background: {_c('CARD_BG')};
                border: none;
                border-radius: 12px;
            }}
            AdminOrderCard:hover {{
                background: rgba(245,158,11,0.05);
            }}
        """)
        
        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 12, 15, 12)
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
        info.setSpacing(3)
        
        # Order ID & Buyer
        top = QHBoxLayout()
        oid = QLabel(f"Order #{data['id']}")
        oid.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {AMBER};")
        
        # Build full customer name
        first = data.get('first_name', '').strip()
        last = data.get('last_name', '').strip()
        full_name = f"{first} {last}".strip()
        display_buyer = full_name if full_name else data.get('username', 'GUEST')
        
        buyer = QLabel(f"by @{data['username']}")
        buyer.setStyleSheet(f"font-size: 12px; color: {_c('TEXT_MUTED')}; font-weight: 600;")
        top.addWidget(oid); top.addWidget(buyer); top.addStretch()
        
        # Date label at the top right
        sold_at = data.get('sold_at', '')
        if sold_at:
            date_str = str(sold_at)
            try:
                from datetime import datetime
                if isinstance(sold_at, datetime):
                    date_str = sold_at.strftime("%b %d, %Y • %I:%M %p")
                else:
                    dt = datetime.strptime(str(sold_at)[:19], "%Y-%m-%d %H:%M:%S")
                    date_str = dt.strftime("%b %d, %Y • %I:%M %p")
            except Exception:
                pass
            date_lbl = QLabel(f"🕐 {date_str}")
            date_lbl.setStyleSheet(f"font-size: 10px; color: {_c('TEXT_MUTED')}; font-weight: 600;")
            top.addWidget(date_lbl)
        
        info.addLayout(top)
        
        # Product Name
        name = QLabel(data['name'])
        name.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {_c('TEXT_PRIMARY')};")
        info.addWidget(name)
        
        # ── Customer Info Row ──────────────────
        cust_row = QHBoxLayout()
        cust_row.setSpacing(12)
        
        # Customer full name badge
        if full_name:
            name_lbl = QLabel(f"👤 {full_name}")
            name_lbl.setStyleSheet(
                f"font-size: 11px; font-weight: 700; color: {_c('TEXT_PRIMARY')}; "
                f"background: rgba(245,158,11,0.08); border-radius: 4px; padding: 2px 6px;")
            cust_row.addWidget(name_lbl)
        
        # Location badge
        location = data.get('location', '').strip()
        if location:
            loc_lbl = QLabel(f"📍 {location}")
            loc_lbl.setStyleSheet(
                f"font-size: 11px; font-weight: 600; color: {styles.BLUE}; "
                f"background: rgba({QColor(styles.BLUE).red()},{QColor(styles.BLUE).green()},{QColor(styles.BLUE).blue()},0.08); "
                f"border-radius: 4px; padding: 2px 6px;")
            cust_row.addWidget(loc_lbl)
        
        # Email badge
        email = data.get('email', '').strip()
        if email:
            email_lbl = QLabel(f"✉ {email}")
            email_lbl.setStyleSheet(
                f"font-size: 10px; font-weight: 600; color: {_c('TEXT_MUTED')}; "
                f"padding: 2px 4px;")
            cust_row.addWidget(email_lbl)
        
        cust_row.addStretch()
        info.addLayout(cust_row)
        
        # Payment & Category
        mid = QHBoxLayout()
        method = data.get('payment_method', 'Cash')
        m_color = styles.PURPLE if method == 'Wallet' else styles.BLUE
        pay = QLabel(f" {method} ")
        pay.setStyleSheet(f"background: rgba({QColor(m_color).red()},{QColor(m_color).green()},{QColor(m_color).blue()},0.1); color: {m_color}; border-radius: 4px; font-size: 10px; font-weight: 800;")
        
        pstatus = data.get('payment_status', 'Unpaid')
        ps = QLabel(f"({pstatus})")
        ps.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 10px;")
        
        cat_lbl = QLabel(f"📁 {data.get('category', '')}")
        cat_lbl.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 10px; font-weight: 600;")
        
        mid.addWidget(pay); mid.addWidget(ps); mid.addSpacing(8); mid.addWidget(cat_lbl); mid.addStretch()
        info.addLayout(mid)
        info.addStretch()
        
        lay.addLayout(info, 1)

        # ── Price/Qty Column ──────────────────
        pq = QVBoxLayout()
        pq.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        total = QLabel(f"P{data['total']:,.2f}")
        total.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {_c('TEXT_PRIMARY')};")
        qty = QLabel(f"{data['quantity']} unit{'s' if data['quantity'] > 1 else ''}")
        qty.setStyleSheet(f"font-size: 12px; color: {_c('TEXT_MUTED')};")
        
        unit = data.get('unit_price', data['total']/data['quantity'] if data['quantity'] > 0 else 0)
        up_lbl = QLabel(f"@ P{float(unit):,.2f} ea.")
        up_lbl.setStyleSheet(f"font-size: 10px; color: {_c('TEXT_MUTED')};")
        
        pq.addWidget(total); pq.addWidget(qty); pq.addWidget(up_lbl)
        lay.addLayout(pq)

        # ── Status/Action Column ──────────────────
        sa_container = QWidget()
        sa_container.setFixedWidth(140)
        sa = QVBoxLayout(sa_container)
        sa.setAlignment(Qt.AlignCenter)
        
        status = data['status']
        s_color = AMBER if status == 'Pending' else (GREEN if status == 'Approved' else DANGER)
        stat = QLabel(status.upper())
        stat.setAlignment(Qt.AlignCenter)
        stat.setStyleSheet(f"background: rgba({QColor(s_color).red()},{QColor(s_color).green()},{QColor(s_color).blue()},0.12); color: {s_color}; border-radius: 6px; font-weight: 800; font-size: 11px; padding: 6px;")
        sa.addWidget(stat)
        
        if status == 'Pending':
            btns = QHBoxLayout()
            btns.setSpacing(8)
            
            btn_ok = QPushButton()
            btn_ok.setIcon(QIcon(os.path.join(os.path.dirname(__file__), '..', 'icons', 'check.png')))
            btn_ok.setIconSize(QSize(18, 18))
            btn_ok.setFixedSize(36, 36)
            btn_ok.setToolTip("Approve Order")
            btn_ok.setCursor(Qt.PointingHandCursor)
            btn_ok.setStyleSheet(f"QPushButton {{ background: {GREEN}; border-radius: 18px; }} QPushButton:hover {{ background: #059669; }}")
            btn_ok.clicked.connect(lambda: self.approve_clicked.emit(data['id']))
            
            btn_no = QPushButton()
            btn_no.setIcon(QIcon(os.path.join(os.path.dirname(__file__), '..', 'icons', 'close.png')))
            btn_no.setIconSize(QSize(14, 14))
            btn_no.setFixedSize(36, 36)
            btn_no.setToolTip("Decline Order")
            btn_no.setCursor(Qt.PointingHandCursor)
            btn_no.setStyleSheet(f"QPushButton {{ background: {DANGER}; border-radius: 18px; }} QPushButton:hover {{ background: #B91C1C; }}")
            btn_no.clicked.connect(lambda: self.decline_clicked.emit(data['id']))
            
            btns.addStretch(); btns.addWidget(btn_ok); btns.addWidget(btn_no); btns.addStretch()
            sa.addLayout(btns)
        else:
            date = QLabel(str(data['sold_at']))
            date.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 10px;")
            date.setWordWrap(True)
            sa.addWidget(date)
            
        lay.addWidget(sa_container)
