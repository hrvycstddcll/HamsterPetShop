import os
import math
from datetime import datetime

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QSizePolicy, QPushButton, QMessageBox,
    QApplication, QGridLayout, QScrollArea, QDialog,
    QGraphicsOpacityEffect, QFileDialog, QDateEdit, QProgressDialog
)
import pandas as pd
from PyQt5.QtCore import Qt, QTimer, QRectF, QRect, pyqtSignal, QSize, QEasingCurve, QPropertyAnimation, QPoint, QDate
from PyQt5.QtGui import (
    QColor, QPainter, QBrush, QPen, QLinearGradient,
    QFont, QPainterPath, QPixmap, QIcon
)

_ICONS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), 'assets', 'icons'))

def _icon(name: str) -> QIcon:
    return QIcon(os.path.join(_ICONS_DIR, name))

from database.database import (
    get_connection, blob_to_pixmap, get_user_by_username, get_unread_counts_db,
    get_notification_counts_db, mark_notifications_read_db,
    get_activity_logs_by_date_db, get_login_frequency_by_date_db, get_transactions_by_date_db
)
import styles
from assets.ui.add_product       import AddProductTab
from assets.ui.view_all_products import ViewAllProductsTab
from assets.ui.record_sale       import RecordSaleTab
from assets.ui.view_all_sales    import ViewAllSalesTab
from assets.ui.edit_profile      import EditProfileDialog
from assets.ui.messages          import MessagesTab
from assets.ui.admin_orders      import AdminOrdersTab
from assets.ui.customer_orders   import CustomerOrdersTab
from assets.ui.wallet_tab         import WalletTab
from assets.ui.admin_logs        import LogsTableWidget
from database.database           import get_activity_logs_db, get_login_logs_db

AMBER       = "#F59E0B"
LIGHt_AMBER = "#ffeed2"
ORANGE      = "#F97316"
GREEN       = "#10B981"
DANGER      = "#EF4444"
PURPLE      = "#A78BFA"
BLUE        = "#38BDF8"
PINK        = "#EC4899"

def _c(k): return styles.c(k)


# ── Card ──────────────────────────────────────────────────────
class Card(QFrame):
    def __init__(self, radius=14, parent=None):
        super().__init__(parent)
        self._r = radius
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._inner = QVBoxLayout(self)
        self._inner.setContentsMargins(18, 16, 18, 16)
        self._inner.setSpacing(10)

    @property
    def body_layout(self): return self._inner

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), self._r, self._r)
        if styles.is_dark():
            p.setBrush(QBrush(QColor(28, 30, 42, 248)))
            p.setPen(QPen(QColor(255, 255, 255, 18), 1.0))
        else:
            p.setBrush(QBrush(QColor(255, 255, 255)))
            p.setPen(QPen(QColor(220, 216, 205, 200), 1.0))
        p.drawPath(path)
        p.end()


