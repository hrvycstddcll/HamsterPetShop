import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QSizePolicy, QComboBox,
)
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QColor, QIcon, QPixmap, QPainter, QPainterPath, QLinearGradient

import styles
from styles import AMBER, ORANGE, combo_style, input_style
from database.database import get_connection

def _c(k): return styles.c(k)


# ── Glassmorphism stat chip ────────────────────────────────────
class _StatChip(QFrame):
    def __init__(self, label, value, color_hex, parent=None):
        super().__init__(parent)
        self.setFixedWidth(240)
        self.setFixedHeight(100)
        
        # Modern Card Style
        self.setStyleSheet(f"""
            QFrame {{
                background: {_c('CARD_BG')};
                border: 1px solid {_c('BORDER')};
                border-radius: 18px;
            }}
        """)
        
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 15, 20, 15); lay.setSpacing(2)
        
        # Indicator line (side)
        self._side = QFrame(self)
        self._side.setFixedWidth(4)
        self._side.setFixedHeight(50)
        self._side.setStyleSheet(f"background: {color_hex}; border-radius: 2px;")
        self._side.move(0, 25)
        
        cap = QLabel(label.upper())
        cap.setStyleSheet(f"color: {_c('TEXT_MUTED')}; font-size: 10px; font-weight: 800; letter-spacing: 1.2px; background: transparent; border: none;")
        lay.addWidget(cap)
        
        self._val = QLabel(value)
        self._val.setStyleSheet(f"color: {color_hex}; font-size: 24px; font-weight: 900; background: transparent; border: none;")
        lay.addWidget(self._val)
        
        sub = QLabel("Across all time")
        sub_clr = 'rgba(255,255,255,0.2)' if styles.is_dark() else 'rgba(0,0,0,0.2)'
        sub.setStyleSheet(f"color: {sub_clr}; font-size: 10px; font-weight: 500; background: transparent; border: none;")
        lay.addWidget(sub)

    def set_value(self, v): self._val.setText(v)




