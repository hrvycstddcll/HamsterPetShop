"""
Shop Tab — Amazon-style product browsing with Add-to-Cart / Buy-Now flow.
Full-width product grid.  Tap a card → detail popup.  Cart sidebar for batch checkout.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSpinBox,
    QComboBox, QPushButton, QFrame, QSizePolicy, QScrollArea,
    QLineEdit, QDialog, QGridLayout, QGraphicsOpacityEffect,
    QGraphicsDropShadowEffect,
)
from PyQt5.QtCore import (
    Qt, QTimer, QSize, QPropertyAnimation, QEasingCurve,
    QRect, QPoint, pyqtSignal,
)
from PyQt5.QtGui import (
    QPixmap, QColor, QPainter, QPainterPath, QFont, QPen,
    QFontMetrics, QIcon,
)

import styles
from styles import AMBER, ORANGE, CAT_ICONS, combo_style, input_style
from database.database import (
    get_connection, blob_to_pixmap, record_sale_db,
    add_to_cart_db, update_cart_qty_db, remove_from_cart_db,
    clear_cart_db, get_cart_db, validate_cart_stock_db, checkout_cart_db,
    get_wallet_balance_db
)

# ── Icon helper (same as view_all_products) ───────────────────
_ICONS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'icons'))

def _icon(name: str) -> QIcon:
    return QIcon(os.path.join(_ICONS_DIR, f"{name}.png"))

def _icon_pixmap(name: str, size: int = 18) -> QPixmap:
    px = QPixmap(os.path.join(_ICONS_DIR, f"{name}.png"))
    if not px.isNull():
        px = px.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return px

CARD_W = 210
CARD_H = 290


def _c(k): return styles.c(k)


# ═══════════════════════════════════════════════════════════════
#  DIALOG BASE
# ═══════════════════════════════════════════════════════════════
class _BaseDialog(QDialog):
    def __init__(self, parent=None, width=400):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True); self.setFixedWidth(width)
        
        # Root layout for the dialog (translucent)
        self._root_lay = QVBoxLayout(self)
        self._root_lay.setContentsMargins(0, 0, 0, 0)
        
        # Solid container frame
        self._container = QFrame()
        bg = _c("CARD_BG"); bd = _c("BORDER"); txt = _c("TEXT_PRIMARY")
        self._container.setStyleSheet(
            f"QFrame {{ background: {bg}; border: 2px solid {bd}; border-radius: 18px; }}"
            f"QLabel {{ background: transparent; border: none; color: {txt}; }}"
        )
        self._root_lay.addWidget(self._container)
        
        # Content layout inside the container
        self._r = QVBoxLayout(self._container)
        self._r.setContentsMargins(28, 24, 28, 24)
        self._r.setSpacing(0)

    def _sep(self):
        f = QFrame(); f.setFixedHeight(1); f.setStyleSheet("background:rgba(245,158,11,0.20);border:none;"); return f

    def _sp(self, px):
        s = QWidget(); s.setFixedHeight(px); s.setStyleSheet("background:transparent;border:none;"); self._r.addWidget(s)

    def _btn(self, text, primary=True, danger=False):
        b = QPushButton(text); b.setFixedHeight(44); b.setCursor(Qt.PointingHandCursor)
        if primary and not danger:
            b.setStyleSheet(
                f"QPushButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER},stop:1 {ORANGE});"
                f"color:#111;border:none;border-radius:10px;font-size:14px;font-weight:800;}}"
                f"QPushButton:hover{{background:{AMBER};}}"
                f"QPushButton:pressed{{background:{ORANGE};color:white;}}")
        elif danger:
            b.setStyleSheet(
                f"QPushButton{{background:transparent;color:{_c('DANGER')};border:1.5px solid {_c('DANGER')};"
                f"border-radius:10px;font-size:13px;font-weight:700;}}QPushButton:hover{{background:{_c('DANGER')};color:white;}}")
        else:
            b.setStyleSheet(
                f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};border:1.5px solid {_c('BORDER')};"
                f"border-radius:10px;font-size:13px;font-weight:600;}}QPushButton:hover{{border-color:{AMBER};color:{AMBER};}}")
        return b


class InfoDialog(_BaseDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent, 380)
        tl = QLabel(title); tl.setStyleSheet(f"font-size:16px;font-weight:800;color:{_c('TEXT_PRIMARY')};background:transparent;border:none;")
        self._r.addWidget(tl); self._sp(10); self._r.addWidget(self._sep()); self._sp(14)
        ml = QLabel(message); ml.setWordWrap(True)
        ml.setStyleSheet(f"font-size:13px;color:{_c('TEXT_PRIMARY')};background:transparent;border:none;line-height:1.5;")
        self._r.addWidget(ml); self._sp(20)
        ok = self._btn("OK"); ok.clicked.connect(self.accept); self._r.addWidget(ok)


class WarnDialog(_BaseDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent, 400)
        icon = QLabel("⚠"); icon.setFixedSize(46, 46); icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"font-size:22px;background:rgba(239,68,68,0.12);border-radius:23px;color:#EF4444;border:none;")
        hr = QHBoxLayout(); hr.setSpacing(12); hr.addWidget(icon, 0, Qt.AlignVCenter)
        tl = QLabel(title); tl.setStyleSheet(f"font-size:16px;font-weight:800;color:{_c('TEXT_PRIMARY')};background:transparent;border:none;")
        hr.addWidget(tl, 1); self._r.addLayout(hr); self._sp(14); self._r.addWidget(self._sep()); self._sp(14)
        ml = QLabel(message); ml.setWordWrap(True)
        ml.setStyleSheet(f"font-size:13px;color:{_c('TEXT_PRIMARY')};background:transparent;border:none;line-height:1.5;")
        self._r.addWidget(ml); self._sp(20)
        ok = self._btn("OK"); ok.clicked.connect(self.accept); self._r.addWidget(ok)


class SuccessDialog(_BaseDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent, 400)
        icon = QLabel("✓"); icon.setFixedSize(46, 46); icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"font-size:22px;font-weight:800;background:rgba(16,185,129,0.14);border-radius:23px;color:#10B981;border:none;")
        hr = QHBoxLayout(); hr.setSpacing(12); hr.addWidget(icon, 0, Qt.AlignVCenter)
        tl = QLabel(title); tl.setStyleSheet(f"font-size:16px;font-weight:800;color:{_c('TEXT_PRIMARY')};background:transparent;border:none;")
        hr.addWidget(tl, 1); self._r.addLayout(hr); self._sp(14); self._r.addWidget(self._sep()); self._sp(14)
        ml = QLabel(message); ml.setWordWrap(True)
        ml.setStyleSheet(f"font-size:13px;color:{_c('TEXT_PRIMARY')};background:transparent;border:none;line-height:1.5;")
        self._r.addWidget(ml); self._sp(20)
        ok = self._btn("Done"); ok.clicked.connect(self.accept); self._r.addWidget(ok)


# ═══════════════════════════════════════════════════════════════
#  PRODUCT DETAIL DIALOG  (tap a card → opens this)
# ═══════════════════════════════════════════════════════════════
class ProductDetailDialog(_BaseDialog):
    """
    Shows product info + qty picker.
    result():  'cart' | 'buy' | rejected
    """
    ACTION_CART = 1
    ACTION_BUY  = 2

    def __init__(self, row, parent=None):
        super().__init__(parent, width=480)
        self._action = None
        pid, name, cat, price, stock = row[0], row[1], row[2], row[3], row[4]
        desc     = row[5] if len(row) > 5 else ""
        img_blob = row[6] if len(row) > 6 else None

        r = self._r

        # ── Close button ──────────────────────────────────────
        close_row = QHBoxLayout()
        close_row.addStretch()
        btn_close = QPushButton("✕")
        btn_close.setFixedSize(32, 32); btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet(
            f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};"
            f"border:none;border-radius:16px;font-size:16px;font-weight:bold;}}"
            f"QPushButton:hover{{background:rgba(239,68,68,0.12);color:#EF4444;}}")
        btn_close.clicked.connect(self.reject)
        close_row.addWidget(btn_close)
        r.addLayout(close_row)

        # ── Product image ─────────────────────────────────────
        img_lbl = QLabel(); img_lbl.setFixedHeight(220); img_lbl.setAlignment(Qt.AlignCenter)
        px = blob_to_pixmap(img_blob) if img_blob else None
        if px and not px.isNull():
            img_lbl.setPixmap(px.scaled(440, 216, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            img_lbl.setStyleSheet("background:#141414;border-radius:14px;border:none;")
        else:
            img_lbl.setText(CAT_ICONS.get(cat, "📦"))
            img_lbl.setStyleSheet(
                f"background:{_c('INPUT_BG')};border-radius:14px;color:{AMBER};"
                f"font-size:64px;border:none;")
        r.addWidget(img_lbl)
        self._sp(14)

        # ── Stock badge ───────────────────────────────────────
        badge_row = QHBoxLayout()
        if stock == 0:
            bc, bt = "#EF4444", "Out of Stock"
        elif stock <= 5:
            bc, bt = "#F97316", f"Low Stock: {stock} left"
        else:
            bc, bt = "#10B981", f"In Stock: {stock} units"
        badge = QLabel(bt)
        badge.setStyleSheet(
            f"background:{bc};color:white;font-size:11px;font-weight:700;"
            f"border-radius:12px;padding:4px 14px;border:none;")
        badge_row.addWidget(badge); badge_row.addStretch()
        r.addLayout(badge_row)
        self._sp(10)

        # ── Name + category ──────────────────────────────────
        nl = QLabel(name); nl.setWordWrap(True)
        nl.setStyleSheet(
            f"font-size:20px;font-weight:800;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;border:none;")
        r.addWidget(nl)
        self._sp(4)

        cl = QLabel(f"{CAT_ICONS.get(cat, '📦')}  {cat}")
        cl.setStyleSheet(
            f"font-size:12px;font-weight:600;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;letter-spacing:0.5px;")
        r.addWidget(cl)

        if desc:
            self._sp(8)
            dl = QLabel(desc); dl.setWordWrap(True)
            dl.setStyleSheet(
                f"font-size:12px;color:{_c('TEXT_MUTED')};"
                f"background:transparent;border:none;line-height:1.5;")
            r.addWidget(dl)

        self._sp(14)
        r.addWidget(self._sep())
        self._sp(14)

        # ── Price ────────────────────────────────────────────
        price_row = QHBoxLayout()
        pl = QLabel(f"₱{price:,.2f}")
        pl.setStyleSheet(
            f"font-size:28px;font-weight:800;color:{AMBER};"
            f"background:transparent;border:none;")
        price_row.addWidget(pl)
        price_row.addStretch()
        r.addLayout(price_row)
        self._sp(16)

        # ── Quantity selector ─────────────────────────────────
        qty_frame = QFrame()
        qty_frame.setStyleSheet(
            f"QFrame{{background:{_c('INPUT_BG')};border:1.5px solid {_c('BORDER')};"
            f"border-radius:12px;}}")
        qty_lay = QHBoxLayout(qty_frame)
        qty_lay.setContentsMargins(12, 8, 12, 8); qty_lay.setSpacing(8)

        ql = QLabel("Quantity")
        ql.setStyleSheet(
            f"font-size:13px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;border:none;")
        qty_lay.addWidget(ql)
        qty_lay.addStretch()

        btn_minus = QPushButton("−"); btn_minus.setFixedSize(36, 36)
        btn_minus.setCursor(Qt.PointingHandCursor)
        btn_minus.setStyleSheet(
            f"QPushButton{{background:rgba(245,158,11,0.12);color:{AMBER};"
            f"border:none;border-radius:10px;font-size:18px;font-weight:800;}}"
            f"QPushButton:hover{{background:rgba(245,158,11,0.28);}}")

        self.inp_qty = QSpinBox()
        self.inp_qty.setMinimum(1); self.inp_qty.setMaximum(max(stock, 1))
        self.inp_qty.setFixedSize(70, 36)
        self.inp_qty.setAlignment(Qt.AlignCenter)
        self.inp_qty.setStyleSheet(
            f"QSpinBox{{background:transparent;border:none;"
            f"color:{_c('TEXT_PRIMARY')};font-size:18px;font-weight:800;}}"
            f"QSpinBox::up-button,QSpinBox::down-button{{width:0;height:0;border:none;}}")
        self.inp_qty.valueChanged.connect(self._on_qty_changed)

        btn_plus = QPushButton("+"); btn_plus.setFixedSize(36, 36)
        btn_plus.setCursor(Qt.PointingHandCursor)
        btn_plus.setStyleSheet(
            f"QPushButton{{background:rgba(245,158,11,0.12);color:{AMBER};"
            f"border:none;border-radius:10px;font-size:18px;font-weight:800;}}"
            f"QPushButton:hover{{background:rgba(245,158,11,0.28);}}")

        btn_minus.clicked.connect(lambda: self.inp_qty.setValue(self.inp_qty.value() - 1))
        btn_plus.clicked.connect(lambda: self.inp_qty.setValue(self.inp_qty.value() + 1))

        qty_lay.addWidget(btn_minus)
        qty_lay.addWidget(self.inp_qty)
        qty_lay.addWidget(btn_plus)
        r.addWidget(qty_frame)
        self._sp(8)

        # Quick-set row
        qr = QHBoxLayout(); qr.setSpacing(6)
        for n in [1, 2, 5, 10, 20]:
            b = QPushButton(str(n)); b.setFixedHeight(32); b.setMinimumWidth(44)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton{{background:rgba(245,158,11,0.08);color:{AMBER};"
                f"border:none;border-radius:8px;font-size:12px;font-weight:700;}}"
                f"QPushButton:hover{{background:rgba(245,158,11,0.22);}}")
            b.clicked.connect(lambda _, v=n: self.inp_qty.setValue(v))
            qr.addWidget(b)
        qr.addStretch()
        r.addLayout(qr)
        self._sp(10)

        # Subtotal
        self._subtotal = QLabel(f"Subtotal: ₱{price:,.2f}")
        self._subtotal.setStyleSheet(
            f"font-size:14px;font-weight:700;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")
        self._price = price
        r.addWidget(self._subtotal)
        self._sp(16)

        # ── Action buttons ────────────────────────────────────
        if stock > 0:
            btn_row = QHBoxLayout(); btn_row.setSpacing(10)

            btn_cart = QPushButton("  Add to Cart")
            btn_cart.setIcon(_icon("add-to-basket"))  # use specific add to basket icon
            btn_cart.setFixedHeight(48); btn_cart.setCursor(Qt.PointingHandCursor)
            btn_cart.setStyleSheet(
                f"QPushButton{{background:transparent;color:{AMBER};"
                f"border:2px solid {AMBER};border-radius:12px;"
                f"font-size:14px;font-weight:800;padding:0 18px;}}"
                f"QPushButton:hover{{background:rgba(245,158,11,0.14);}}")
            btn_cart.clicked.connect(self._add_to_cart)

            btn_buy = QPushButton("  Buy Now")
            btn_buy.setFixedHeight(48); btn_buy.setCursor(Qt.PointingHandCursor)
            btn_buy.setStyleSheet(
                f"QPushButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                f"stop:0 {AMBER},stop:1 {ORANGE});"
                f"color:#111;border:none;border-radius:12px;"
                f"font-size:14px;font-weight:800;padding:0 18px;}}"
                f"QPushButton:hover{{background:{AMBER};}}"
                f"QPushButton:pressed{{background:{ORANGE};color:white;}}")
            btn_buy.clicked.connect(self._buy_now)

            btn_row.addWidget(btn_cart, 1)
            btn_row.addWidget(btn_buy, 1)
            r.addLayout(btn_row)
        else:
            oos = QLabel("This product is currently out of stock")
            oos.setAlignment(Qt.AlignCenter)
            oos.setStyleSheet(
                f"font-size:13px;font-weight:700;color:#EF4444;"
                f"background:rgba(239,68,68,0.08);border:1.5px solid rgba(239,68,68,0.25);"
                f"border-radius:12px;padding:14px;border:none;")
            r.addWidget(oos)

    def _on_qty_changed(self, val):
        self._subtotal.setText(f"Subtotal: ₱{self._price * val:,.2f}")

    def _add_to_cart(self):
        self._action = self.ACTION_CART
        self.accept()

    def _buy_now(self):
        self._action = self.ACTION_BUY
        self.accept()

    def get_action(self):
        return self._action

    def get_qty(self):
        return self.inp_qty.value()


# ═══════════════════════════════════════════════════════════════
#  SHOP PRODUCT CARD
# ═══════════════════════════════════════════════════════════════
class ShopProductCard(QFrame):
    """Product card for the shop grid. Clicking opens detail dialog."""
    clicked = pyqtSignal(int)  # emits product id

    def __init__(self, pid, name, category, price, stock, image_blob, parent=None):
        super().__init__(parent)
        self._pid = pid
        self._stock = stock
        self._price = price
        self.setFixedSize(CARD_W, CARD_H)
        self.setCursor(Qt.PointingHandCursor)
        self._apply_style()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Image area ────────────────────────────────────────
        img_frame = QFrame()
        img_frame.setFixedHeight(160)
        img_frame.setStyleSheet(
            f"QFrame{{background:{_c('INPUT_BG')};border:none;"
            f"border-top-left-radius:14px;border-top-right-radius:14px;}}")
        il = QVBoxLayout(img_frame)
        il.setContentsMargins(0, 0, 0, 0)
        img_lbl = QLabel()
        img_lbl.setAlignment(Qt.AlignCenter)
        img_lbl.setStyleSheet("background:transparent;border:none;")
        px = blob_to_pixmap(image_blob) if image_blob else None
        if px and not px.isNull():
            img_lbl.setPixmap(
                px.scaled(CARD_W - 8, 152, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            img_lbl.setText(CAT_ICONS.get(category, "📦"))
            img_lbl.setStyleSheet(
                f"background:transparent;border:none;color:{AMBER};font-size:42px;")
        il.addWidget(img_lbl)
        root.addWidget(img_frame)

        # ── Stock badge ───────────────────────────────────────
        bc, bt = self._stock_colors(stock)
        badge = QLabel(bt)
        badge.setFixedHeight(20)
        badge.setStyleSheet(
            f"QLabel{{background:{bc};color:white;font-size:10px;font-weight:700;"
            f"border-radius:10px;padding:0 8px;border:none;}}")
        br = QHBoxLayout(); br.setContentsMargins(8, 4, 8, 0)
        br.addStretch(); br.addWidget(badge)
        root.addLayout(br)

        # ── Text area ─────────────────────────────────────────
        tf = QFrame()
        tf.setStyleSheet("QFrame{background:transparent;border:none;}")
        tl = QVBoxLayout(tf)
        tl.setContentsMargins(12, 6, 12, 12)
        tl.setSpacing(3)

        cat_lbl = QLabel(category)
        cat_lbl.setStyleSheet(
            f"color:{_c('TEXT_MUTED')};font-size:10px;font-weight:600;"
            f"background:transparent;border:none;letter-spacing:0.5px;")
        tl.addWidget(cat_lbl)

        nm = QLabel(name)
        nm.setWordWrap(True)
        nm.setMaximumHeight(36)
        nm.setStyleSheet(
            f"color:{_c('TEXT_PRIMARY')};font-size:13px;font-weight:700;"
            f"background:transparent;border:none;")
        tl.addWidget(nm)

        tl.addStretch()

        pr = QHBoxLayout(); pr.setSpacing(4)
        pl = QLabel(f"₱{price:,.2f}")
        pl.setStyleSheet(
            f"color:{AMBER};font-size:15px;font-weight:800;"
            f"background:transparent;border:none;")
        sl = QLabel(f"Stk: {stock}")
        if stock == 0: sc = "#EF4444"
        elif stock <= 5: sc = "#F97316"
        else: sc = "#10B981"
        sl.setStyleSheet(
            f"color:{sc};font-size:10px;font-weight:700;"
            f"background:transparent;border:none;")
        pr.addWidget(pl); pr.addStretch(); pr.addWidget(sl)
        tl.addLayout(pr)
        root.addWidget(tf, 1)

    def _apply_style(self):
        if self._stock == 0:
            self.setStyleSheet(
                f"QFrame{{background:{_c('CARD_BG')};border:none;"
                f"border-radius:14px;opacity:0.6;}}")
        else:
            self.setStyleSheet(
                f"QFrame{{background:{_c('CARD_BG')};border:none;"
                f"border-radius:14px;}}"
                f"QFrame:hover{{background:rgba(245,158,11,0.05);}}")

    def mousePressEvent(self, event):
        self.clicked.emit(self._pid)
        super().mousePressEvent(event)

    @staticmethod
    def _stock_colors(stock):
        if stock == 0: return "#EF4444", "Out of Stock"
        if stock <= 5: return "#F97316", f"Low: {stock}"
        return "#10B981", "In Stock"


# ═══════════════════════════════════════════════════════════════
#  CART ITEM WIDGET  (one row inside the cart drawer)
# ═══════════════════════════════════════════════════════════════
class _CartItemRow(QFrame):
    qty_changed = pyqtSignal(int, int)   # pid, new_qty
    removed     = pyqtSignal(int)        # pid

    def __init__(self, item: dict, parent=None):
        super().__init__(parent)
        self._pid = item["pid"]
        self.setFixedHeight(90)
        self.setStyleSheet(
            f"QFrame{{background:{_c('CARD_BG')};border:none;"
            f"border-radius:12px;}}")

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(10)

        # Thumbnail
        thumb = QLabel()
        thumb.setFixedSize(64, 64)
        thumb.setAlignment(Qt.AlignCenter)
        px = blob_to_pixmap(item.get("img_blob")) if item.get("img_blob") else None
        if px and not px.isNull():
            thumb.setPixmap(px.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            thumb.setStyleSheet("background:#141414;border-radius:10px;border:none;")
        else:
            thumb.setText("📦")
            thumb.setStyleSheet(
                f"background:{_c('INPUT_BG')};border-radius:10px;border:none;"
                f"color:{AMBER};font-size:24px;")
        lay.addWidget(thumb, 0)

        # Name + price column
        info = QVBoxLayout(); info.setSpacing(2); info.setContentsMargins(0, 0, 0, 0)
        nm = QLabel(item["name"])
        nm.setWordWrap(True); nm.setMaximumHeight(34)
        nm.setStyleSheet(
            f"font-size:12px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;border:none;")
        up = QLabel(f"₱{item['price']:,.2f}")
        up.setStyleSheet(
            f"font-size:11px;font-weight:600;color:{AMBER};"
            f"background:transparent;border:none;")
        line_total = item["price"] * item["qty"]
        lt = QLabel(f"₱{line_total:,.2f}")
        lt.setStyleSheet(
            f"font-size:13px;font-weight:800;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;border:none;")
        self._lt = lt
        self._price = item["price"]
        info.addStretch()
        info.addWidget(nm); info.addWidget(up); info.addWidget(lt)
        info.addStretch()
        lay.addLayout(info, 1)

        # Qty controls
        qty_col = QVBoxLayout(); qty_col.setSpacing(4)
        qty_col.setContentsMargins(0, 0, 0, 0)
        qty_col.addStretch()

        qty_row = QHBoxLayout(); qty_row.setSpacing(4)
        bm = QPushButton("−"); bm.setFixedSize(28, 28)
        bm.setCursor(Qt.PointingHandCursor)
        bm.setStyleSheet(
            f"QPushButton{{background:rgba(245,158,11,0.10);color:{AMBER};"
            f"border:none;border-radius:8px;font-size:14px;font-weight:800;}}"
            f"QPushButton:hover{{background:rgba(245,158,11,0.26);}}")

        self._qty_lbl = QLabel(str(item["qty"]))
        self._qty_lbl.setFixedWidth(30)
        self._qty_lbl.setAlignment(Qt.AlignCenter)
        self._qty_lbl.setStyleSheet(
            f"font-size:14px;font-weight:800;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;border:none;")
        self._qty = item["qty"]

        bp = QPushButton("+"); bp.setFixedSize(28, 28)
        bp.setCursor(Qt.PointingHandCursor)
        bp.setStyleSheet(
            f"QPushButton{{background:rgba(245,158,11,0.10);color:{AMBER};"
            f"border:none;border-radius:8px;font-size:14px;font-weight:800;}}"
            f"QPushButton:hover{{background:rgba(245,158,11,0.26);}}")

        bm.clicked.connect(self._dec)
        bp.clicked.connect(self._inc)
        qty_row.addWidget(bm); qty_row.addWidget(self._qty_lbl); qty_row.addWidget(bp)
        qty_col.addLayout(qty_row)

        # Remove btn — prominent red button with trash icon
        br = QPushButton("  Remove")
        br.setIcon(_icon("bin"))
        br.setIconSize(QSize(14, 14))
        br.setFixedHeight(30)
        br.setMinimumWidth(90)
        br.setCursor(Qt.PointingHandCursor)
        br.setStyleSheet(
            f"QPushButton{{background:rgba(239,68,68,0.10);color:#EF4444;"
            f"border:1.5px solid rgba(239,68,68,0.30);border-radius:8px;"
            f"font-size:11px;font-weight:700;padding:0 10px;}}"
            f"QPushButton:hover{{background:#EF4444;color:white;"
            f"border-color:#EF4444;}}")
        br.clicked.connect(lambda: self.removed.emit(self._pid))
        qty_col.addWidget(br, 0, Qt.AlignCenter)
        qty_col.addStretch()
        lay.addLayout(qty_col, 0)

    def _inc(self):
        self._qty += 1
        self._qty_lbl.setText(str(self._qty))
        self._lt.setText(f"₱{self._price * self._qty:,.2f}")
        self.qty_changed.emit(self._pid, self._qty)

    def _dec(self):
        if self._qty <= 1:
            self.removed.emit(self._pid); return
        self._qty -= 1
        self._qty_lbl.setText(str(self._qty))
        self._lt.setText(f"₱{self._price * self._qty:,.2f}")
        self.qty_changed.emit(self._pid, self._qty)


# ═══════════════════════════════════════════════════════════════
#  CART DRAWER  (slides in from the right)
# ═══════════════════════════════════════════════════════════════
class CartDrawer(QFrame):
    checkout_requested = pyqtSignal()
    closed = pyqtSignal()

    DRAWER_W = 400

    def __init__(self, user_id=None, parent=None):
        super().__init__(parent)
        self._user_id = user_id
        self._cart = []   # list of dicts: {pid, name, price, qty, img_blob}
        self.setFixedWidth(self.DRAWER_W)
        self.setStyleSheet(
            f"QFrame{{background:{_c('CARD_BG')};border:none;}}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────
        hdr = QFrame()
        hdr.setFixedHeight(64)
        hdr.setStyleSheet(
            f"QFrame{{background:{_c('CARD_BG')};border:none;}}")
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(20, 0, 14, 0)

        title = QLabel("🛒  Shopping Cart")
        title.setStyleSheet(
            f"font-size:16px;font-weight:800;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;border:none;")
        hl.addWidget(title, 1)

        self._badge = QLabel("0")
        self._badge.setFixedSize(28, 28)
        self._badge.setAlignment(Qt.AlignCenter)
        self._badge.setStyleSheet(
            f"background:{AMBER};color:#111;font-size:12px;font-weight:800;"
            f"border-radius:14px;border:none;")
        hl.addWidget(self._badge, 0, Qt.AlignVCenter)
        hl.addSpacing(8)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(32, 32); btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet(
            f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};"
            f"border:none;border-radius:16px;font-size:14px;font-weight:bold;}}"
            f"QPushButton:hover{{background:rgba(239,68,68,0.12);color:#EF4444;}}")
        btn_close.clicked.connect(self.closed.emit)
        hl.addWidget(btn_close)
        root.addWidget(hdr)

        # ── Scroll area for items ─────────────────────────────
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(
            f"QScrollArea{{background:transparent;border:none;}}"
            f"QScrollBar:vertical{{width:5px;background:transparent;}}"
            f"QScrollBar::handle:vertical{{background:rgba(245,158,11,0.35);"
            f"border-radius:2px;min-height:20px;}}"
            f"QScrollBar::add-line:vertical,"
            f"QScrollBar::sub-line:vertical{{height:0;}}")
        self._items_widget = QWidget()
        self._items_widget.setStyleSheet("background:transparent;")
        self._items_layout = QVBoxLayout(self._items_widget)
        self._items_layout.setSpacing(8)
        self._items_layout.setContentsMargins(14, 14, 14, 14)
        self._items_layout.setAlignment(Qt.AlignTop)
        self._scroll.setWidget(self._items_widget)
        root.addWidget(self._scroll, 1)

        # ── Empty state ───────────────────────────────────────
        self._empty_lbl = QLabel("Your cart is empty")
        self._empty_lbl.setAlignment(Qt.AlignCenter)
        self._empty_lbl.setStyleSheet(
            f"font-size:14px;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;padding:40px;")
        self._items_layout.addWidget(self._empty_lbl)

        # ── Footer (total + checkout) ─────────────────────────
        ftr = QFrame()
        ftr.setStyleSheet(
            f"QFrame{{background:{_c('CARD_BG')};border:none;}}")
        fl = QVBoxLayout(ftr)
        fl.setContentsMargins(20, 14, 20, 16)
        fl.setSpacing(10)

        total_row = QHBoxLayout()
        tl = QLabel("Total")
        tl.setStyleSheet(
            f"font-size:14px;font-weight:700;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")
        self._total_lbl = QLabel("₱0.00")
        self._total_lbl.setStyleSheet(
            f"font-size:22px;font-weight:800;color:{AMBER};"
            f"background:transparent;border:none;")
        total_row.addWidget(tl); total_row.addStretch()
        total_row.addWidget(self._total_lbl)
        fl.addLayout(total_row)

        self._item_count_lbl = QLabel("0 items")
        self._item_count_lbl.setStyleSheet(
            f"font-size:11px;font-weight:600;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")
        fl.addWidget(self._item_count_lbl)

        # Payment Method Selector
        pay_lbl = QLabel("Payment Method")
        pay_lbl.setStyleSheet(f"font-size:11px;font-weight:700;color:{_c('TEXT_MUTED')};text-transform:uppercase;")
        fl.addWidget(pay_lbl)
        
        self.cmb_payment = QComboBox()
        self.cmb_payment.addItems(["Wallet"])
        self.cmb_payment.setFixedHeight(40)
        self.cmb_payment.setStyleSheet(styles.combo_style())
        self.cmb_payment.setEnabled(False)  # Lock to Wallet only
        fl.addWidget(self.cmb_payment)

        self.btn_checkout = QPushButton("  Checkout All")
        self.btn_checkout.setFixedHeight(50)
        self.btn_checkout.setCursor(Qt.PointingHandCursor)
        self.btn_checkout.setStyleSheet(
            f"QPushButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {AMBER},stop:1 {ORANGE});"
            f"color:#111;border:none;border-radius:12px;"
            f"font-size:15px;font-weight:800;}}"
            f"QPushButton:hover{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 #FBBF24,stop:1 {AMBER});}}"
            f"QPushButton:pressed{{background:{ORANGE};color:white;}}")
        self.btn_checkout.clicked.connect(self.checkout_requested.emit)
        fl.addWidget(self.btn_checkout)

        btn_clear = QPushButton("Clear Cart")
        btn_clear.setFixedHeight(32); btn_clear.setCursor(Qt.PointingHandCursor)
        btn_clear.setStyleSheet(
            f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};"
            f"border:none;font-size:12px;font-weight:600;}}"
            f"QPushButton:hover{{color:#EF4444;}}")
        btn_clear.clicked.connect(self._clear_cart)
        fl.addWidget(btn_clear, 0, Qt.AlignCenter)
        root.addWidget(ftr)

    # ── Cart operations ───────────────────────────────────────
    def set_user_id(self, uid):
        """Set the user id for DB persistence."""
        self._user_id = uid

    def load_from_db(self):
        """Load saved cart items from the database."""
        if not self._user_id:
            return
        try:
            rows = get_cart_db(self._user_id)
            self._cart = []
            for r in rows:
                self._cart.append({
                    "pid": r["pid"],
                    "name": r["name"],
                    "price": float(r["price"]),
                    "qty": int(r["qty"]),
                    "img_blob": r.get("img_blob"),
                })
            self._rebuild()
        except Exception as e:
            print(f"[Cart] load_from_db error: {e}")

    def add_item(self, pid, name, price, qty, img_blob):
        # If already in cart, increment qty
        for item in self._cart:
            if item["pid"] == pid:
                item["qty"] += qty
                if self._user_id:
                    update_cart_qty_db(self._user_id, pid, item["qty"])
                self._rebuild(); return
        self._cart.append({
            "pid": pid, "name": name, "price": price,
            "qty": qty, "img_blob": img_blob,
        })
        if self._user_id:
            add_to_cart_db(self._user_id, pid, qty)
        self._rebuild()

    def get_cart(self):
        return list(self._cart)

    def cart_count(self):
        return sum(item["qty"] for item in self._cart)

    def clear(self):
        if self._user_id:
            clear_cart_db(self._user_id)
        self._cart.clear()
        self._rebuild()

    def _clear_cart(self):
        if self._user_id:
            clear_cart_db(self._user_id)
        self._cart.clear()
        self._rebuild()

    def _on_qty_changed(self, pid, new_qty):
        for item in self._cart:
            if item["pid"] == pid:
                item["qty"] = new_qty; break
        if self._user_id:
            update_cart_qty_db(self._user_id, pid, new_qty)
        self._rebuild()

    def _on_removed(self, pid):
        self._cart = [i for i in self._cart if i["pid"] != pid]
        if self._user_id:
            remove_from_cart_db(self._user_id, pid)
        self._rebuild()

    def _rebuild(self):
        # Clear layout
        while self._items_layout.count():
            it = self._items_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if not self._cart:
            self._empty_lbl = QLabel("Your cart is empty")
            self._empty_lbl.setAlignment(Qt.AlignCenter)
            self._empty_lbl.setStyleSheet(
                f"font-size:14px;color:{_c('TEXT_MUTED')};"
                f"background:transparent;border:none;padding:40px;")
            self._items_layout.addWidget(self._empty_lbl)
        else:
            for item in self._cart:
                row = _CartItemRow(item)
                row.qty_changed.connect(self._on_qty_changed)
                row.removed.connect(self._on_removed)
                self._items_layout.addWidget(row)

        total = sum(i["price"] * i["qty"] for i in self._cart)
        count = sum(i["qty"] for i in self._cart)
        self._total_lbl.setText(f"₱{total:,.2f}")
        self._badge.setText(str(count))
        self._item_count_lbl.setText(
            f"{len(self._cart)} item{'s' if len(self._cart) != 1 else ''} · {count} units")


# ═══════════════════════════════════════════════════════════════
#  RECORD SALE TAB  (Amazon-style shop)
# ═══════════════════════════════════════════════════════════════
class RecordSaleTab(QWidget):
    def __init__(self, user=None):
        super().__init__()
        self._user = user
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._all_rows = []
        self._cards = []

        # ── Main layout (stacked: grid + cart overlay) ────────
        main_lay = QHBoxLayout(self)
        main_lay.setContentsMargins(0, 0, 0, 0)
        main_lay.setSpacing(0)

        # ── Left: browsable content ───────────────────────────
        content = QWidget()
        content.setStyleSheet("background:transparent;")
        content_lay = QVBoxLayout(content)
        content_lay.setContentsMargins(28, 22, 28, 16)
        content_lay.setSpacing(12)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("Shop")
        title.setProperty("title", True)
        sub = QLabel("Browse products and add them to your cart")
        sub.setProperty("subtitle", True)
        hv = QVBoxLayout(); hv.setSpacing(2)
        hv.addWidget(title); hv.addWidget(sub)
        hdr.addLayout(hv, 1)

        # Cart button in header
        self._cart_btn = QPushButton("  🛒  Cart")
        self._cart_btn.setFixedHeight(42)
        self._cart_btn.setCursor(Qt.PointingHandCursor)
        self._cart_btn.setStyleSheet(
            f"QPushButton{{background:rgba(245,158,11,0.10);color:{AMBER};"
            f"border:1.5px solid rgba(245,158,11,0.30);border-radius:12px;"
            f"font-size:13px;font-weight:700;padding:0 18px;}}"
            f"QPushButton:hover{{background:rgba(245,158,11,0.22);}}")
        self._cart_btn.clicked.connect(self._toggle_cart)

        self._cart_badge = QLabel("0")
        self._cart_badge.setFixedSize(24, 24)
        self._cart_badge.setAlignment(Qt.AlignCenter)
        self._cart_badge.setStyleSheet(
            f"background:{AMBER};color:#111;font-size:11px;font-weight:800;"
            f"border-radius:12px;border:none;")
        self._cart_badge.hide()

        hdr.addWidget(self._cart_btn, 0, Qt.AlignVCenter)
        hdr.addSpacing(4)
        hdr.addWidget(self._cart_badge, 0, Qt.AlignVCenter)
        content_lay.addLayout(hdr)

        # Toolbar
        tb = QHBoxLayout(); tb.setSpacing(10)

        # Search bar with icon
        search_wrap = QFrame()
        search_wrap.setFixedHeight(40)
        search_wrap.setStyleSheet(
            f"QFrame{{background:{_c('INPUT_BG')};border:1.5px solid {_c('BORDER')};"
            f"border-radius:10px;}}"
            f"QFrame:focus-within{{border:1.5px solid {AMBER};}}")
        search_lay = QHBoxLayout(search_wrap)
        search_lay.setContentsMargins(10, 0, 10, 0)
        search_lay.setSpacing(8)

        search_icon_lbl = QLabel()
        search_icon_lbl.setFixedSize(20, 20)
        search_icon_lbl.setPixmap(_icon_pixmap("search", 18))
        search_icon_lbl.setStyleSheet("background:transparent;border:none;")
        search_lay.addWidget(search_icon_lbl, 0, Qt.AlignVCenter)

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search products…")
        self.search_box.setFixedHeight(36)
        self.search_box.setCursor(Qt.IBeamCursor)
        self.search_box.setStyleSheet(
            f"QLineEdit{{background:transparent;border:none;"
            f"color:{_c('TEXT_PRIMARY')};font-size:13px;}}")
        self.search_box.textChanged.connect(self._apply_filter)
        search_lay.addWidget(self.search_box, 1)

        self.cmb_cat = QComboBox()
        self.cmb_cat.setFixedHeight(40)
        self.cmb_cat.setFixedWidth(180)
        self.cmb_cat.setCursor(Qt.PointingHandCursor)
        self.cmb_cat.addItem("All Categories")
        self.cmb_cat.setStyleSheet(combo_style())
        self.cmb_cat.currentIndexChanged.connect(self._apply_filter)

        self.cmb_sort = QComboBox()
        self.cmb_sort.setFixedHeight(40)
        self.cmb_sort.setFixedWidth(180)
        self.cmb_sort.setCursor(Qt.PointingHandCursor)
        for s in ["Name A→Z", "Price: Low→High", "Price: High→Low",
                   "Stock: Low→High", "Stock: High→Low"]:
            self.cmb_sort.addItem(s)
        self.cmb_sort.setStyleSheet(combo_style())
        self.cmb_sort.currentIndexChanged.connect(self._apply_filter)

        tb.addWidget(search_wrap, 1)
        tb.addWidget(self.cmb_cat)
        tb.addWidget(self.cmb_sort)
        content_lay.addLayout(tb)

        # Legend
        leg = QHBoxLayout(); leg.setSpacing(12)
        for color, text in [("#10B981", "● In Stock"),
                            ("#F97316", "● Low Stock"),
                            ("#EF4444", "● Out of Stock")]:
            l = QLabel(text)
            l.setStyleSheet(
                f"color:{color};font-size:11px;font-weight:600;"
                f"background:transparent;border:none;")
            leg.addWidget(l)
        leg.addStretch()
        self._grid_count = QLabel("")
        self._grid_count.setStyleSheet(
            f"font-size:11px;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")
        leg.addWidget(self._grid_count)
        content_lay.addLayout(leg)

        # Grid scroll area
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(
            f"QScrollArea{{background:transparent;border:none;}}"
            f"QScrollBar:vertical{{width:6px;background:transparent;}}"
            f"QScrollBar::handle:vertical{{background:rgba(245,158,11,0.35);"
            f"border-radius:3px;min-height:20px;}}"
            f"QScrollBar::add-line:vertical,"
            f"QScrollBar::sub-line:vertical{{height:0;}}")
        self._grid_widget = QWidget()
        self._grid_widget.setStyleSheet("background:transparent;")
        self._grid_layout = QGridLayout(self._grid_widget)
        self._grid_layout.setSpacing(14)
        self._grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._scroll.setWidget(self._grid_widget)
        content_lay.addWidget(self._scroll, 1)

        self._empty_lbl = QLabel("No products found")
        self._empty_lbl.setAlignment(Qt.AlignCenter)
        self._empty_lbl.setStyleSheet(
            f"font-size:14px;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")
        self._empty_lbl.hide()
        content_lay.addWidget(self._empty_lbl)

        main_lay.addWidget(content, 1)

        # ── Right: Cart drawer (hidden by default) ────────────
        user_id = self._user["id"] if self._user else None
        self._cart_drawer = CartDrawer(user_id=user_id)
        self._cart_drawer.closed.connect(self._hide_cart)
        self._cart_drawer.checkout_requested.connect(self._checkout)
        self._cart_drawer.hide()
        main_lay.addWidget(self._cart_drawer, 0)

        self._cart_visible = False

    # ── Cart toggle ───────────────────────────────────────────
    def _toggle_cart(self):
        if self._cart_visible:
            self._hide_cart()
        else:
            self._show_cart()

    def _show_cart(self):
        self._cart_drawer.show()
        self._cart_visible = True

    def _hide_cart(self):
        self._cart_drawer.hide()
        self._cart_visible = False

    def _update_cart_badge(self):
        count = self._cart_drawer.cart_count()
        if count > 0:
            self._cart_badge.setText(str(count))
            self._cart_badge.show()
        else:
            self._cart_badge.hide()

    # ── Grid helpers ──────────────────────────────────────────
    def _clear_grid(self):
        while self._grid_layout.count():
            it = self._grid_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._cards.clear()

    def _populate_grid(self, rows):
        self._clear_grid()
        if not rows:
            self._empty_lbl.show()
            self._grid_count.setText("0 products")
            return
        self._empty_lbl.hide()
        avail_w = max(400, self._scroll.viewport().width() - 20)
        cols = max(2, avail_w // (CARD_W + 14))
        for idx, row in enumerate(rows):
            pid, name, cat, price, stock = row[0], row[1], row[2], row[3], row[4]
            img_blob = row[6] if len(row) > 6 else None
            card = ShopProductCard(pid, name, cat, price, stock, img_blob)
            card.clicked.connect(self._on_card_clicked)

            # Fade-in animation
            opacity_fx = QGraphicsOpacityEffect(card)
            opacity_fx.setOpacity(0.0)
            card.setGraphicsEffect(opacity_fx)
            anim = QPropertyAnimation(opacity_fx, b"opacity", card)
            anim.setDuration(200)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            QTimer.singleShot(min(idx * 20, 300), anim.start)

            r, ci = divmod(idx, cols)
            self._grid_layout.addWidget(card, r, ci)
            self._cards.append(card)
        self._grid_count.setText(f"{len(rows)} products")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._all_rows:
            QTimer.singleShot(50, self._apply_filter)

    # ── Card clicked → detail popup ───────────────────────────
    def _on_card_clicked(self, pid):
        row = next((r for r in self._all_rows if r[0] == pid), None)
        if row is None:
            return
        dlg = ProductDetailDialog(row, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            action = dlg.get_action()
            qty = dlg.get_qty()
            if action == ProductDetailDialog.ACTION_CART:
                self._add_to_cart(row, qty)
            elif action == ProductDetailDialog.ACTION_BUY:
                self._buy_now(row, qty)

    # ── Add to cart ───────────────────────────────────────────
    def _add_to_cart(self, row, qty):
        pid, name, price, stock = row[0], row[1], row[3], row[4]
        img_blob = row[6] if len(row) > 6 else None

        # Check stock
        existing_qty = 0
        for item in self._cart_drawer.get_cart():
            if item["pid"] == pid:
                existing_qty = item["qty"]
                break
        if existing_qty + qty > stock:
            WarnDialog("Insufficient Stock",
                       f"You already have {existing_qty} in your cart.\n"
                       f"Only {stock} unit(s) of '{name}' available.",
                       parent=self).exec_()
            return

        self._cart_drawer.add_item(pid, name, price, qty, img_blob)
        self._update_cart_badge()

        # Show cart if not already visible
        if not self._cart_visible:
            self._show_cart()

    # ── Buy now (single item, immediate sale) ─────────────────
    def _buy_now(self, row, qty):
        pid, name, price, stock = row[0], row[1], row[3], row[4]
        if stock == 0:
            WarnDialog("Out of Stock",
                       f"'{name}' is currently out of stock.",
                       parent=self).exec_()
            return
        if qty > stock:
            WarnDialog("Insufficient Stock",
                       f"Only {stock} unit(s) of '{name}' available.\n"
                       f"Please reduce the quantity.",
                       parent=self).exec_()
            return
        total = price * qty
        buyer_id = self._user["id"] if self._user else None
        
        # Exclusively use Wallet as this is an online system
        pay_method = "Wallet"

        # Check wallet balance before placing the order
        balance = get_wallet_balance_db(buyer_id) if buyer_id else 0.0
        if balance < total:
            WarnDialog("Insufficient Balance",
                       f"Your wallet balance is not enough for this purchase.\n\n"
                       f"Available : ₱{balance:,.2f}\n"
                       f"Required  : ₱{total:,.2f}\n\n"
                       f"Please cash-in ₱{total - balance:,.2f} or more first.",
                       parent=self).exec_()
            return
        
        status, msg, _ = record_sale_db(pid, qty, price, buyer_id, pay_method)
        if status != "SUCCESS":
            WarnDialog("Transaction Failed",
                       f"Could not complete purchase:\n{msg}",
                       parent=self).exec_()
            return

        SuccessDialog("Order Placed",
                      f"Product  :  {name}\n"
                      f"Qty         :  {qty}\n"
                      f"Total      :  ₱{total:,.2f}\n\n"
                      "Your order is pending administrator approval.",
                      parent=self).exec_()
        self.refresh()

    # ── Checkout (batch) ──────────────────────────────────────
    def _checkout(self):
        cart = self._cart_drawer.get_cart()
        if not cart:
            WarnDialog("Cart Empty",
                       "Add some products to your cart first.",
                       parent=self).exec_()
            return

        # Validate all stock levels using stored procedure
        errors = []
        buyer_id = self._user["id"] if self._user else None
        try:
            if buyer_id:
                validations = validate_cart_stock_db(buyer_id)
                for v in validations:
                    if v["status"] == "MISSING":
                        errors.append(f"'{v['name']}' no longer exists")
                    elif v["status"] == "INSUFFICIENT":
                        errors.append(
                            f"'{v['name']}' — only {v['available_stock']} available "
                            f"(you have {v['cart_qty']} in cart)")
            else:
                # Fallback for guest (shouldn't happen)
                with get_connection() as conn:
                    for item in cart:
                        row = conn.execute(
                            "SELECT stock FROM products WHERE id=%s",
                            (item["pid"],)).fetchone()
                        if row is None:
                            errors.append(f"'{item['name']}' no longer exists")
                        elif row["stock"] < item["qty"]:
                            errors.append(
                                f"'{item['name']}' — only {row['stock']} available "
                                f"(you have {item['qty']} in cart)")
        except Exception as e:
            WarnDialog("Database Error",
                       f"Could not validate stock:\n{e}",
                       parent=self).exec_()
            return

        if errors:
            WarnDialog("Stock Issues",
                       "Cannot checkout:\n\n" + "\n".join(errors),
                       parent=self).exec_()
            return

        # All good — commit the batch
        buyer_id = self._user["id"] if self._user else None
        pay_method = self._cart_drawer.cmb_payment.currentText()

        try:
            status, msg = checkout_cart_db(buyer_id, cart, pay_method)
            
            if status != "SUCCESS":
                WarnDialog("Checkout Failed",
                           f"Could not complete checkout:\n{msg}",
                           parent=self).exec_()
                return

            n_items = len(cart)
            n_units = sum(i["qty"] for i in cart)
            grand_total = sum(i["price"] * i["qty"] for i in cart)
            
            self._cart_drawer.clear()
            self._update_cart_badge()
            self._hide_cart()

            SuccessDialog("Order Successful",
                          f"Items     :  {n_items} product{'s' if n_items != 1 else ''}\n"
                          f"Units     :  {n_units}\n"
                          f"Total      :  ₱{grand_total:,.2f}\n\n"
                          "All items are now pending administrator approval.",
                          parent=self).exec_()
            self.refresh()
        except Exception as e:
            WarnDialog("Checkout Failed",
                       f"Transaction error:\n{e}",
                       parent=self).exec_()

    # ── Filter / sort ─────────────────────────────────────────
    def _apply_filter(self):
        query = self.search_box.text().lower()
        cat_sel = self.cmb_cat.currentText()
        sort_sel = self.cmb_sort.currentText()
        rows = list(self._all_rows)
        if cat_sel != "All Categories":
            rows = [r for r in rows if r[2] == cat_sel]
        if query:
            rows = [r for r in rows if query in r[1].lower() or query in r[2].lower()]

        if   sort_sel == "Name A→Z":          rows.sort(key=lambda r: r[1].lower())
        elif sort_sel == "Price: Low→High":   rows.sort(key=lambda r: r[3])
        elif sort_sel == "Price: High→Low":   rows.sort(key=lambda r: r[3], reverse=True)
        elif sort_sel == "Stock: Low→High":   rows.sort(key=lambda r: r[4])
        elif sort_sel == "Stock: High→Low":   rows.sort(key=lambda r: r[4], reverse=True)

        self._populate_grid(rows)

    # ── Refresh (public API, called by MainWindow) ────────────
    def refresh(self):
        # Reload saved cart from database
        self._cart_drawer.load_from_db()
        self._update_cart_badge()

        from database.database import get_shop_products_db
        try:
            rows = get_shop_products_db(True)
        except Exception as e:
            try:
                rows = get_shop_products_db(False)
            except Exception as e2:
                print(f"Shop refresh error: {e2}")
                return
        self._all_rows = [self._row_to_list(r) for r in rows]

        # Sync category combo
        cats = sorted(set(r[2] for r in self._all_rows))
        self.cmb_cat.blockSignals(True)
        cur = self.cmb_cat.currentText()
        self.cmb_cat.clear()
        self.cmb_cat.addItem("All Categories")
        for cat in cats:
            self.cmb_cat.addItem(cat)
        idx = self.cmb_cat.findText(cur)
        self.cmb_cat.setCurrentIndex(max(0, idx))
        self.cmb_cat.blockSignals(False)

        self._apply_filter()
        self._update_cart_badge()

    @staticmethod
    def _row_to_list(r):
        """Convert a dict row from MySQL to a list for backward compatibility."""
        if isinstance(r, dict):
            return [r.get('id'), r.get('name'), r.get('category'),
                    float(r.get('price', 0)), int(r.get('stock', 0)),
                    r.get('description', ''), r.get('image_data')]
        return list(r)