# ── Alert ─────────────────────────────────────────────────────
class Alert(QDialog):
    def __init__(self, title, message, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        
        card = Card(radius=18)
        card.setMinimumWidth(400)
        card.setMaximumWidth(450)
        lay.addWidget(card)
        
        body = card.body_layout
        
        # Header
        hl = QHBoxLayout()
        ttl = QLabel(title)
        ttl.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {_c('TEXT_PRIMARY')};")
        hl.addWidget(ttl)
        hl.addStretch()
        
        btn_close = QPushButton("×")
        btn_close.setFixedSize(32, 32)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet(f"background: transparent; color: {_c('TEXT_MUTED')}; font-size: 24px; border: none;")
        btn_close.clicked.connect(self.close)
        hl.addWidget(btn_close)
        
        body.addLayout(hl)
        body.addSpacing(10)
        
        # Message
        msg = QLabel(message)
        msg.setWordWrap(True)
        msg.setStyleSheet(f"font-size: 14px; color: {_c('TEXT_PRIMARY')}; line-height: 1.4;")
        body.addWidget(msg)
        body.addSpacing(20)
        
        # Action
        al = QHBoxLayout()
        al.addStretch()
        btn_ok = QPushButton("OK")
        btn_ok.setFixedSize(100, 36)
        btn_ok.setCursor(Qt.PointingHandCursor)
        btn_ok.setStyleSheet(f"""
            QPushButton {{
                background: {AMBER};
                color: #111;
                border-radius: 8px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {ORANGE}; color: white; }}
        """)
        btn_ok.clicked.connect(self.accept)
        al.addWidget(btn_ok)
        body.addLayout(al)

    @staticmethod
    def show_msg(parent, title, message):
        a = Alert(title, message, parent)
        a.exec_()


# ── ExportReportDialog ──────────────────────────────────────────
class ExportReportDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Export Business Intelligence Report")
        self.setFixedSize(400, 250)
        self.setStyleSheet(styles.dialog_style())
        
        lay = QVBoxLayout(self)
        lay.setSpacing(20)
        
        title = QLabel("Select Report Date Range")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        lay.addWidget(title)
        
        form = QGridLayout()
        form.setSpacing(10)
        
        self.start_date = QDateEdit()
        self.start_date.setCalendarPopup(True)
        self.start_date.setDate(QDate.currentDate().addMonths(-1))
        self.start_date.setStyleSheet(styles.date_edit_style())
        self.start_date.calendarWidget().setStyleSheet(styles.calendar_style())
        
        self.end_date = QDateEdit()
        self.end_date.setCalendarPopup(True)
        self.end_date.setDate(QDate.currentDate())
        self.end_date.setStyleSheet(styles.date_edit_style())
        self.end_date.calendarWidget().setStyleSheet(styles.calendar_style())
        
        form.addWidget(QLabel("Start Date:"), 0, 0)
        form.addWidget(self.start_date, 0, 1)
        form.addWidget(QLabel("End Date:"), 1, 0)
        form.addWidget(self.end_date, 1, 1)
        
        lay.addLayout(form)
        
        btn_lay = QHBoxLayout()
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setProperty("secondary", True)
        self.btn_cancel.clicked.connect(self.reject)
        
        self.btn_export = QPushButton("Export Report")
        self.btn_export.clicked.connect(self.accept)
        
        btn_lay.addWidget(self.btn_cancel)
        btn_lay.addWidget(self.btn_export)
        lay.addLayout(btn_lay)

    def get_dates(self):
        return (
            self.start_date.date().toPyDate().strftime("%Y-%m-%d 00:00:00"),
            self.end_date.date().toPyDate().strftime("%Y-%m-%d 23:59:59")
        )


# ── CollapsibleLogCard ────────────────────────────────────────
class CollapsibleLogCard(Card):
    def __init__(self, title_text, log_type, parent=None):
        super().__init__(radius=14, parent=parent)
        self.log_type = log_type
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        
        # Header layout
        header = QHBoxLayout()
        title = QLabel(title_text)
        title.setStyleSheet(
            f"font-size:18px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;")
        
        self.btn_toggle = QPushButton("Show More")
        self.btn_toggle.setCursor(Qt.PointingHandCursor)
        self.btn_toggle.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {AMBER};
                border: 1px solid {AMBER};
                border-radius: 6px;
                padding: 4px 12px;
                font-size: 13px; font-weight: 700;
            }}
            QPushButton:hover {{
                background: rgba(245,158,11,0.1);
            }}
        """)
        self.btn_toggle.clicked.connect(self._toggle)
        

        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.btn_toggle)
        self.body_layout.addLayout(header)

        # Table
        if self.log_type == "activity":
            self.table = LogsTableWidget(["ID", "Table", "Record ID", "Action", "Details", "Date"])
        else:
            self.table = LogsTableWidget(["ID", "User ID", "Username", "Status", "IP Address", "Date"])
            
        self.table.setVisible(False)
        self.table.setMinimumHeight(250)
        self.body_layout.addWidget(self.table)
        
        self.is_expanded = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(5000)

    def _toggle(self):
        self.is_expanded = not self.is_expanded
        self.table.setVisible(self.is_expanded)
        self.btn_toggle.setText("Hide" if self.is_expanded else "Show More")
        
        # In a scroll area, making a widget visible might require adjusting constraints
        # Adjust policy so it expands when visible
        if self.is_expanded:
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.MinimumExpanding)
            self.refresh()
        else:
            self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            
        # Trigger layout update up the chain
        if self.parentWidget():
            self.parentWidget().adjustSize()


    def refresh(self):
        if not self.is_expanded:
            return
            
        if self.log_type == "activity":
            data = get_activity_logs_db()
        else:
            data = get_login_logs_db()
            
        self.table.setRowCount(0)
        for row_data in data:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            if self.log_type == "activity":
                self.table.setItem(row, 0, QTableWidgetItem(str(row_data['log_id'])))
                self.table.setItem(row, 1, QTableWidgetItem(row_data['table_name']))
                self.table.setItem(row, 2, QTableWidgetItem(str(row_data['record_id'])))
                self.table.setItem(row, 3, QTableWidgetItem(row_data['action']))
                self.table.setItem(row, 4, QTableWidgetItem(row_data['details']))
                self.table.setItem(row, 5, QTableWidgetItem(row_data['created_at'].strftime("%Y-%m-%d %H:%M:%S")))
            else:
                self.table.setItem(row, 0, QTableWidgetItem(str(row_data['log_id'])))
                self.table.setItem(row, 1, QTableWidgetItem(str(row_data.get('uid', 'N/A'))))
                self.table.setItem(row, 2, QTableWidgetItem(row_data['username']))
                
                status = row_data.get('status', 'Success')
                status_item = QTableWidgetItem(status)
                if status == 'Failed':
                    status_item.setForeground(QColor("#EF4444")) # DANGER
                else:
                    status_item.setForeground(QColor("#10B981")) # GREEN
                self.table.setItem(row, 3, status_item)
                
                self.table.setItem(row, 4, QTableWidgetItem(row_data.get('ip_address') or 'N/A'))
                self.table.setItem(row, 5, QTableWidgetItem(row_data['login_at'].strftime("%Y-%m-%d %H:%M:%S")))



# ── SparkLine ─────────────────────────────────────────────────
from PyQt5.QtCore import QVariantAnimation, QAbstractAnimation

class SparkLine(QWidget):
    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = color
        self._data: list[float] = []
        self._date_labels: list[str] = []   # e.g. ["Apr 01", "Apr 02", ...]
        self._value_format: str = "{:,.0f}"  # e.g. "₱{:,.2f}" or "{:,} units"
        self._progress = 1.0
        self._mouse_x = -1
        self.setFixedHeight(60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setMouseTracking(True)

    def _on_anim(self, v):
        self._progress = v
        self.update()

    def _format_value(self, val):
        """Format a data value using the configured format string."""
        try:
            return self._value_format.format(val)
        except Exception:
            return f"{val:,.2f}"

    def mouseMoveEvent(self, e):
        old_x = self._mouse_x
        self._mouse_x = e.x()
        if old_x != self._mouse_x:
            self.update()

    def leaveEvent(self, _):
        self._mouse_x = -1
        self.update()

    def push(self, v: float):
        self._data.append(v)
        if len(self._data) > 30:
            self._data.pop(0)
        self._animate()

    def push_history(self, vals: list, date_labels: list = None, value_format: str = None):
        self._data = list(vals[-30:])
        if date_labels:
            self._date_labels = list(date_labels[-30:])
        if value_format:
            self._value_format = value_format
        if len(self._data) == 1:
            self._data = [self._data[0], self._data[0]]
        elif len(self._data) == 0:
            self._data = [0.0, 0.0]
        self._animate()

    def get_stats(self):
        """Return (min, max, avg) of current data for external display."""
        if not self._data:
            return 0.0, 0.0, 0.0
        return min(self._data), max(self._data), sum(self._data) / len(self._data)

    def _animate(self):
        self._anim.stop()
        self._anim.start()

    def paintEvent(self, _):
        if len(self._data) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        mn, mx = min(self._data), max(self._data)
        rng = mx - mn or 1.0

        # ── Y-axis range labels (min / max) ───────────────────
        range_font = QFont("Segoe UI", 8)
        range_font.setWeight(QFont.Medium)
        p.setFont(range_font)
        fm = p.fontMetrics()
        label_w = max(fm.horizontalAdvance(self._format_value(mx)),
                      fm.horizontalAdvance(self._format_value(mn)), 32)
        chart_left = label_w + 6
        chart_w = w - chart_left

        # Draw faint range labels on the left
        p.setPen(QColor(_c('TEXT_MUTED')))
        p.setOpacity(0.55)
        p.drawText(QRectF(0, 0, label_w, 14), Qt.AlignLeft | Qt.AlignTop,
                   self._format_value(mx))
        p.drawText(QRectF(0, h - 14, label_w, 14), Qt.AlignLeft | Qt.AlignBottom,
                   self._format_value(mn))
        p.setOpacity(1.0)

        # ── Build points ──────────────────────────────────────
        pts = []
        visible_count = max(2, int(len(self._data) * self._progress))
        
        min_idx, max_idx = 0, 0
        for i in range(visible_count):
            v = self._data[i]
            x = int(chart_left + i / (len(self._data) - 1) * chart_w)
            y = int((1 - (v - mn) / rng) * (h - 6)) + 3
            pts.append((x, y))
            if v <= self._data[min_idx]:
                min_idx = i
            if v >= self._data[max_idx]:
                max_idx = i

        if not pts: return

        path = QPainterPath()
        path.moveTo(*pts[0])
        for i in range(1, len(pts)):
            x0, y0 = pts[i - 1]
            x1, y1 = pts[i]
            cx = (x0 + x1) / 2
            path.cubicTo(cx, y0, cx, y1, x1, y1)

        fill_path = QPainterPath(path)
        last_x = pts[-1][0]
        fill_path.lineTo(last_x, h)
        fill_path.lineTo(chart_left, h)
        fill_path.closeSubpath()

        grad = QLinearGradient(0, 0, 0, h)
        c = QColor(self._color)
        c.setAlpha(int(60 * self._progress))
        grad.setColorAt(0, c)
        c2 = QColor(self._color)
        c2.setAlpha(0)
        grad.setColorAt(1, c2)
        p.fillPath(fill_path, QBrush(grad))

        pen = QPen(QColor(self._color), 2)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        
        # Draw end dot
        if self._progress > 0.9:
            p.setBrush(QColor(self._color))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(pts[-1][0]-3, pts[-1][1]-3, 6, 6))

            # Draw min/max marker dots
            if min_idx < len(pts) and max_idx < len(pts) and min_idx != max_idx:
                # Max dot — green tint
                p.setBrush(QColor(GREEN))
                p.setPen(QPen(QColor("white"), 1.5))
                p.drawEllipse(QRectF(pts[max_idx][0]-3.5, pts[max_idx][1]-3.5, 7, 7))
                # Min dot — red tint  
                p.setBrush(QColor("#EF4444"))
                p.drawEllipse(QRectF(pts[min_idx][0]-3.5, pts[min_idx][1]-3.5, 7, 7))
            
        # Draw Scrubber/Cursor
        if 0 <= self._mouse_x <= w:
            p.setOpacity(0.4)
            p.setPen(QPen(QColor(self._color), 1.5, Qt.DashLine))
            p.drawLine(self._mouse_x, 0, self._mouse_x, h)
            
            # Draw point at intersection
            idx = int(((self._mouse_x - chart_left) / chart_w) * (len(self._data) - 1))
            idx = max(0, min(idx, len(pts) - 1))
            if 0 <= idx < len(pts):
                p.setOpacity(1.0)
                
                # Outer halo
                halo_color = QColor(self._color)
                halo_color.setAlpha(80)
                p.setBrush(halo_color)
                p.setPen(Qt.NoPen)
                p.drawEllipse(QRectF(pts[idx][0]-8, pts[idx][1]-8, 16, 16))
                
                # Inner dot
                p.setBrush(QColor(self._color))
                p.setPen(QPen(Qt.white, 2.0))
                p.drawEllipse(QRectF(pts[idx][0]-5, pts[idx][1]-5, 10, 10))

                # Draw custom tooltip box
                import styles
                tip_parts = []
                if idx < len(self._date_labels):
                    tip_parts.append(self._date_labels[idx])
                tip_parts.append(self._format_value(self._data[idx]))
                tooltip_text = " — ".join(tip_parts)
                
                p.setFont(QFont("Segoe UI", 9, QFont.Bold))
                fm = p.fontMetrics()
                tw = fm.horizontalAdvance(tooltip_text) + 20
                th = fm.height() + 12
                
                tx = pts[idx][0] - tw / 2
                ty = pts[idx][1] - th - 16
                
                # Clamp to chart boundaries
                if tx < 0: tx = 0
                elif tx + tw > w: tx = w - tw
                if ty < 0: ty = pts[idx][1] + 16
                
                tip_rect = QRectF(tx, ty, tw, th)
                tip_path = QPainterPath()
                tip_path.addRoundedRect(tip_rect, 6, 6)
                
                is_dark = styles.is_dark()
                bg_c = QColor(30, 32, 44) if is_dark else QColor(255, 255, 255)
                txt_c = QColor(240, 240, 240) if is_dark else QColor(20, 20, 20)
                
                # Shadow
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 30 if not is_dark else 60))
                p.drawRoundedRect(tip_rect.translated(0, 3), 6, 6)
                
                # Box
                p.fillPath(tip_path, QBrush(bg_c))
                p.setPen(QPen(QColor(self._color), 1.5))
                p.drawPath(tip_path)
                
                # Text
                p.setPen(QPen(txt_c))
                p.drawText(tip_rect, Qt.AlignCenter, tooltip_text)
            
        p.end()


# ── TopProductsChart ──────────────────────────────────────────
class TopProductsChart(QWidget):
    """
    Fully adaptive bar chart (Static).
    """
    _MIN_H = 180

    def __init__(self, color: str, parent=None):
        super().__init__(parent)
        self._color = color
        self._data: list = []
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(self._MIN_H)

    def update_data(self, new_data: list):
        self._data = new_data
        self.update()

    def sizeHint(self):
        return QSize(400, max(self._MIN_H, len(self._data) * 56))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self._data:
            p.setPen(QColor(_c("TEXT_MUTED")))
            p.setFont(QFont("Segoe UI", 11, QFont.Medium))
            p.drawText(self.rect(), Qt.AlignCenter, "No product data available yet")
            p.end()
            return
        w, h = self.width(), self.height()
        n = len(self._data)

        padding_x = 15
        available_w = w - (padding_x * 2)

        total_rows = n if n > 0 else 1
        row_h = (h - 20) // total_rows

        text_zone_h = int(row_h * 0.4)
        bar_h = max(6, int(row_h * 0.15))

        max_val = max(item[1] for item in self._data) or 1

        for i, (name, val) in enumerate(self._data):
            row_top = (i * row_h) + 10

            # Name label
            p.setOpacity(0.8)
            p.setPen(QPen(QColor(_c("TEXT_PRIMARY")), 1.0))
            p.setFont(QFont("Segoe UI", 9, QFont.Medium))
            name_rect = QRect(padding_x, row_top, available_w, text_zone_h)
            p.drawText(name_rect, Qt.AlignLeft | Qt.AlignBottom, name)

            # Value label
            p.setPen(QPen(QColor(_c("TEXT_MUTED")), 1.0))
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            p.drawText(name_rect, Qt.AlignRight | Qt.AlignBottom, str(val))

            # Bar track
            bar_y = row_top + text_zone_h + 6
            draw_w = int((val / max_val) * available_w)
            
            track_path = QPainterPath()
            track_path.addRoundedRect(QRectF(padding_x, bar_y, available_w, bar_h), bar_h / 2, bar_h / 2)
            track_color = QColor(240, 240, 245) if not styles.is_dark() else QColor(45, 48, 65)
            p.setOpacity(0.5)
            p.fillPath(track_path, track_color)

            # Progress bar
            bar_path = QPainterPath()
            bar_path.addRoundedRect(QRectF(padding_x, bar_y, draw_w, bar_h), bar_h / 2, bar_h / 2)

            p.setOpacity(1.0)
            bar_grad = QLinearGradient(padding_x, 0, padding_x + draw_w, 0)
            bar_grad.setColorAt(0, QColor(self._color))
            bar_grad.setColorAt(1, QColor(ORANGE))
            p.fillPath(bar_path, QBrush(bar_grad))

        p.end()


# ── DonutChart ────────────────────────────────────────────────
class DonutChart(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(180)
        self._vals       = [0.0, 0.0, 0.0, 0.0]
        self._raw_vals   = [0.0, 0.0, 0.0, 0.0]
        self._colors     = [AMBER, GREEN, PURPLE, BLUE]
        self._labels_txt = ["", "", "", ""]
        self._progress   = 0.0
        self._hover_idx  = -1

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutExpo)
        self._anim.valueChanged.connect(self._on_anim)
        self.setMouseTracking(True)

    def _on_anim(self, v):
        self._progress = v
        self.update()

    def mouseMoveEvent(self, e):
        old = self._hover_idx
        w, h = self.width(), self.height()
        cx, cy = w // 2, h // 2
        
        dx = e.x() - cx
        dy = cy - e.y() # inverted Y
        dist = math.sqrt(dx*dx + dy*dy)
        
        R = int(min(w, h) * 0.38)
        thick = int(R * 0.36)
        
        if R - thick < dist < R + 10:
            angle = math.degrees(math.atan2(dy, dx))
            if angle < 0: angle += 360
            
            # Map math angle to clockwise degrees starting from 90 (which is how drawArc draws)
            deg_cw = (90 - angle) % 360
            
            total = sum(self._vals) or 1.0
            accum = 0.0
            found = -1
            for i, v in enumerate(self._vals):
                span = (v / total) * 360.0
                if accum <= deg_cw <= accum + span:
                    found = i
                    break
                accum += span
            self._hover_idx = found
        else:
            self._hover_idx = -1
            
        if old != self._hover_idx:
            self.update()

    def leaveEvent(self, _):
        self._hover_idx = -1
        self.update()

    def set_values(self, cat_revenues: list):
        if not cat_revenues:
            self._vals = [0.0] * 4
            self._raw_vals = [0.0] * 4
            self._labels_txt = [""] * 4
            self.update()
            return

        total = max(1.0, sum(float(v) for _, v in cat_revenues))
        self._vals       = [float(v) / total * 100 for _, v in cat_revenues]
        self._raw_vals   = [float(v) for _, v in cat_revenues]
        self._labels_txt = [str(lbl) for lbl, _ in cat_revenues]
        while len(self._vals) < 4:
            self._vals.append(0.0)
            self._raw_vals.append(0.0)
            self._labels_txt.append("")
        self._vals       = self._vals[:4]
        self._raw_vals   = self._raw_vals[:4]
        self._labels_txt = self._labels_txt[:4]
        
        self._anim.stop()
        self._anim.start()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h   = self.width(), self.height()
        cx, cy = w // 2, h // 2
        
        R      = int(min(w, h) * 0.38)
        thick  = int(R * 0.36)
        total  = sum(self._vals) or 1.0
        angle  = 90.0

        for i, (v, color) in enumerate(zip(self._vals, self._colors)):
            if v <= 0:
                continue
            
            is_hovered = (i == self._hover_idx)
            span = (v / total) * 360.0 * self._progress
            
            # Visual feedback on hover: thicker or exploded
            curr_thick = thick + (4 if is_hovered else 0)
            inner = R - thick // 2
            
            pen  = QPen(QColor(color), curr_thick)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            
            rect = QRectF(cx - inner, cy - inner, inner * 2, inner * 2)
            if is_hovered:
                # Slight explosion
                mid = math.radians(angle - span/2)
                offset = 4
                rect.translate(math.cos(mid)*offset, -math.sin(mid)*offset)
                
            p.drawArc(rect, int(angle * 16), int(-span * 16))
            
            if span > 22 and self._progress > 0.8:
                mid_r = math.radians(angle - span / 2)
                
                # Dot on the outer edge of the slice
                outer_r = inner + thick // 2
                x1 = cx + int(math.cos(mid_r) * outer_r)
                y1 = cy - int(math.sin(mid_r) * outer_r)
                
                # Elbow point
                x2 = cx + int(math.cos(mid_r) * (outer_r + 12))
                y2 = cy - int(math.sin(mid_r) * (outer_r + 12))
                
                # Text point
                is_right = math.cos(mid_r) >= 0
                x3 = x2 + (15 if is_right else -15)
                y3 = y2
                
                # Draw label line
                alpha = int(255 * (self._progress - 0.8) / 0.2)
                c_lbl = QColor(color)
                c_lbl.setAlpha(alpha)
                p.setPen(QPen(c_lbl, 1.5))
                
                p.drawLine(x1, y1, x2, y2)
                p.drawLine(x2, y2, x3, y3)
                
                # Draw label text
                p.setFont(QFont("Segoe UI", 8, QFont.Bold))
                text_rect = QRectF(x3 + (5 if is_right else -45), y3 - 10, 40, 20)
                p.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter if is_right else Qt.AlignRight | Qt.AlignVCenter, f"{int(v)}%")
            
            angle -= (v / total) * 360.0

        import styles
        # Centre label
        p.setFont(QFont("Segoe UI", 10 if self._hover_idx != -1 else 11, QFont.Bold))
        text = "Total Revenue"
        sub  = ""
        
        if self._hover_idx != -1:
            text = self._labels_txt[self._hover_idx]
            if len(text) > 14: text = text[:12] + ".."
            val_pct = int(self._vals[self._hover_idx])
            val_raw = self._raw_vals[self._hover_idx]
            sub = f"₱{val_raw:,.0f} ({val_pct}%)"
        else:
            total_raw = sum(self._raw_vals)
            sub = f"₱{total_raw:,.0f}" if total_raw > 0 else "₱0"
            
        c_text = QColor(styles.c("TEXT_PRIMARY"))
        c_text.setAlpha(int(255 * self._progress))
        p.setPen(c_text)
        
        p.drawText(QRectF(cx - 70, cy - 25, 140, 20), Qt.AlignCenter, text)
        p.setFont(QFont("Segoe UI", 11, QFont.Black))
        p.drawText(QRectF(cx - 70, cy - 2, 140, 25), Qt.AlignCenter, sub)
            
        p.end()


# ── KpiCard ───────────────────────────────────────────────────
_ICON_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "assets", "icons")

class KpiCard(QFrame):
    clicked = pyqtSignal()
    
    def __init__(self, label, icon_file, color, parent=None):
        super().__init__(parent)
        self._color = color
        self._target_val = 0.0
        self._display_val = 0.0
        self._prefix = ""
        self._is_currency = False
        self._is_hovered = False
        
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(180)
        self.setCursor(Qt.PointingHandCursor)
        self._apply_style()

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 18, 16, 0)
        root.setSpacing(6)

        header = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(40, 40)
        icon_lbl.setAlignment(Qt.AlignCenter)
        px = QPixmap(os.path.join(_ICON_DIR, icon_file))
        if not px.isNull():
            px = px.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            icon_lbl.setPixmap(px)
        else:
            bc = QColor(color)
            icon_lbl.setText(icon_file[0].upper())
            icon_lbl.setStyleSheet(
                f"QLabel{{background:rgba({bc.red()},{bc.green()},{bc.blue()},25);"
                f"color:{color};font-size:16px;font-weight:800;"
                f"border-radius:10px;border:none;}}")
        header.addWidget(icon_lbl)
        header.addStretch()
        
        self._trend = QLabel("")
        self._trend.setStyleSheet("font-size:11px; font-weight:700; background:transparent;")
        header.addWidget(self._trend)
        root.addLayout(header)

        lbl = QLabel(label.upper())
        lbl.setStyleSheet(
            f"color:{_c('TEXT_MUTED')};font-size:12px;font-weight:700;"
            f"letter-spacing:1px;background:transparent;border:none;")
        root.addWidget(lbl)

        self._val = QLabel("--")
        self._val.setStyleSheet(
            f"font-size:26px;font-weight:800;color:{color};"
            f"background:transparent;border:none;")
        root.addWidget(self._val)

        root.addStretch()

        self._spark = SparkLine(color)
        root.addWidget(self._spark)

        # Stats summary row (min / max / avg) — hidden until data arrives
        self._stats_row = QWidget()
        self._stats_row.setStyleSheet("background:transparent;")
        stats_lay = QHBoxLayout(self._stats_row)
        stats_lay.setContentsMargins(0, 0, 0, 4)
        stats_lay.setSpacing(0)

        self._stat_period = QLabel("Last 30 days")
        self._stat_period.setStyleSheet(
            f"font-size:9px;font-weight:600;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")

        self._stat_min = QLabel("")
        self._stat_min.setAlignment(Qt.AlignCenter)
        self._stat_min.setStyleSheet(
            f"font-size:9px;font-weight:700;color:#EF4444;"
            f"background:transparent;border:none;")

        self._stat_max = QLabel("")
        self._stat_max.setAlignment(Qt.AlignCenter)
        self._stat_max.setStyleSheet(
            f"font-size:9px;font-weight:700;color:{GREEN};"
            f"background:transparent;border:none;")

        self._stat_avg = QLabel("")
        self._stat_avg.setAlignment(Qt.AlignRight)
        self._stat_avg.setStyleSheet(
            f"font-size:9px;font-weight:700;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")

        stats_lay.addWidget(self._stat_period)
        stats_lay.addStretch()
        stats_lay.addWidget(self._stat_min)
        stats_lay.addSpacing(8)
        stats_lay.addWidget(self._stat_max)
        stats_lay.addSpacing(8)
        stats_lay.addWidget(self._stat_avg)
        self._stats_row.hide()
        root.addWidget(self._stats_row)

        self._count_anim = QVariantAnimation(self)
        self._count_anim.setDuration(1500)
        self._count_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._count_anim.valueChanged.connect(self._update_val_text)

    def _apply_style(self):
        is_dark = styles.is_dark()
        bg   = "rgba(28,30,42,248)" if is_dark else "white"
        bord = "rgba(255,255,255,18)" if is_dark else "rgba(220,216,205,200)"
        hover_bg = "rgba(40,42,56,248)" if is_dark else "rgba(248,249,251,255)"
        curr_bg = hover_bg if self._is_hovered else bg
        curr_bord = self._color if self._is_hovered else bord

        self.setStyleSheet(f"""
            KpiCard {{
                background: {curr_bg};
                border: 1px solid {curr_bord};
                border-top: 3px solid {self._color};
                border-radius: 14px;
            }}
        """)

    def enterEvent(self, _):
        self._is_hovered = True
        self._apply_style()

    def leaveEvent(self, _):
        self._is_hovered = False
        self._apply_style()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)

    def set_value(self, text, trend_text=""):
        # Detect currency
        self._is_currency = text.startswith("P")
        clean = text.replace("P", "").replace(",", "")
        try:
            val = float(clean)
        except:
            val = 0.0
            self._val.setText(text) # fallback
            
        self._target_val = val
        self._count_anim.setStartValue(self._display_val)
        self._count_anim.setEndValue(val)
        self._count_anim.start()

        if trend_text:
            self._trend.setText(trend_text)
            is_up = "+" in trend_text
            t_color = GREEN if is_up else DANGER
            self._trend.setStyleSheet(f"color:{t_color}; font-size:11px; font-weight:700;")
        else:
            self._trend.setText("")

    def _update_val_text(self, v):
        self._display_val = v
        if self._is_currency:
            self._val.setText(f"P{v:,.2f}")
        else:
            self._val.setText(f"{int(v)}")

    def push_spark(self, v: float):
        self._spark.push(v)

    def push_history(self, vals: list, date_labels: list = None, value_format: str = None):
        self._spark.push_history(vals, date_labels, value_format)
        # Update stats row
        mn, mx, avg = self._spark.get_stats()
        fmt = value_format or "{:,.0f}"
        try:
            self._stat_min.setText(f"▼ {fmt.format(mn)}")
            self._stat_max.setText(f"▲ {fmt.format(mx)}")
            self._stat_avg.setText(f"Avg: {fmt.format(avg)}")
        except Exception:
            self._stat_min.setText(f"▼ {mn:,.0f}")
            self._stat_max.setText(f"▲ {mx:,.0f}")
            self._stat_avg.setText(f"Avg: {avg:,.0f}")
        self._stats_row.show()


# ── TxRow ─────────────────────────────────────────────────────
class TxRow(QWidget):
    def __init__(self, name, date, amount, color, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 7, 0, 7)
        lay.setSpacing(10)

        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(
            f"background:{color};border-radius:4px;border:none;")

        info = QVBoxLayout(); info.setSpacing(1)
        nm = QLabel(name)
        nm.setStyleSheet(
            f"font-size:16px;font-weight:600;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;")
        nm.setWordWrap(False)
        dt = QLabel(date)
        dt.setStyleSheet(
            f"font-size:14px;color:{_c('TEXT_MUTED')};background:transparent;")
        info.addWidget(nm); info.addWidget(dt)

        amt = QLabel(amount)
        amt.setStyleSheet(
            f"font-size:20px;font-weight:700;color:{color};"
            f"background:transparent;")
        amt.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        amt.setMinimumWidth(80)

        lay.addWidget(dot, 0, Qt.AlignVCenter)
        lay.addLayout(info, 1)
        lay.addWidget(amt, 0, Qt.AlignVCenter)


# ── DashboardTab ──────────────────────────────────────────────
class DashboardTab(QScrollArea):
    tab_requested = pyqtSignal(int)
    
    def __init__(self, user=None):
        super().__init__()
        self.user = user
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setStyleSheet(f"QScrollArea {{ background: transparent; border: none; }}")

        container = QWidget()
        container.setStyleSheet(f"QWidget {{ background: {_c('BG')}; }}")
        self.setWidget(container)

        root = QVBoxLayout(container)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(20)

        main_h_lay = QHBoxLayout()
        main_h_lay.setContentsMargins(0, 0, 0, 0)
        main_h_lay.setSpacing(20)

        # ── Left column ───────────────────────────────────────
        left = QVBoxLayout(); left.setSpacing(16)

        hdr = QHBoxLayout(); hdr.setSpacing(10)
        t = QLabel("Dashboard")
        t.setProperty("title", True)
        s = QLabel("Live overview of your inventory & sales activity")
        t.setFont(QFont("Segoe UI", 20))
        s.setFont(QFont("Segoe UI", 18))
        hdr.addWidget(t); hdr.addWidget(s); hdr.addStretch()

        if self.user and self.user.get('role') == 'admin':
            self.btn_export = QPushButton(" Export Business Report")
            self.btn_export.setFixedHeight(40)
            self.btn_export.setCursor(Qt.PointingHandCursor)
            self.btn_export.setStyleSheet(f"""
                QPushButton {{
                    background: {AMBER};
                    color: white;
                    border-radius: 8px;
                    padding: 0 16px;
                    font-size: 14px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background: {ORANGE};
                }}
            """)
            self.btn_export.clicked.connect(self._export_report)
            hdr.addWidget(self.btn_export)

        left.addLayout(hdr)

        # KPI row — 3 cards
        self._c_stk = KpiCard("Hamsters and Products in Stock", "stocks.png",  GREEN)
        self._c_sal = KpiCard("Total Sales",                    "sales.png",   ORANGE)
        self._c_rev = KpiCard("Revenue",                        "revenue.png", PURPLE)
        
        self._c_stk.clicked.connect(lambda: self.tab_requested.emit(2)) # Products
        self._c_sal.clicked.connect(lambda: self.tab_requested.emit(4)) # Sales History
        self._c_rev.clicked.connect(lambda: self.tab_requested.emit(4)) # Sales History
        
        kpi = QGridLayout(); kpi.setSpacing(14)
        kpi.addWidget(self._c_stk, 0, 1)
        kpi.addWidget(self._c_sal, 0, 2)
        kpi.addWidget(self._c_rev, 0, 3)
        left.addLayout(kpi)

        # Bottom: low-stock table + top products chart
        bottom = QHBoxLayout(); bottom.setSpacing(16)

        # Low stock card
        self._low_card = Card(radius=14)
        self._low_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._low_card.setMinimumHeight(400)
        self._low_card.setMaximumHeight(480)

        lh = QHBoxLayout()
        lt = QLabel("Low Stock Alerts")
        lt.setStyleSheet(
            f"font-size:18px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;")
        ls = QLabel("5 units or fewer")
        ls.setStyleSheet(
            f"font-size:14px;color:{_c('TEXT_MUTED')};background:transparent;")
        lh.addWidget(lt); lh.addStretch(); lh.addWidget(ls)
        self._low_card.body_layout.addLayout(lh)

        self.low_table = self._make_table(["ID", "Product", "Category", "Stock"])
        self.low_table.setStyleSheet(
            f"QTableWidget{{border:none;background:transparent;"
            f"gridline-color:{_c('BORDER')};}}"
            f"QHeaderView::section{{background:transparent;"
            f"color:{_c('TEXT_MUTED')};font-size:14px;font-weight:700;"
            f"border:none;padding-bottom:6px;}}"
            f"QScrollBar:vertical{{width:4px;background:transparent;}}"
            f"QScrollBar::handle:vertical{{background:rgba(245,158,11,0.35);"
            f"border-radius:2px;}}"
            f"QScrollBar::add-line:vertical,"
            f"QScrollBar::sub-line:vertical{{height:0;}}")
        self._low_card.body_layout.addWidget(self.low_table, 1)
        bottom.addWidget(self._low_card, 3)

        # Top products card — fully adaptive, no fixed/max height
        self._spark_card = Card(radius=14)
        self._spark_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._spark_card.setMinimumHeight(300)

        spark_title = QLabel("Top Selling Products")
        spark_title.setStyleSheet(
            f"font-size:20px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;")

        sh = QVBoxLayout()
        sh.setSpacing(4)
        sh.addWidget(spark_title)
        self._spark_card.body_layout.addLayout(sh)

        self._top_products_chart = TopProductsChart(AMBER)
        self._spark_card.body_layout.addSpacing(16)
        self._spark_card.body_layout.addWidget(self._top_products_chart, 1)
        bottom.addWidget(self._spark_card, 2)
        left.addLayout(bottom)

        # ── Right column ──────────────────────────────────────
        right = QVBoxLayout(); right.setSpacing(16)
        rw = QWidget()
        rw.setMinimumWidth(600)
        rw.setMaximumWidth(660)
        rw.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        rw.setLayout(right)
        rw.setStyleSheet("background:transparent;")

        # Donut / revenue by category
        self._an_card = Card(radius=14)
        self._an_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._an_card.setFixedHeight(290)
        an_title = QLabel("Revenue by Category")
        an_title.setStyleSheet(
            f"font-size:18px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;")
        self._an_card.body_layout.addWidget(an_title)
        self._donut = DonutChart()
        self._donut.setFixedHeight(180)
        self._an_card.body_layout.addWidget(self._donut)

        leg = QHBoxLayout(); leg.setSpacing(8)
        self._leg_labels = []
        for color, txt in [(AMBER, "Products"), (GREEN, "Stock"),
                           (PURPLE, "Sales"),   (BLUE,  "Revenue")]:
            row = QHBoxLayout()
            row.setSpacing(4); row.setContentsMargins(0, 0, 0, 0)
            dot = QLabel()
            dot.setFixedSize(8, 8)
            dot.setStyleSheet(
                f"background:{color};border-radius:4px;border:none;")
            lbl = QLabel(txt)
            lbl.setStyleSheet(
                f"color:{_c('TEXT_MUTED')};font-size:14px;background:transparent;")
            row.addWidget(dot, 0, Qt.AlignVCenter)
            row.addWidget(lbl, 0, Qt.AlignVCenter)
            leg.addLayout(row)
            self._leg_labels.append(lbl)
        leg.addStretch()
        self._an_card.body_layout.addLayout(leg)
        right.addWidget(self._an_card)

        # Recent transactions
        self._tx_card = Card(radius=14)
        self._tx_card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        tx_title = QLabel("Recent Transactions")
        tx_title.setStyleSheet(
            f"font-size:18px;font-weight:700;color:{_c('TEXT_PRIMARY')};"
            f"background:transparent;")
        self._tx_card.body_layout.addWidget(tx_title)

        tx_scroll = QScrollArea()
        tx_scroll.setWidgetResizable(True)
        tx_scroll.setFrameShape(QFrame.NoFrame)
        tx_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tx_scroll.setStyleSheet(
            f"QScrollArea{{background:transparent;border:none;}}"
            f"QScrollBar:vertical{{width:4px;background:transparent;}}"
            f"QScrollBar::handle:vertical{{background:rgba(245,158,11,0.35);"
            f"border-radius:2px;}}"
            f"QScrollBar::add-line:vertical,"
            f"QScrollBar::sub-line:vertical{{height:0;}}")
        self._tx_widget = QWidget()
        self._tx_widget.setStyleSheet("background:transparent;")
        self._tx_layout = QVBoxLayout(self._tx_widget)
        self._tx_layout.setContentsMargins(0, 0, 4, 0)
        self._tx_layout.setSpacing(0)
        self._tx_layout.addStretch()
        tx_scroll.setWidget(self._tx_widget)
        self._tx_card.body_layout.addWidget(tx_scroll, 1)
        right.addWidget(self._tx_card, 1)

        main_h_lay.addLayout(left, 5)
        main_h_lay.addWidget(rw, 2)
        root.addLayout(main_h_lay)

        if self.user and self.user.get('role') == 'admin':
            self._log_act = CollapsibleLogCard("Activity Logs", "activity")
            self._log_log = CollapsibleLogCard("System Login Logs", "login")
            root.addWidget(self._log_act)
            root.addWidget(self._log_log)
        else:
            self._log_act = None
            self._log_log = None

    def _export_report(self):
        dlg = ExportReportDialog(self)
        if dlg.exec_() != QDialog.Accepted:
            return

        start, end = dlg.get_dates()

        path, _ = QFileDialog.getSaveFileName(
            self, "Export BI Report",
            f"Business_Report_{datetime.now().strftime('%Y%m%d')}.xlsx",
            "Excel Files (*.xlsx)"
        )
        if not path:
            return

        progress = QProgressDialog("Generating comprehensive report...", "Cancel", 0, 100, self)
        progress.setStyleSheet(styles.dialog_style())
        progress.setWindowModality(Qt.WindowModal)
        progress.show()
        progress.setValue(10)

        try:
            progress.setLabelText("Fetching Activity Logs...")
            progress.setValue(15)
            activity_data = get_activity_logs_by_date_db(start, end)

            progress.setLabelText("Summarizing User Access...")
            progress.setValue(30)
            access_data = get_login_frequency_by_date_db(start, end)

            progress.setLabelText("Processing Transactions...")
            progress.setValue(45)
            txn_data = get_transactions_by_date_db(start, end)

            progress.setLabelText("Building Excel Report...")
            progress.setValue(60)

            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side, numbers

            # ── Shared style constants ────────────────────────────
            DARK_BLUE  = "1F2937"
            AMBER_HEX  = "F59E0B"
            GREEN_HEX  = "10B981"
            RED_HEX    = "EF4444"
            LIGHT_GRAY = "F3F4F6"
            WHITE      = "FFFFFF"

            hdr_fill = PatternFill(start_color=DARK_BLUE, end_color=DARK_BLUE, fill_type="solid")
            hdr_font = Font(name="Segoe UI", color=WHITE, bold=True, size=11)
            hdr_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

            alt_fill = PatternFill(start_color=LIGHT_GRAY, end_color=LIGHT_GRAY, fill_type="solid")
            body_font = Font(name="Segoe UI", size=10)
            center_align = Alignment(horizontal="center", vertical="center")
            left_align = Alignment(horizontal="left", vertical="center")
            right_align = Alignment(horizontal="right", vertical="center")
            thin_border = Border(
                left=Side(style="thin", color="D1D5DB"),
                right=Side(style="thin", color="D1D5DB"),
                top=Side(style="thin", color="D1D5DB"),
                bottom=Side(style="thin", color="D1D5DB"),
            )

            total_fill = PatternFill(start_color=DARK_BLUE, end_color=DARK_BLUE, fill_type="solid")
            total_font = Font(name="Segoe UI", color=WHITE, bold=True, size=11)

            approved_fill = PatternFill(start_color="D1FAE5", end_color="D1FAE5", fill_type="solid")
            declined_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
            pending_fill  = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")

            def _style_header(ws):
                for cell in ws[1]:
                    cell.fill = hdr_fill
                    cell.font = hdr_font
                    cell.alignment = hdr_align
                    cell.border = thin_border
                ws.freeze_panes = "A2"
                ws.auto_filter.ref = ws.dimensions

            def _auto_width(ws):
                for col in ws.columns:
                    letter = col[0].column_letter
                    max_len = max((len(str(c.value or "")) for c in col), default=8)
                    ws.column_dimensions[letter].width = min(max_len + 4, 55)

            def _style_body(ws, money_cols=None, status_col=None):
                """Apply alternating rows, borders, number formats, and status colors."""
                money_cols = money_cols or []
                for row_idx in range(2, ws.max_row + 1):
                    is_alt = (row_idx % 2 == 0)
                    for cell in ws[row_idx]:
                        cell.font = body_font
                        cell.border = thin_border
                        cell.alignment = center_align
                        if is_alt:
                            cell.fill = alt_fill
                        # Currency formatting
                        col_letter = cell.column_letter
                        if col_letter in money_cols and cell.value is not None:
                            try:
                                cell.value = float(cell.value)
                                cell.number_format = '₱#,##0.00'
                                cell.alignment = right_align
                            except (ValueError, TypeError):
                                pass
                        # Status conditional coloring
                        if status_col and cell.column_letter == status_col:
                            val = str(cell.value or "").strip()
                            if val == "Approved":
                                cell.fill = approved_fill
                                cell.font = Font(name="Segoe UI", size=10, bold=True, color=GREEN_HEX)
                            elif val == "Declined":
                                cell.fill = declined_fill
                                cell.font = Font(name="Segoe UI", size=10, bold=True, color=RED_HEX)
                            elif val == "Pending":
                                cell.fill = pending_fill
                                cell.font = Font(name="Segoe UI", size=10, bold=True, color="92400E")

            with pd.ExcelWriter(path, engine='openpyxl') as writer:
                # ── Sheet 1: Activity Audit ───────────────────────
                progress.setLabelText("Formatting Activity Audit...")
                progress.setValue(65)
                df_act = pd.DataFrame(activity_data)
                if not df_act.empty:
                    df_act.columns = ["Log ID", "Table", "Record ID", "Action", "Details", "Date"]
                    df_act.to_excel(writer, sheet_name='Activity Audit', index=False)
                    ws_act = writer.book['Activity Audit']
                    _style_header(ws_act)
                    _style_body(ws_act)
                    _auto_width(ws_act)
                    # Total row
                    r = ws_act.max_row + 1
                    ws_act.cell(row=r, column=1, value="TOTAL ENTRIES").font = total_font
                    ws_act.cell(row=r, column=1).fill = total_fill
                    ws_act.cell(row=r, column=1).border = thin_border
                    ws_act.cell(row=r, column=2, value=len(df_act)).font = total_font
                    ws_act.cell(row=r, column=2).fill = total_fill
                    ws_act.cell(row=r, column=2).alignment = center_align
                    ws_act.cell(row=r, column=2).border = thin_border
                    for c in range(3, ws_act.max_column + 1):
                        ws_act.cell(row=r, column=c).fill = total_fill
                        ws_act.cell(row=r, column=c).border = thin_border

                # ── Sheet 2: User Access ──────────────────────────
                progress.setLabelText("Formatting User Access...")
                progress.setValue(72)
                df_acc = pd.DataFrame(access_data)
                if not df_acc.empty:
                    df_acc.columns = ["Username", "Login Frequency", "Last Access"]
                    df_acc.to_excel(writer, sheet_name='User Access', index=False)
                    ws_acc = writer.book['User Access']
                    _style_header(ws_acc)
                    _style_body(ws_acc)
                    _auto_width(ws_acc)
                    # Total row
                    r = ws_acc.max_row + 1
                    ws_acc.cell(row=r, column=1, value="TOTAL").font = total_font
                    ws_acc.cell(row=r, column=1).fill = total_fill
                    ws_acc.cell(row=r, column=1).border = thin_border
                    total_logins = df_acc["Login Frequency"].sum()
                    ws_acc.cell(row=r, column=2, value=int(total_logins)).font = total_font
                    ws_acc.cell(row=r, column=2).fill = total_fill
                    ws_acc.cell(row=r, column=2).alignment = center_align
                    ws_acc.cell(row=r, column=2).border = thin_border
                    ws_acc.cell(row=r, column=3).fill = total_fill
                    ws_acc.cell(row=r, column=3).border = thin_border

                # ── Sheet 3: Transactions ─────────────────────────
                progress.setLabelText("Formatting Transactions...")
                progress.setValue(80)
                df_txn = pd.DataFrame(txn_data)
                if not df_txn.empty:
                    df_txn.columns = ["Order ID", "Product", "Category", "Qty",
                                      "Unit Price", "Total", "Date", "Status", "Payment"]
                    df_txn.to_excel(writer, sheet_name='Transactions', index=False)
                    ws_txn = writer.book['Transactions']
                    _style_header(ws_txn)
                    # E=Unit Price, F=Total; H=Status
                    _style_body(ws_txn, money_cols=["E", "F"], status_col="H")
                    _auto_width(ws_txn)

                    # ── Approved Totals Row ────────────────────────
                    r = ws_txn.max_row + 2  # blank row gap
                    ws_txn.cell(row=r, column=1, value="APPROVED TOTALS").font = total_font
                    for c in range(1, ws_txn.max_column + 1):
                        ws_txn.cell(row=r, column=c).fill = total_fill
                        ws_txn.cell(row=r, column=c).border = thin_border

                    approved = df_txn[df_txn["Status"] == "Approved"]
                    total_qty = int(approved["Qty"].sum()) if not approved.empty else 0
                    total_rev = float(approved["Total"].astype(float).sum()) if not approved.empty else 0.0
                    n_orders = approved["Order ID"].nunique() if not approved.empty else 0

                    ws_txn.cell(row=r, column=4, value=total_qty).font = total_font
                    ws_txn.cell(row=r, column=4).fill = total_fill
                    ws_txn.cell(row=r, column=4).alignment = center_align
                    ws_txn.cell(row=r, column=4).border = thin_border

                    ws_txn.cell(row=r, column=6, value=total_rev).font = total_font
                    ws_txn.cell(row=r, column=6).fill = total_fill
                    ws_txn.cell(row=r, column=6).number_format = '₱#,##0.00'
                    ws_txn.cell(row=r, column=6).alignment = right_align
                    ws_txn.cell(row=r, column=6).border = thin_border

                    ws_txn.cell(row=r, column=8, value=f"{n_orders} order(s)").font = total_font
                    ws_txn.cell(row=r, column=8).fill = total_fill
                    ws_txn.cell(row=r, column=8).alignment = center_align
                    ws_txn.cell(row=r, column=8).border = thin_border

                # ── Sheet 4: Summary Dashboard ────────────────────
                progress.setLabelText("Building Summary Dashboard...")
                progress.setValue(90)
                ws_sum = writer.book.create_sheet("Summary Dashboard", 0)

                # Title
                ws_sum.merge_cells("A1:D1")
                title_cell = ws_sum.cell(row=1, column=1,
                    value="HAMSTER PET SHOP — BUSINESS INTELLIGENCE REPORT")
                title_cell.font = Font(name="Segoe UI", size=16, bold=True, color=DARK_BLUE)
                title_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                ws_sum.row_dimensions[1].height = 40

                ws_sum.merge_cells("A2:D2")
                sub = ws_sum.cell(row=2, column=1, value=f"Report Period: {start[:10]}  to  {end[:10]}")
                sub.font = Font(name="Segoe UI", size=11, color="6B7280")
                sub.alignment = Alignment(horizontal="center")
                ws_sum.row_dimensions[2].height = 22

                # Metrics section
                metrics = []
                if not df_txn.empty:
                    approved = df_txn[df_txn["Status"] == "Approved"]
                    pending  = df_txn[df_txn["Status"] == "Pending"]
                    declined = df_txn[df_txn["Status"] == "Declined"]
                    metrics = [
                        ("Total Transactions", len(df_txn)),
                        ("Approved Orders", approved["Order ID"].nunique() if not approved.empty else 0),
                        ("Pending Orders", pending["Order ID"].nunique() if not pending.empty else 0),
                        ("Declined Orders", declined["Order ID"].nunique() if not declined.empty else 0),
                        ("Total Items Sold (Approved)", int(approved["Qty"].sum()) if not approved.empty else 0),
                        ("Approved Revenue", float(approved["Total"].astype(float).sum()) if not approved.empty else 0.0),
                        ("Average Order Value", round(float(approved["Total"].astype(float).sum()) / max(1, approved["Order ID"].nunique()), 2) if not approved.empty else 0.0),
                        ("Top Category", approved["Category"].value_counts().idxmax() if not approved.empty and len(approved) > 0 else "N/A"),
                        ("Top Product", approved["Product"].value_counts().idxmax() if not approved.empty and len(approved) > 0 else "N/A"),
                    ]
                if not df_acc.empty:
                    metrics.append(("Total Logins", int(df_acc["Login Frequency"].sum())))
                    metrics.append(("Active Users", len(df_acc)))
                if not df_act.empty:
                    metrics.append(("System Activities", len(df_act)))

                row = 4
                ws_sum.cell(row=row, column=1, value="KEY METRIC").font = hdr_font
                ws_sum.cell(row=row, column=1).fill = hdr_fill
                ws_sum.cell(row=row, column=1).border = thin_border
                ws_sum.cell(row=row, column=1).alignment = hdr_align
                ws_sum.cell(row=row, column=2, value="VALUE").font = hdr_font
                ws_sum.cell(row=row, column=2).fill = hdr_fill
                ws_sum.cell(row=row, column=2).border = thin_border
                ws_sum.cell(row=row, column=2).alignment = hdr_align
                row += 1

                for label, val in metrics:
                    is_alt = (row % 2 == 0)
                    c1 = ws_sum.cell(row=row, column=1, value=label)
                    c1.font = Font(name="Segoe UI", size=11, bold=True)
                    c1.alignment = left_align
                    c1.border = thin_border
                    if is_alt: c1.fill = alt_fill

                    c2 = ws_sum.cell(row=row, column=2, value=val)
                    c2.font = Font(name="Segoe UI", size=11)
                    c2.alignment = center_align
                    c2.border = thin_border
                    if is_alt: c2.fill = alt_fill

                    if isinstance(val, float) and label in ("Approved Revenue", "Average Order Value"):
                        c2.number_format = '₱#,##0.00'
                        c2.alignment = right_align
                    row += 1

                ws_sum.column_dimensions["A"].width = 32
                ws_sum.column_dimensions["B"].width = 22
                ws_sum.column_dimensions["C"].width = 5
                ws_sum.column_dimensions["D"].width = 5

            progress.setValue(100)
            Alert.show_msg(self, "Success", f"BI Report generated successfully at:\n{path}")

        except Exception as e:
            import traceback; traceback.print_exc()
            Alert.show_msg(self, "Error", f"Report Generation Failed:\n{str(e)}")
        finally:
            progress.close()

    # ── helpers ───────────────────────────────────────────────
    def _make_table(self, headers):
        t = QTableWidget()
        t.setColumnCount(len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setAlternatingRowColors(False)
        t.verticalHeader().setVisible(False)
        t.setShowGrid(False)
        return t

    # ── refresh ───────────────────────────────────────────────
    def refresh(self):
        import datetime
        from database.database import (
            get_dashboard_metrics_db, get_recent_sales_db,
            get_sales_data_last_30_days_db, get_revenue_by_category_db, get_top_products_db,
            get_low_stock_products_db
        )
        try:
            metrics = get_dashboard_metrics_db()
            n_stock = float(metrics.get("total_stock") or 0) if metrics else 0.0
            n_sales = int(metrics.get("total_sales") or 0) if metrics else 0
            rev = float(metrics.get("total_revenue") or 0) if metrics else 0.0

            low = []
            for lr in get_low_stock_products_db():
                low.append([lr['id'], lr['name'], lr['category'], lr['stock']])

            recent = []
            for rr in get_recent_sales_db():
                vals = list(rr.values())
                vals = [str(v) if hasattr(v, 'strftime') else v for v in vals]
                recent.append(vals)

            # Fix: last 30 days history with zero-padding
            end_date = datetime.date.today()
            date_list = [end_date - datetime.timedelta(days=i) for i in range(30)]
            date_list.reverse() # chronologically
            
            sales_map = {d.strftime("%Y-%m-%d"): 0 for d in date_list}
            rev_map   = {d.strftime("%Y-%m-%d"): 0.0 for d in date_list}
            qty_map   = {d.strftime("%Y-%m-%d"): 0 for d in date_list}

            for r in get_sales_data_last_30_days_db():
                d_str = str(r['sale_date'])
                if d_str in sales_map:
                    sales_map[d_str] = r['cnt']
                    rev_map[d_str]   = float(r['total_sum'])
                    qty_map[d_str]   = int(r['qty_sum'])

            cat_rev = []
            for cr in get_revenue_by_category_db():
                cat_rev.append([cr['category'], float(cr['rev'])])

            top_products = []
            for tr in get_top_products_db():
                top_products.append([tr['name'], int(tr['qty'])])

        except Exception as e:
            print(f"Dashboard refresh error: {e}")
            return

        # ── spark histories ───────────────────────────────────
        sales_hist = [float(sales_map[d.strftime("%Y-%m-%d")]) for d in date_list]
        rev_hist   = [float(rev_map[d.strftime("%Y-%m-%d")])   for d in date_list]
        qty_hist   = [float(qty_map[d.strftime("%Y-%m-%d")])   for d in date_list]

        # ── Calculate Simple Trends (last 7 days vs previous 7) 
        def get_trend(hist):
            if len(hist) < 14: return 0.0
            curr = sum(hist[-7:])
            prev = sum(hist[-14:-7])
            if prev == 0: return 100.0 if curr > 0 else 0.0
            return ((curr - prev) / prev) * 100.0

        t_qty   = get_trend(qty_hist)
        t_sales = get_trend(sales_hist)
        t_rev   = get_trend(rev_hist)

        # ── KPI cards ─────────────────────────────────────────
        # Build date labels for tooltips: ["Mar 25", "Mar 26", ...]
        date_labels = [d.strftime("%b %d") for d in date_list]

        self._c_stk.set_value(str(n_stock), f"{'+' if t_qty >= 0 else ''}{t_qty:.1f}% vs last week")
        self._c_stk.push_history(qty_hist, date_labels, "{:,.0f} units")

        self._c_sal.set_value(str(n_sales), f"{'+' if t_sales >= 0 else ''}{t_sales:.1f}% vs last week")
        self._c_sal.push_history(sales_hist, date_labels, "{:,.0f} sales")

        self._c_rev.set_value(f"P{rev:,.2f}", f"{'+' if t_rev >= 0 else ''}{t_rev:.1f}% vs last week")
        self._c_rev.push_history(rev_hist, date_labels, "₱{:,.2f}")

        # ── Top products chart (real DB data) ─────────────────
        self._top_products_chart.update_data(
            [(row[0], int(row[1])) for row in top_products]
        )

        # ── Donut ─────────────────────────────────────────────
        self._donut.set_values(
            [(str(r[0]), float(r[1])) for r in cat_rev]
        )
        for i in range(len(self._leg_labels)):
            if i < len(cat_rev):
                cat = str(cat_rev[i][0])
                short = cat.split("&")[0].strip()[:14]
                self._leg_labels[i].setText(short)
            else:
                self._leg_labels[i].setText("")

        # ── Low stock table ───────────────────────────────────
        self.low_table.setRowCount(len(low))
        for r, row in enumerate(low):
            for col, val in enumerate(row):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignCenter)
                if col == 3:
                    color = _c("DANGER") if int(val) == 0 else AMBER
                    item.setForeground(QColor(color))
                self.low_table.setItem(r, col, item)

        # ── Recent transactions ───────────────────────────────
        while self._tx_layout.count() > 1:
            it = self._tx_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        palette = [AMBER, GREEN, PURPLE, ORANGE, BLUE, PINK]
        for i, row in enumerate(recent):
            clr = palette[i % len(palette)]
            sold_at_str = str(row[5])[:16] if row[5] else ""
            self._tx_layout.insertWidget(
                self._tx_layout.count() - 1,
                TxRow(row[1], sold_at_str, f"P{float(row[4]):,.2f}", clr),
            )
            if i < len(recent) - 1:
                div = QFrame()
                div.setFixedHeight(1)
                div.setStyleSheet(f"background:{_c('BORDER')};")
                self._tx_layout.insertWidget(
                    self._tx_layout.count() - 1, div)
                    
        self._animate_entry()

    def _animate_entry(self):
        self._cards = [
            self._c_stk, self._c_sal, self._c_rev, 
            self._low_card, self._spark_card,
            self._an_card, self._tx_card
        ]
        
        for i, card in enumerate(self._cards):
            # Only animate if not already animating or just starting
            eff = QGraphicsOpacityEffect(card)
            card.setGraphicsEffect(eff)
            
            anim = QPropertyAnimation(eff, b"opacity")
            anim.setDuration(800)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            
            # Staggered start
            QTimer.singleShot(i * 80, anim.start)
            # Keep reference to prevent GC
            if not hasattr(self, '_anims'): self._anims = []
            self._anims.append(anim)
            self._anims.append(eff)


# ── BottomNav ─────────────────────────────────────────────────
class BottomNav(QWidget):
    tab_changed      = pyqtSignal(int)
    theme_toggled    = pyqtSignal()
    logout_requested = pyqtSignal()
    edit_profile_requested = pyqtSignal()

    def __init__(self, user, parent=None):
        super().__init__(parent)
        self._user = user
        self._role = user["role"]
        self._username = user["username"]
        self._cur = -1
        self.setFixedHeight(72)
        
        if self._role == "admin":
            self._tabs_info = [
                ("Dashboard", 0), ("Add Product", 1), ("Products", 2), 
                ("Manage Orders", 7), ("Sales History", 4), ("Messages", 5)
            ]
        else:
            self._tabs_info = [
                ("Shop", 3), ("My Orders", 6), ("Messages", 5), ("Wallet", 8)
            ]
        
        # Cache colors and pens to optimize paintEvent which is called frequently
        self._bg_dark = QColor(18, 18, 27, 240)
        self._pen_dark = QPen(QColor(255, 255, 255, 20), 1.0)
        self._bg_light = QColor(252, 252, 253, 240)
        self._pen_light = QPen(QColor(0, 0, 0, 15), 1.0)
        
        self._build()

    def _build(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(32, 0, 32, 0)
        lay.setSpacing(0)

        # Logo badge
        logo = QLabel()
        logo.setFixedSize(40, 40)
        logo_px = QPixmap(os.path.join(_ICONS_DIR, "logo.png"))
        if not logo_px.isNull():
            logo.setPixmap(logo_px.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        else:
            logo.setText("HPS")
        logo.setAlignment(Qt.AlignCenter)
        logo.setStyleSheet("background:transparent; border:none;")
        lay.addWidget(logo, 0, Qt.AlignVCenter)
        lay.addSpacing(14)

        brand = QLabel("HamsterPetShop")
        brand.setStyleSheet(
            f"font-family:'Inter','Segoe UI',sans-serif;font-size:16px;font-weight:800;"
            f"color:{_c('TEXT_PRIMARY')};background:transparent;letter-spacing:0.5px;")
        lay.addWidget(brand, 0, Qt.AlignVCenter)
        lay.addSpacing(40)

        self._btns = []
        self._badges = {}  # tab_name -> QLabel badge widget
        _BADGED_TABS = {"Messages", "Manage Orders", "My Orders", "Wallet"}
        for name, stack_idx in self._tabs_info:
            btn = QPushButton(name)
            btn.setFixedHeight(40)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setProperty("nav_idx", stack_idx)
            btn.clicked.connect(self._clicked)
            lay.addWidget(btn, 0, Qt.AlignVCenter)
            lay.addSpacing(8)
            self._btns.append(btn)
            
            # Setup notification badge for applicable tabs
            if name in _BADGED_TABS:
                btn_lay = QHBoxLayout(btn)
                btn_lay.setContentsMargins(0, 4, 8, 0)
                btn_lay.setAlignment(Qt.AlignRight | Qt.AlignTop)
                
                badge = QLabel("0", btn)
                badge.setFixedSize(18, 18)
                badge.setStyleSheet(
                    "background: #EF4444; color: white; border-radius: 9px; "
                    "font-size: 10px; font-weight: bold; border: none;"
                )
                badge.setAlignment(Qt.AlignCenter)
                badge.setAttribute(Qt.WA_TransparentForMouseEvents)
                badge.hide()
                btn_lay.addWidget(badge)
                self._badges[name] = badge
            
        self._update_btn_styles()

        lay.addStretch(1)

        self.lbl_time = QLabel()
        self.lbl_time.setStyleSheet(
            f"font-family:'Inter','Segoe UI',sans-serif;font-size:12px;font-weight:600;"
            f"color:{_c('TEXT_MUTED')};background:transparent;")
        lay.addWidget(self.lbl_time, 0, Qt.AlignVCenter)
        lay.addSpacing(24)

        theme_icon = "dark-mode.png" if not styles.is_dark() else "light-mode.png"
        bt = QPushButton("")
        bt.setIcon(_icon(theme_icon))
        bt.setIconSize(QSize(20, 20))
        bt.setFixedSize(40, 40)
        bt.setCursor(Qt.PointingHandCursor)
        bt.setStyleSheet(self._icon_btn_style())
        bt.clicked.connect(self.theme_toggled.emit)
        lay.addWidget(bt, 0, Qt.AlignVCenter)
        lay.addSpacing(12)

        self.btn_profile = QPushButton()
        self.btn_profile.setFixedHeight(40)
        self.btn_profile.setMinimumWidth(100)
        self.btn_profile.setMaximumWidth(200)
        self.btn_profile.setCursor(Qt.PointingHandCursor)
        self.btn_profile.setStyleSheet(
            f"QPushButton{{background:rgba(245, 158, 11, 0.1);"
            f"border:1px solid rgba(245, 158, 11, 0.2);"
            f"border-radius:20px;padding:2px 16px 2px 4px;}}"
            f"QPushButton:hover{{background:rgba(245,158,11,0.2);}}"
        )
        self.btn_profile.clicked.connect(self.edit_profile_requested.emit)
        
        pr_lay = QHBoxLayout(self.btn_profile)
        pr_lay.setContentsMargins(0, 0, 0, 0); pr_lay.setSpacing(8)
        
        self.avatar_lbl = QLabel()
        self.avatar_lbl.setFixedSize(32, 32)
        self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setStyleSheet("background:transparent;border:none;")
        pr_lay.addWidget(self.avatar_lbl)
        
        self.username_lbl = QLabel(f" {self._username} ")
        self.username_lbl.setStyleSheet(f"font-family:'Inter','Segoe UI',sans-serif;font-size:13px;font-weight:700;color:{AMBER};background:transparent;border:none;")
        pr_lay.addWidget(self.username_lbl)
        
        self._update_avatar()
        lay.addWidget(self.btn_profile, 0, Qt.AlignVCenter)
        lay.addSpacing(12)

        logout_icon = "logout_d.png" if styles.is_dark() else "logout.png"
        bl = QPushButton(" Logout")
        bl.setIcon(_icon(logout_icon))
        bl.setIconSize(QSize(18, 18))
        bl.setFixedHeight(40)
        bl.setCursor(Qt.PointingHandCursor)
        bl.setStyleSheet(self._util_btn_style())
        bl.clicked.connect(self.logout_requested.emit)
        lay.addWidget(bl, 0, Qt.AlignVCenter)


    def refresh_user(self, user):
        self._user = user
        self._username = user["username"]
        self.username_lbl.setText(f" {self._username} ")
        self._update_avatar()

    def _update_avatar(self):
        blob = self._user["avatar_data"]
        if blob:
            px = blob_to_pixmap(blob)
            if px and not px.isNull():
                target = QPixmap(32, 32)
                target.fill(Qt.transparent)
                p = QPainter(target)
                p.setRenderHint(QPainter.Antialiasing)
                p.setRenderHint(QPainter.SmoothPixmapTransform)
                path = QPainterPath(); path.addEllipse(0, 0, 32, 32)
                p.setClipPath(path)
                scaled = px.scaled(32, 32, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                p.drawPixmap((32 - scaled.width()) // 2, (32 - scaled.height()) // 2, scaled)
                p.end()
                self.avatar_lbl.setPixmap(target)
                self.avatar_lbl.setText("")
            else: 
                self.avatar_lbl.setPixmap(QPixmap())
                self.avatar_lbl.setText("🐾")
                self.avatar_lbl.setStyleSheet(f"font-size:16px;color:{AMBER};background:transparent;border:none;")
        else:
            self.avatar_lbl.setPixmap(QPixmap())
            self.avatar_lbl.setText("🐾")
            self.avatar_lbl.setStyleSheet(f"font-size:16px;color:{AMBER};background:transparent;border:none;")

    def _icon_btn_style(self):
        return (
            f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};"
            f"border:1px solid {_c('BORDER')};border-radius:20px;font-size:14px;}}"
            f"QPushButton:hover{{background:{_c('PANEL_BG')};color:{_c('TEXT_PRIMARY')};border-color:{_c('TEXT_MUTED')};}}"
        )

    def _util_btn_style(self):
        return (
            f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};"
            f"border:1px solid {_c('BORDER')};border-radius:20px;"
            f"font-family:'Inter','Segoe UI',sans-serif;font-size:13px;font-weight:600;"
            f"padding:0 20px;}}"
            f"QPushButton:hover{{background:{_c('PANEL_BG')};color:{_c('TEXT_PRIMARY')};border-color:{_c('TEXT_MUTED')};}}"
        )

    def _update_btn_styles(self):
        for btn in self._btns:
            if btn.property("nav_idx") == self._cur:
                btn.setStyleSheet(
                    f"QPushButton{{font-family:'Inter','Segoe UI',sans-serif;"
                    f"background:rgba(245, 158, 11, 0.15);color:{AMBER};"
                    f"border:1px solid rgba(245, 158, 11, 0.3);"
                    f"border-radius:20px;font-size:14px;font-weight:700;"
                    f"padding:0 24px;}}"
                    f"QPushButton:hover{{background:rgba(245, 158, 11, 0.25);}}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};"
                    f"font-family:'Inter','Segoe UI',sans-serif;border:1px solid transparent;"
                    f"border-radius:20px;font-size:14px;font-weight:500;"
                    f"padding:0 16px;}}"
                    f"QPushButton:hover{{background:{_c('PANEL_BG')};color:{_c('TEXT_PRIMARY')};}}"
                )

    def _clicked(self):
        idx = self.sender().property("nav_idx")
        self._clicked_manual(idx)

    def _clicked_manual(self, idx):
        self.set_active(idx)
        self.tab_changed.emit(idx)

    def set_active(self, idx):
        if self._cur != idx:
            self._cur = idx
            self._update_btn_styles()

    def tick(self, txt):
        self.lbl_time.setText(txt)

    def update_badge(self, unread_total):
        """Legacy single-badge update for messages (backward compatibility)."""
        self._set_badge("Messages", unread_total)

    def update_badges(self, counts: dict):
        """Update all tab badges from a dict like {'Messages': 5, 'Manage Orders': 3, ...}."""
        for tab_name, badge in self._badges.items():
            count = counts.get(tab_name, 0)
            self._set_badge(tab_name, count)

    def _set_badge(self, tab_name: str, count: int):
        """Show/hide a badge on a specific tab."""
        badge = self._badges.get(tab_name)
        if badge:
            if count > 0:
                badge.setText(str(count) if count < 100 else "99+")
                badge.show()
            else:
                badge.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        
        if styles.is_dark():
            p.fillRect(0, 0, w, h, self._bg_dark)
            p.setPen(self._pen_dark)
        else:
            p.fillRect(0, 0, w, h, self._bg_light)
            p.setPen(self._pen_light)
            
        p.drawLine(0, 0, w, 0)
        p.end()


# ── MainWindow ────────────────────────────────────────────────
class MainWindow(QMainWindow):
    logout_signal = pyqtSignal()

    def __init__(self, user):
        super().__init__()
        self._user = user
        self.setWindowTitle("HamsterPetShop")
        self.setWindowIcon(QIcon("assets/icons/logo.png"))
        self.setMinimumSize(1450, 900)
        self._build_ui()
        self.showMaximized()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        central.setStyleSheet(f"background:{_c('BG')};")

        self._stack = QStackedWidget()
        self._stack.setStyleSheet("background:transparent;")

        self.tab_dashboard = DashboardTab(self._user)
        self.tab_add       = AddProductTab()
        self.tab_products  = ViewAllProductsTab()
        self.tab_sale      = RecordSaleTab(self._user)
        self.tab_sales     = ViewAllSalesTab()
        self.tab_messages  = MessagesTab(self._user)
        self.tab_my_orders = CustomerOrdersTab(self._user)
        self.tab_manage_orders = AdminOrdersTab()
        self.tab_wallet    = WalletTab(self._user['id'])

        for t in (self.tab_dashboard, self.tab_add, self.tab_products,
                  self.tab_sale, self.tab_sales, self.tab_messages,
                  self.tab_my_orders, self.tab_manage_orders, self.tab_wallet):
            self._stack.addWidget(t)

        root.addWidget(self._stack, 1)

        self._nav = BottomNav(self._user)
        self._nav.tab_changed.connect(self._on_nav)
        self._nav.theme_toggled.connect(self._toggle_theme)
        self._nav.logout_requested.connect(self._on_logout)
        self._nav.edit_profile_requested.connect(self._on_edit_profile)
        
        # Link Dashboard shortcuts
        self.tab_dashboard.tab_requested.connect(lambda idx: self._nav._clicked_manual(idx))

        root.addWidget(self._nav)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()
        
        # Unread messages poller (every 5 seconds)
        self._notif_timer = QTimer(self)
        self._notif_timer.timeout.connect(self._poll_notifications)
        self._notif_timer.start(5000)
        self._poll_notifications()
        
        first_idx = self._nav._tabs_info[0][1]
        self._stack.setCurrentIndex(first_idx)
        self._nav.set_active(first_idx)
        tabs = [
            self.tab_dashboard, self.tab_add, self.tab_products,
            self.tab_sale, self.tab_sales, self.tab_messages,
            self.tab_my_orders, self.tab_manage_orders
        ]
        tabs[first_idx].refresh()

    def _tick(self):
        self._nav.tick(datetime.now().strftime("%b %d  %I:%M %p"))

    def _poll_notifications(self):
        """Poll for all notification types and update badges."""
        try:
            uid = self._user["id"]
            role = self._user.get("role", "customer")
            badge_counts = {}

            # Messages badge — based on unread message counts
            msg_counts = get_unread_counts_db(uid)
            total_unread_msgs = sum(msg_counts.values()) if msg_counts else 0
            badge_counts["Messages"] = total_unread_msgs

            # Notification-table badges (orders, wallet)
            notif_counts = get_notification_counts_db(uid)

            if role == "admin":
                badge_counts["Manage Orders"] = notif_counts.get("pending_order", 0)
            else:
                badge_counts["My Orders"] = notif_counts.get("order_status", 0)
                badge_counts["Wallet"] = notif_counts.get("wallet_txn", 0)

            self._nav.update_badges(badge_counts)
        except Exception:
            pass

    # Map stack index → (tab_name, notif_type) for clearing
    _TAB_NOTIF_MAP = {
        7: ("Manage Orders", "pending_order"),
        6: ("My Orders", "order_status"),
        8: ("Wallet", "wallet_txn"),
    }

    def _on_nav(self, idx):
        self._stack.setCurrentIndex(idx)
        tabs = [
            self.tab_dashboard, self.tab_add, self.tab_products,
            self.tab_sale, self.tab_sales, self.tab_messages,
            self.tab_my_orders, self.tab_manage_orders, self.tab_wallet
        ]
        tabs[idx].refresh()

        # Clear notifications for the selected tab
        if idx in self._TAB_NOTIF_MAP:
            tab_name, notif_type = self._TAB_NOTIF_MAP[idx]
            try:
                mark_notifications_read_db(self._user["id"], notif_type)
                self._nav._set_badge(tab_name, 0)
            except Exception:
                pass

    def _toggle_theme(self):
        styles.set_theme(not styles.is_dark())
        QApplication.instance().setStyleSheet(styles.build_stylesheet())
        cur_idx = self._stack.currentIndex()
        self._build_ui()
        self._nav.set_active(cur_idx)
        self._stack.setCurrentIndex(cur_idx)

    def _on_logout(self):
        if QMessageBox.question(
                self, "Log Out", "Log out of HamsterPetShop?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No) == QMessageBox.Yes:
            QApplication.instance().restoreOverrideCursor()
            self.logout_signal.emit()
            self.close()

    def _on_edit_profile(self):
        dlg = EditProfileDialog(self._user, parent=self)
        if dlg.exec_() == QDialog.Accepted:
            updated = get_user_by_username(self._user["username"])
            if updated:
                self._user = updated
                self._nav.refresh_user(self._user)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_F11:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        elif e.key() == Qt.Key_Escape and self.isFullScreen():
            self.showNormal()
        super().keyPressEvent(e)

    def refresh_all(self):
        for t in (self.tab_dashboard, self.tab_add, self.tab_products,
                  self.tab_sale, self.tab_sales, self.tab_messages,
                  self.tab_my_orders, self.tab_manage_orders, self.tab_wallet):
            t.refresh()