class ViewAllSalesTab(QWidget):
    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._data_hash = None
        self._is_visible = False

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 16); root.setSpacing(16)

        hdr = QHBoxLayout()
        hv = QVBoxLayout(); hv.setSpacing(3)
        title = QLabel("Sales History"); title.setProperty("title", True)
        sub   = QLabel("Complete record of all transactions")
        sub.setProperty("subtitle", True)
        hv.addWidget(title); hv.addWidget(sub)
        hdr.addLayout(hv, 1)

        # Live dot indicator
        self._live_dot = QLabel("●  LIVE")
        self._live_dot.setStyleSheet(f"color: #10B981; font-size: 11px; font-weight: 800; background: transparent; border: none;")
        hdr.addWidget(self._live_dot, 0, Qt.AlignBottom)
        hdr.addSpacing(10)

        root.addLayout(hdr)

        # ── KPI strip ─────────────────────────────────────
        kpi = QHBoxLayout(); kpi.setSpacing(12)
        self._chip_tx   = _StatChip("Transactions", "—", AMBER)
        self._chip_unit = _StatChip("Units Sold",   "—", "#10B981")
        self._chip_rev  = _StatChip("Total Revenue","—", "#A78BFA")
        self._chip_avg  = _StatChip("Avg. Sale",    "—", "#38BDF8")
        for chip in (self._chip_tx, self._chip_unit, self._chip_rev, self._chip_avg):
            chip.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            kpi.addWidget(chip)
        root.addLayout(kpi)

        # ── Toolbar ───────────────────────────────────────
        tb = QHBoxLayout(); tb.setSpacing(10)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search product, category, date...")
        self.search.setFixedHeight(40); self.search.setCursor(Qt.IBeamCursor)
        self.search.setStyleSheet(
            f"QLineEdit{{background:{_c('CARD_BG')};border:none;"
            f"border-bottom:2px solid {_c('BORDER')};"
            f"border-radius:10px;padding:0 14px;"
            f"color:{_c('TEXT_PRIMARY')};font-size:13px;}}"
            f"QLineEdit:focus{{border-bottom:2px solid {AMBER};}}")
        self.search.textChanged.connect(self.apply_filter)

        # Category filter
        self.cmb_cat = QComboBox()
        self.cmb_cat.setFixedHeight(40); self.cmb_cat.setFixedWidth(160)
        self.cmb_cat.setCursor(Qt.PointingHandCursor)
        self.cmb_cat.addItem("All Categories")
        self.cmb_cat.setStyleSheet(combo_style())
        self.cmb_cat.currentIndexChanged.connect(self._cat_filter)

        self.cmb_sort = QComboBox()
        self.cmb_sort.setFixedHeight(40); self.cmb_sort.setFixedWidth(150)
        self.cmb_sort.setCursor(Qt.PointingHandCursor)
        for s in ["Newest First", "Oldest First", "Highest Total", "Lowest Total"]:
            self.cmb_sort.addItem(s)
        self.cmb_sort.setStyleSheet(combo_style())
        self.cmb_sort.currentIndexChanged.connect(self._cat_filter)

        tb.addWidget(self.search, 1)
        tb.addWidget(self.cmb_cat)
        tb.addWidget(self.cmb_sort)
        root.addLayout(tb)

        # ── Table — glassmorphism styled ──────────────────
        self.table = QTableWidget()
        self.table.setCursor(Qt.PointingHandCursor)
        cols = ["ID", "Product", "Category", "Buyer", "Qty", "Unit Price", "Total", "Date & Time"]
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels(cols)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setSectionResizeMode(0, QHeaderView.Fixed); self.table.setColumnWidth(0, 60)
        hh.setSectionResizeMode(4, QHeaderView.Fixed); self.table.setColumnWidth(4, 60)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setStyleSheet(f"""
            QTableWidget{{
                background:{_c('CARD_BG')};
                border:1px solid {_c('BORDER')};
                border-radius:16px;
                font-size:13px;
                outline:none;
            }}
            QTableWidget::item{{
                padding:11px 14px;
                border:none;
                border-bottom:1px solid rgba(245,158,11,0.08);
                color:{_c('TEXT_PRIMARY')};
            }}
            QTableWidget::item:selected{{
                background:rgba(245,158,11,0.14);
                color:{_c('TEXT_PRIMARY')};
            }}
            QTableWidget::item:hover{{
                background:rgba(245,158,11,0.07);
            }}
            QHeaderView::section{{
                background:rgba(245,158,11,0.08);
                color:{_c('TEXT_MUTED')};
                padding:10px 14px;
                font-size:10px;font-weight:800;
                letter-spacing:1.2px;
                border:none;
                border-bottom:2px solid rgba(245,158,11,0.20);
            }}
            QHeaderView::section:first{{
                border-top-left-radius:16px;
            }}
            QHeaderView::section:last{{
                border-top-right-radius:16px;
            }}
            QScrollBar:vertical{{
                width:6px;background:transparent;
            }}
            QScrollBar::handle:vertical{{
                background:rgba(245,158,11,0.35);
                border-radius:3px;min-height:20px;
            }}
            QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}
        """)
        root.addWidget(self.table, 1)

        # Row count strip
        self._row_info = QLabel("")
        self._row_info.setStyleSheet(
            f"font-size:11px;color:{_c('TEXT_MUTED')};"
            f"background:transparent;border:none;")
        root.addWidget(self._row_info)

        self._all_rows = []
        
        # Auto-refresh timer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(2000)

    def showEvent(self, e):
        super().showEvent(e)
        self._is_visible = True
        self.refresh()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._is_visible = False

    def _cat_filter(self):
        self.apply_filter(self.search.text())

    def apply_filter(self, text=""):
        text    = text.lower()
        cat_sel = self.cmb_cat.currentText()
        sort_sel = self.cmb_sort.currentText()

        rows = list(self._all_rows)
        if cat_sel != "All Categories":
            rows = [r for r in rows if r[2] == cat_sel]
        if text:
            rows = [r for r in rows if
                    text in r[1].lower() or text in r[2].lower() or text in r[7].lower() or text in r[3].lower()]

        if sort_sel == "Newest First":
            rows = sorted(rows, key=lambda r: r[7], reverse=True)
        elif sort_sel == "Oldest First":
            rows = sorted(rows, key=lambda r: r[7])
        elif sort_sel == "Highest Total":
            rows = sorted(rows, key=lambda r: r[6], reverse=True)
        elif sort_sel == "Lowest Total":
            rows = sorted(rows, key=lambda r: r[6])

        self._render_rows(rows)

    def _render_rows(self, rows):
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            vals = [str(row[0]), row[1], row[2], str(row[3]), str(row[4]),
                    f"PHP {row[5]:,.2f}", f"PHP {row[6]:,.2f}", row[7]]
            for col, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignCenter)
                if col == 6:
                    item.setForeground(QColor(AMBER))
                    f = item.font(); f.setBold(True); item.setFont(f)
                elif col in (3, 4):
                    item.setForeground(QColor(_c("TEXT_MUTED")))
                self.table.setItem(r, col, item)
            self.table.setRowHeight(r, 46)

        visible = sum(1 for r in range(self.table.rowCount()) if not self.table.isRowHidden(r))
        self._row_info.setText(f"Showing {len(rows)} of {len(self._all_rows)} transactions")

    def refresh(self):
        if not self._is_visible and self._all_rows: return
        
        try:
            from database.database import get_all_sales_db, get_sales_metrics_db
            data = get_all_sales_db()
                
            # Simple hash check to avoid redundant logic
            new_hash = hash(str(data))
            if new_hash == self._data_hash: return
            self._data_hash = new_hash
            
            metrics = get_sales_metrics_db()
            total_rev = float(metrics.get("total_rev") or 0) if metrics else 0.0
            total_qty = int(metrics.get("total_qty") or 0) if metrics else 0
            tx_count  = int(metrics.get("tx_count") or 0) if metrics else 0
            avg_sale  = (total_rev / tx_count) if tx_count else 0.0
        except Exception as e:
            print(f"Sales refresh error: {e}")
            return

        # Convert dict rows to list for backward compatibility
        self._all_rows = []
        for r in data:
            if isinstance(r, dict):
                vals = list(r.values())
                # Format datetime objects to strings
                vals = [str(v) if hasattr(v, 'strftime') else v for v in vals]
                self._all_rows.append(vals)
            else:
                self._all_rows.append(list(r))

        # Update KPI chips
        self._chip_tx.set_value(f"{tx_count:,}")
        self._chip_unit.set_value(f"{total_qty:,}")
        self._chip_rev.set_value(f"PHP {total_rev:,.0f}")
        self._chip_avg.set_value(f"PHP {avg_sale:,.0f}")

        # Rebuild category dropdown
        cats = sorted(set(r[2] for r in self._all_rows))
        self.cmb_cat.blockSignals(True)
        cur = self.cmb_cat.currentText()
        self.cmb_cat.clear()
        self.cmb_cat.addItem("All Categories")
        for c in cats: self.cmb_cat.addItem(c)
        idx = self.cmb_cat.findText(cur)
        self.cmb_cat.setCurrentIndex(max(0, idx))
        self.cmb_cat.blockSignals(False)

        self.apply_filter(self.search.text())