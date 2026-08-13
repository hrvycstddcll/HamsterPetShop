import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QLineEdit, QPushButton, QFrame, QGraphicsOpacityEffect,
    QScrollArea, QFileDialog, QSizePolicy, QSpinBox, QDateEdit,
)
from PyQt5.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve,
    QPoint, pyqtSignal, QRectF, QSize, QDate,
)
from PyQt5.QtGui import (
    QColor, QPainter, QBrush, QPen, QLinearGradient,
    QFont, QPainterPath, QPixmap, QIcon,
)

import styles

AMBER    = "#F59E0B"
AMBER_LT = "#FCD34D"
ORANGE   = "#F97316"
TEXT_DK  = "#1A1B25"
TEXT_MD  = "#4B5563"
TEXT_SF  = "#9CA3AF"
DANGER   = "#EF4444"
SUCCESS  = "#10B981"

BG_IMAGE = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "..", "assets", "images", "H.png"
))


# ── Reused from login ──────────────────────────────────────────
class _InnerEdit(QLineEdit):
    focus_in  = pyqtSignal()
    focus_out = pyqtSignal()

    def focusInEvent(self, e):
        super().focusInEvent(e)
        self.focus_in.emit()

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        self.focus_out.emit()


class FloatField(QWidget):
    def __init__(self, label: str, password: bool = False, parent=None, read_only: bool = False, theme_aware: bool = False):
        super().__init__(parent)
        self.setFixedHeight(70)
        self._label    = label
        self._focused  = False
        self._has_text = False
        self._line_v   = 0.0
        self._line_t   = 0.0
        self._lbl_v    = 0.0
        self._lbl_t    = 0.0
        self._theme_aware = theme_aware
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)

        self._input = _InnerEdit(self)
        if read_only:
            self._input.setReadOnly(True)
        if password:
            self._input.setEchoMode(QLineEdit.Password)
            
        text_color = styles.c("TEXT_PRIMARY") if (self._theme_aware and styles.is_dark()) else TEXT_DK
        
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: transparent;
                border: none;
                color: {text_color};
                font-size: 14px;
                padding: 0px;
                selection-background-color: {AMBER};
                selection-color: {TEXT_DK};
            }}
        """)
        self._input.focus_in.connect(self._on_focus_in)
        self._input.focus_out.connect(self._on_focus_out)
        self._input.textChanged.connect(self._on_text_changed)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(12)

    def _on_focus_in(self):
        self._focused = True
        self._line_t  = 1.0
        self._lbl_t   = 1.0

    def _on_focus_out(self):
        self._focused = False
        self._line_t  = 0.0
        if not self._has_text:
            self._lbl_t = 0.0

    def _on_text_changed(self, txt):
        self._has_text = bool(txt)
        if self._has_text:
            self._lbl_t = 1.0
        elif not self._focused:
            self._lbl_t = 0.0

    def _lerp(self, cur, tgt, spd=0.14):
        d = tgt - cur
        return tgt if abs(d) < 0.008 else cur + d * spd

    def _tick(self):
        new_line = self._lerp(self._line_v, self._line_t)
        new_lbl  = self._lerp(self._lbl_v,  self._lbl_t)
        if new_line != self._line_v or new_lbl != self._lbl_v:
            self._line_v = new_line
            self._lbl_v  = new_lbl
            self.update()

    def resizeEvent(self, e):
        self._input.setGeometry(0, 38, self.width(), 28)
        super().resizeEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        p.setPen(QPen(QColor(180, 185, 200, 140), 1.0))
        p.drawLine(0, h - 3, w, h - 3)

        if self._line_v > 0.005:
            half = (w * self._line_v) / 2.0
            cx   = w / 2.0
            p.setPen(QPen(QColor(AMBER), 2.2))
            p.drawLine(int(cx - half), h - 3, int(cx + half), h - 3)

        lbl_y = 42.0 - self._lbl_v * 30.0
        pt = 12 if self._lbl_v > 0.5 else 14
        font = QFont("Segoe UI", pt)
        font.setWeight(QFont.Medium if self._lbl_v > 0.5 else QFont.Normal)
        p.setFont(font)

        is_dark = self._theme_aware and styles.is_dark()
        if self._focused:
            lbl_color = QColor(AMBER)
        elif self._has_text:
            lbl_color = QColor(styles.c("TEXT_MUTED")) if is_dark else QColor(TEXT_MD)
        else:
            lbl_color = QColor(styles.c("TEXT_MUTED")) if is_dark else QColor(TEXT_SF)

        p.setPen(lbl_color)
        p.drawText(QRectF(0, lbl_y, w, 20), Qt.AlignLeft | Qt.AlignVCenter, self._label)
        p.end()

    def text(self):           return self._input.text()
    def clear(self):          self._input.clear()
    def setFocus(self):       self._input.setFocus()
    def set_echo(self, show): self._input.setEchoMode(
                                  QLineEdit.Normal if show else QLineEdit.Password)
    
    def on_return(self, fn):  self._input.returnPressed.connect(fn)
    def set_placeholder(self, txt): self._input.setPlaceholderText(txt)


class DotToggle(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(38, 38)
        self.setCursor(Qt.PointingHandCursor)
        icons_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "icons"))
        icon = QIcon()
        icon.addFile(os.path.join(icons_dir, "non-echo.png"), QSize(24, 24), QIcon.Normal, QIcon.Off)
        icon.addFile(os.path.join(icons_dir, "echo.png"),     QSize(24, 24), QIcon.Normal, QIcon.On)
        self.setIcon(icon)
        self.setIconSize(QSize(24, 24))
        self.setStyleSheet("QPushButton { background: transparent; border: none; padding: 0px; }")


# ── Section divider ────────────────────────────────────────────
class SectionLabel(QLabel):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setStyleSheet(
            f"color:{AMBER}; font-size:12px; font-weight:700; "
            f"letter-spacing:1.5px; background:transparent;"
        )


# ── Avatar picker ──────────────────────────────────────────────
class AvatarPicker(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(90, 90)
        self._pixmap = None
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click to upload photo")

    def mousePressEvent(self, _):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose Profile Photo", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if path:
            self._pixmap = QPixmap(path)
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        cx, cy, r = w // 2, h // 2, min(w, h) // 2

        # Circle clip
        clip = QPainterPath()
        clip.addEllipse(QRectF(0, 0, w, h))
        p.setClipPath(clip)

        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            ox = (w - scaled.width())  // 2
            oy = (h - scaled.height()) // 2
            p.drawPixmap(ox, oy, scaled)
        else:
            # Placeholder gradient
            grad = QLinearGradient(0, 0, w, h)
            grad.setColorAt(0, QColor(AMBER))
            grad.setColorAt(1, QColor(ORANGE))
            p.fillRect(0, 0, w, h, QBrush(grad))
            p.setFont(QFont("Segoe UI", 11, QFont.Bold))
            p.setPen(QColor("#1A1B25"))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, "Photo")

        p.setClipping(False)

        # Ring
        ring_pen = QPen(QColor(AMBER), 2.5)
        p.setPen(ring_pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(1.5, 1.5, w - 3, h - 3))

        # Camera badge
        badge_r = 14
        bx = w - badge_r - 2
        by = h - badge_r - 2
        badge_path = QPainterPath()
        badge_path.addEllipse(QRectF(bx - badge_r, by - badge_r, badge_r * 2, badge_r * 2))
        badge_grad = QLinearGradient(bx - badge_r, by - badge_r, bx + badge_r, by + badge_r)
        badge_grad.setColorAt(0, QColor(AMBER))
        badge_grad.setColorAt(1, QColor(ORANGE))
        p.fillPath(badge_path, QBrush(badge_grad))
        p.setFont(QFont("Segoe UI", 10, QFont.Bold))
        p.setPen(QColor("#1A1B25"))
        p.drawText(QRectF(bx - badge_r, by - badge_r, badge_r * 2, badge_r * 2), Qt.AlignCenter, "+")
        p.end()

    def pixmap(self): return self._pixmap


# ── GlassCard (same as login) ──────────────────────────────────
class GlassCard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMaximumWidth(700)
        self.setMinimumWidth(380)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = 20
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), r, r)
        p.setBrush(QBrush(QColor(255, 255, 255, 252)))
        p.setPen(QPen(QColor(230, 225, 210, 160), 1.0))
        p.drawPath(path)
        sheen = QLinearGradient(0, 0, 0, 32)
        sheen.setColorAt(0.0, QColor(255, 255, 255, 120))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(QBrush(sheen))
        p.setPen(Qt.NoPen)
        sheen_path = QPainterPath()
        sheen_path.addRoundedRect(QRectF(0, 0, w, 32), r, r)
        p.drawPath(sheen_path)
        p.end()


# ── ImagePanel (same as login) ─────────────────────────────────
class ImagePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap(BG_IMAGE) if os.path.exists(BG_IMAGE) else QPixmap()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()

        if self._pixmap.isNull():
            p.fillRect(0, 0, w, h, QColor("#0D0E12"))
        else:
            pw, ph = self._pixmap.width(), self._pixmap.height()
            scale  = max(w / pw, h / ph)
            sw, sh = int(pw * scale), int(ph * scale)
            ox, oy = (w - sw) // 2, (h - sh) // 2
            p.drawPixmap(ox, oy, sw, sh, self._pixmap)

        overlay = QLinearGradient(0, 0, 0, h)
        overlay.setColorAt(0.0, QColor(10, 10, 18, 160))
        overlay.setColorAt(0.45, QColor(10, 10, 18, 100))
        overlay.setColorAt(1.0, QColor(10, 10, 18, 220))
        p.fillRect(0, 0, w, h, QBrush(overlay))

        # Logo badge
        p.setPen(Qt.NoPen)
        lx, ly = 32, 32
        logo_px = QPixmap(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "icons", "logo.png"))
        if not logo_px.isNull():
            scaled_logo = logo_px.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            p.drawPixmap(lx, ly, scaled_logo)
        else:
            badge_grad = QLinearGradient(lx, ly, lx + 60, ly + 60)
            badge_grad.setColorAt(0, QColor(AMBER))
            badge_grad.setColorAt(1, QColor(ORANGE))
            p.setBrush(QBrush(badge_grad))
            badge_path = QPainterPath()
            badge_path.addRoundedRect(lx, ly, 60, 60, 10, 10)
            p.drawPath(badge_path)
            p.setFont(QFont("Segoe UI", 14, QFont.Bold))
            p.setPen(QColor("#0D0E12"))
            p.drawText(lx, ly, 60, 60, Qt.AlignCenter, "HPS")
        p.setFont(QFont("Segoe UI", 13, QFont.Bold))
        p.setPen(QColor("#E8E9EF"))
        p.drawText(lx + 60, ly, 200, 34, Qt.AlignVCenter | Qt.AlignLeft, "HamsterPetShop")

        # Side text
        p.setFont(QFont("Segoe UI", 27, QFont.Bold))
        p.setPen(QColor("#E8E9EF"))
        p.drawText(32, h - 172, w - 64, 38, Qt.AlignLeft | Qt.AlignVCenter, "JOIN THE")
        p.setPen(QColor(AMBER))
        p.drawText(32, h - 130, w - 64, 38, Qt.AlignLeft | Qt.AlignVCenter, "FAMILY")
        p.setFont(QFont("Segoe UI", 11))
        p.setPen(QColor("#8A8FA8"))
        p.drawText(32, h - 96, w - 64, 30, Qt.AlignLeft | Qt.AlignVCenter, "Every hamster deserves the best.")
        p.end()


# ── Step indicator ─────────────────────────────────────────────
class StepIndicator(QWidget):
    def __init__(self, steps, parent=None):
        super().__init__(parent)
        self._steps   = steps
        self._current = 0
        self.setFixedHeight(55)

    def set_step(self, idx):
        self._current = idx
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h  = self.width(), self.height()
        n     = len(self._steps)
        r     = 13
        gap   = (w - n * r * 2) / (n + 1)

        for i, label in enumerate(self._steps):
            cx = int(gap * (i + 1) + r * (2 * i + 1))
            cy = h // 2 - 4

            done    = i < self._current
            active  = i == self._current

            if done:
                p.setBrush(QBrush(QColor(AMBER)))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
                p.setFont(QFont("Segoe UI", 9, QFont.Bold))
                p.setPen(QColor("#1A1B25"))
                p.drawText(QRectF(cx - r, cy - r, r * 2, r * 2), Qt.AlignCenter, "✓")
            elif active:
                grad = QLinearGradient(cx - r, cy - r, cx + r, cy + r)
                grad.setColorAt(0, QColor(AMBER))
                grad.setColorAt(1, QColor(ORANGE))
                p.setBrush(QBrush(grad))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
                p.setFont(QFont("Segoe UI", 9, QFont.Bold))
                p.setPen(QColor("#1A1B25"))
                p.drawText(QRectF(cx - r, cy - r, r * 2, r * 2), Qt.AlignCenter, str(i + 1))
            else:
                p.setBrush(QBrush(QColor(230, 225, 210)))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
                p.setFont(QFont("Segoe UI", 9))
                p.setPen(QColor(TEXT_SF))
                p.drawText(QRectF(cx - r, cy - r, r * 2, r * 2), Qt.AlignCenter, str(i + 1))

            # Connector line
            if i < n - 1:
                nx = int(gap * (i + 2) + r * (2 * i + 3))
                line_color = QColor(AMBER) if done else QColor(220, 215, 205)
                p.setPen(QPen(line_color, 1.5))
                p.drawLine(cx + r, cy, nx - r, cy)

            # Label below
            p.setFont(QFont("Segoe UI", 8))
            p.setPen(QColor(AMBER if active or done else TEXT_SF))
            p.drawText(QRectF(cx - 40, cy + r + 4, 80, 14), Qt.AlignCenter, label)

        p.end()


# ── CreateAccountForm ──────────────────────────────────────────
class CreateAccountForm(QWidget):
    account_created  = pyqtSignal(dict)
    back_to_login    = pyqtSignal()

    STEPS = ["Account", "Profile", "Review"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._step = 0
        self._build()

    def paintEvent(self, _):
        p = QPainter(self)
        grad = QLinearGradient(0, 0, 0, self.height())
        grad.setColorAt(0.0, QColor("#FFFBF0"))
        grad.setColorAt(1.0, QColor("#FFF6DC"))
        p.fillRect(self.rect(), QBrush(grad))
        p.end()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 0, 20, 0)
        outer.addStretch(1)

        self._card = GlassCard()
        card_lay = QVBoxLayout(self._card)
        card_lay.setContentsMargins(24, 36, 24, 36)
        card_lay.setSpacing(0)

        # Header
        greet = QLabel("HamsterPetShop")
        greet.setStyleSheet(f"color:{TEXT_SF}; font-size:14px; font-weight:500; background:transparent;")
        card_lay.addWidget(greet)
        card_lay.addSpacing(2)

        title = QLabel("Create your account")
        title.setStyleSheet(f"color:{TEXT_DK}; font-size:23px; font-weight:800; background:transparent;")
        card_lay.addWidget(title)
        card_lay.addSpacing(8)

        bar = QFrame()
        bar.setFixedSize(40, 3)
        bar.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {AMBER},stop:1 {ORANGE}); border-radius:2px;"
        )
        card_lay.addWidget(bar)
        card_lay.addSpacing(16)

        # Step indicator
        self._steps_widget = StepIndicator(self.STEPS)
        card_lay.addWidget(self._steps_widget)
        card_lay.addSpacing(20)

        # Scrollable content area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { width: 4px; background: transparent; }"
            "QScrollBar::handle:vertical { background: rgba(245,158,11,0.35); border-radius: 2px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        )
        card_lay.addWidget(scroll, 1)

        self._pages_widget = QWidget()
        self._pages_widget.setStyleSheet("background: transparent;")
        self._pages_layout = QVBoxLayout(self._pages_widget)
        self._pages_layout.setContentsMargins(0, 0, 8, 0)
        self._pages_layout.setSpacing(0)

        self._page_account = self._build_account_page()
        self._page_profile = self._build_profile_page()
        self._page_review  = self._build_review_page()

        self._pages_layout.addWidget(self._page_account)
        self._pages_layout.addWidget(self._page_profile)
        self._pages_layout.addWidget(self._page_review)

        self._page_profile.hide()
        self._page_review.hide()

        scroll.setWidget(self._pages_widget)
        card_lay.addWidget(scroll)
        card_lay.addSpacing(16)

        # Error label
        self._err = QLabel("")
        self._err.setStyleSheet(
            f"color:{DANGER}; font-size:13px; font-weight:500; background:transparent;"
        )
        self._err.setVisible(False)
        card_lay.addWidget(self._err)
        card_lay.addSpacing(8)

        # Navigation buttons
        nav = QHBoxLayout()
        nav.setSpacing(10)

        self._btn_back = QPushButton("← Back")
        self._btn_back.setFixedHeight(40)
        self._btn_back.setCursor(Qt.PointingHandCursor)
        self._btn_back.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {TEXT_MD};
                border: 1.5px solid rgba(180,185,200,160);
                border-radius: 12px;
                font-size: 15px; font-weight: 600;
            }}
            QPushButton:hover {{ border-color: {AMBER}; color: {AMBER}; }}
        """)
        self._btn_back.clicked.connect(self._go_back)
        self._btn_back.setVisible(False)
        nav.addWidget(self._btn_back)

        self._btn_next = QPushButton("Continue")
        self._btn_next.setFixedHeight(48)
        self._btn_next.setCursor(Qt.PointingHandCursor)
        self._btn_next.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER},stop:1 {ORANGE});
                color: #ffffff; border: none; border-radius: 12px;
                font-size: 20px; font-weight: 800;
            }}
            QPushButton:hover   {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER_LT},stop:1 {AMBER}); }}
            QPushButton:pressed {{ background: {ORANGE}; }}
        """)
        self._btn_next.clicked.connect(self._go_next)
        nav.addWidget(self._btn_next)
        card_lay.addLayout(nav)
        card_lay.addSpacing(14)

        # Back to login
        back_row = QHBoxLayout()
        back_row.setContentsMargins(0, 0, 0, 0)
        already = QLabel("Already have an account?")
        already.setStyleSheet(f"color:{TEXT_SF}; font-size:14px; background:transparent;")
        btn_login = QPushButton("Sign in")
        btn_login.setCursor(Qt.PointingHandCursor)
        btn_login.setFlat(True)
        btn_login.setStyleSheet(f"""
            QPushButton {{ color:{AMBER}; font-size:16px; font-weight:700;
                background:transparent; border:none; padding:0; }}
            QPushButton:hover {{ color:{ORANGE}; }}
        """)
        btn_login.clicked.connect(self.back_to_login.emit)
        back_row.addWidget(already)
        back_row.addSpacing(4)
        back_row.addWidget(btn_login)
        back_row.addStretch()
        card_lay.addLayout(back_row)

        outer.addWidget(self._card)
        outer.addStretch(1)

    # ── Page 1: Account ────────────────────────────────────────
    def _build_account_page(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)

        lay.addWidget(SectionLabel("ACCOUNT CREDENTIALS"))
        lay.addSpacing(6)

        self._email = FloatField("Email address")
        lay.addWidget(self._email)
        lay.addSpacing(8)

        # Username
        self._username = FloatField("Username")
        lay.addWidget(self._username)
        lay.addSpacing(8)

        # Password row
        pw_row = QHBoxLayout(); pw_row.setSpacing(6); pw_row.setContentsMargins(0, 0, 0, 0)
        self._password = FloatField("Password", password=True)
        self._dot_pw   = DotToggle()
        self._dot_pw.toggled.connect(lambda on: self._password.set_echo(on))
        pw_row.addWidget(self._password); pw_row.addWidget(self._dot_pw, alignment=Qt.AlignBottom)
        lay.addLayout(pw_row)
        lay.addSpacing(8)

        # Confirm password row
        cp_row = QHBoxLayout(); cp_row.setSpacing(6); cp_row.setContentsMargins(0, 0, 0, 0)
        self._confirm = FloatField("Confirm password", password=True)
        self._dot_cp  = DotToggle()
        self._dot_cp.toggled.connect(lambda on: self._confirm.set_echo(on))
        cp_row.addWidget(self._confirm); cp_row.addWidget(self._dot_cp, alignment=Qt.AlignBottom)
        lay.addLayout(cp_row)
        lay.addSpacing(12)

        # Strength bar
        self._strength_bar = _StrengthBar()
        lay.addWidget(self._strength_bar)
        self._password._input.textChanged.connect(self._strength_bar.update_strength)

        return w

    # ── Page 2: Profile ────────────────────────────────────────
    def _build_profile_page(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)

        # Avatar row
        avatar_row = QHBoxLayout(); avatar_row.setSpacing(16)
        self._avatar = AvatarPicker()
        avatar_hint = QVBoxLayout(); avatar_hint.setSpacing(2)
        avatar_hint.addWidget(QLabel("Profile photo",
            styleSheet=f"color:{TEXT_DK}; font-size:14px; font-weight:700; background:transparent;"))
        avatar_hint.addWidget(QLabel("Click the circle to upload",
            styleSheet=f"color:{TEXT_SF}; font-size:12px; background:transparent;"))
        avatar_hint.addWidget(QLabel("PNG, JPG up to 5MB",
            styleSheet=f"color:{TEXT_SF}; font-size:11px; background:transparent;"))
        avatar_hint.addStretch()
        avatar_row.addWidget(self._avatar)
        avatar_row.addLayout(avatar_hint, 1)
        lay.addLayout(avatar_row)
        lay.addSpacing(16)

        div = QFrame(); div.setFrameShape(QFrame.HLine)
        div.setStyleSheet("background:rgba(0,0,0,0.06); max-height:1px; border:none;")
        lay.addWidget(div)
        lay.addSpacing(12)

        lay.addWidget(SectionLabel("PERSONAL INFORMATION"))
        lay.addSpacing(6)

        # First / last name side by side
        name_row = QHBoxLayout(); name_row.setSpacing(16)
        self._first_name = FloatField("First name")
        self._last_name  = FloatField("Last name")
        name_row.addWidget(self._first_name)
        name_row.addWidget(self._last_name)
        lay.addLayout(name_row)
        lay.addSpacing(4)

        # Age / birth date side by side
        dob_row = QHBoxLayout(); dob_row.setSpacing(16)

        # Age — labelled SpinBox container
        age_container = QWidget(); age_container.setStyleSheet("background:transparent;")
        age_container.setFixedHeight(70)
        age_vlay = QVBoxLayout(age_container)
        age_vlay.setContentsMargins(0, 0, 0, 0); age_vlay.setSpacing(0)
        age_lbl = QLabel("Age")
        age_lbl.setStyleSheet(f"color:{AMBER}; font-size:11px; font-weight:700; background:transparent;")
        self._age = QSpinBox()
        self._age.setRange(0, 150)
        self._age.setValue(18)
        self._age.setReadOnly(True)
        self._age.setButtonSymbols(QSpinBox.NoButtons)
        self._age.setStyleSheet(f"""
            QSpinBox {{
                background: rgba(180, 185, 200, 0.05);
                border: 1px solid rgba(180, 185, 200, 120);
                border-radius: 10px;
                color: {TEXT_DK};
                font-size: 15px;
                font-family: 'Segoe UI';
                padding: 6px 12px;
                selection-background-color: {AMBER};
            }}
            QSpinBox:focus {{
                border: 2px solid {AMBER};
                background: transparent;
            }}
            QSpinBox::up-button, QSpinBox::down-button {{
                width: 24px;
                border: none;
                background: transparent;
            }}
            QSpinBox::up-arrow {{
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-bottom: 6px solid {AMBER};
                width: 0; height: 0;
            }}
            QSpinBox::down-arrow {{
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 6px solid {AMBER};
                width: 0; height: 0;
            }}
        """)
        age_vlay.addWidget(age_lbl)
        age_vlay.addWidget(self._age)
        age_vlay.addStretch()
        dob_row.addWidget(age_container)

        # Birthday — labelled DateEdit container
        bday_container = QWidget(); bday_container.setStyleSheet("background:transparent;")
        bday_container.setFixedHeight(70)
        bday_vlay = QVBoxLayout(bday_container)
        bday_vlay.setContentsMargins(0, 0, 0, 0); bday_vlay.setSpacing(0)
        bday_lbl = QLabel("Birthday")
        bday_lbl.setStyleSheet(f"color:{AMBER}; font-size:11px; font-weight:700; background:transparent;")
        self._birthday = QDateEdit()
        self._birthday.setCalendarPopup(True)
        self._birthday.setDate(QDate(2000, 1, 1))
        self._birthday.setDisplayFormat("MM/dd/yyyy")
        self._birthday.setStyleSheet(styles.date_edit_style())
        self._birthday.calendarWidget().setStyleSheet(styles.calendar_style())
        bday_vlay.addWidget(bday_lbl)
        bday_vlay.addWidget(self._birthday)
        bday_vlay.addStretch()
        dob_row.addWidget(bday_container)

        lay.addLayout(dob_row)
        lay.addSpacing(4)
        
        self._birthday.dateChanged.connect(self._calculate_age)
        self._calculate_age(self._birthday.date())

        self._location = FloatField("City / Location")
        lay.addWidget(self._location)

        lay.addStretch()
        return w

    def _calculate_age(self, dob):
        today = QDate.currentDate()
        age = today.year() - dob.year()
        if today.month() < dob.month() or (today.month() == dob.month() and today.day() < dob.day()):
            age -= 1
        self._age.setValue(max(0, age))

    # ── Page 3: Review ─────────────────────────────────────────
    def _build_review_page(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)

        lay.addWidget(SectionLabel("REVIEW YOUR DETAILS"))
        lay.addSpacing(10)

        # Avatar + name summary
        top_row = QHBoxLayout(); top_row.setSpacing(14)
        self._review_avatar = _ReviewAvatar()
        top_row.addWidget(self._review_avatar)
        name_block = QVBoxLayout(); name_block.setSpacing(2)
        self._rv_name     = QLabel("—")
        self._rv_name.setStyleSheet(f"color:{TEXT_DK}; font-size:17px; font-weight:800; background:transparent;")
        self._rv_username = QLabel("—")
        self._rv_username.setStyleSheet(f"color:{AMBER}; font-size:13px; font-weight:600; background:transparent;")
        self._rv_location = QLabel("—")
        self._rv_location.setStyleSheet(f"color:{TEXT_SF}; font-size:12px; background:transparent;")
        name_block.addWidget(self._rv_name)
        name_block.addWidget(self._rv_username)
        name_block.addWidget(self._rv_location)
        name_block.addStretch()
        top_row.addLayout(name_block, 1)
        lay.addLayout(top_row)
        lay.addSpacing(14)

        # Detail rows
        self._rv_rows_widget = QWidget(); self._rv_rows_widget.setStyleSheet("background:transparent;")
        self._rv_rows_lay = QVBoxLayout(self._rv_rows_widget)
        self._rv_rows_lay.setContentsMargins(0, 0, 0, 0); self._rv_rows_lay.setSpacing(0)
        lay.addWidget(self._rv_rows_widget)

        # Terms note
        lay.addSpacing(10)
        terms = QLabel("By creating an account you agree to our Terms of Service and Privacy Policy.")
        terms.setWordWrap(True)
        terms.setStyleSheet(f"color:{TEXT_SF}; font-size:11px; background:transparent;")
        lay.addWidget(terms)

        lay.addStretch()
        return w

    # ── Navigation logic ───────────────────────────────────────
    def _go_next(self):
        self._clear_error()
        if self._step == 0:
            err = self._validate_account()
            if err: self._show_error(err); return
            self._step = 1
            self._page_account.hide()
            self._page_profile.show()
            self._btn_back.setVisible(True)
            self._btn_next.setText("Continue →")
        elif self._step == 1:
            err = self._validate_profile()
            if err: self._show_error(err); return
            self._step = 2
            self._page_profile.hide()
            self._populate_review()
            self._page_review.show()
            self._btn_next.setText("Create Account")
        elif self._step == 2:
            self._submit()
            return
        self._steps_widget.set_step(self._step)

    def _go_back(self):
        self._clear_error()
        if self._step == 1:
            self._step = 0
            self._page_profile.hide()
            self._page_account.show()
            self._btn_back.setVisible(False)
            self._btn_next.setText("Continue →")
        elif self._step == 2:
            self._step = 1
            self._page_review.hide()
            self._page_profile.show()
            self._btn_next.setText("Continue →")
        self._steps_widget.set_step(self._step)

    def _validate_account(self):
        if not self._email.text().strip():
            return "⚠  Please enter your email address."
        if "@" not in self._email.text() or "." not in self._email.text():
            return "⚠  Please enter a valid email address."
        if not self._username.text().strip():
            return "⚠  Please choose a username."
        if len(self._username.text().strip()) < 3:
            return "⚠  Username must be at least 3 characters."
        if not self._password.text():
            return "⚠  Please enter a password."
        if len(self._password.text()) < 6:
            return "⚠  Password must be at least 6 characters."
        if self._password.text() != self._confirm.text():
            return "⚠  Passwords do not match."
        return ""

    def _validate_profile(self):
        if not self._first_name.text().strip():
            return "⚠  Please enter your first name."
        if not self._last_name.text().strip():
            return "⚠  Please enter your last name."
        if self._age.value() < 1:
            return "⚠  Please enter a valid age."
        return ""

    def _populate_review(self):
        full = f"{self._first_name.text().strip()} {self._last_name.text().strip()}"
        self._rv_name.setText(full)
        self._rv_username.setText(f"@{self._username.text().strip()}")
        loc = self._location.text().strip() or "Location not set"
        self._rv_location.setText(loc)

        if self._avatar.pixmap() and not self._avatar.pixmap().isNull():
            self._review_avatar.set_pixmap(self._avatar.pixmap())
        else:
            initials = (self._first_name.text().strip()[:1] +
                        self._last_name.text().strip()[:1]).upper()
            self._review_avatar.set_initials(initials)

        # Rebuild detail rows
        while self._rv_rows_lay.count():
            it = self._rv_rows_lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        rows = [
            ("Email",    self._email.text().strip()),
            ("Age",      str(self._age.value())),
            ("Birthday", self._birthday.date().toString("MM/dd/yyyy")),
            ("Location", self._location.text().strip() or "—"),
        ]
        for label, value in rows:
            row_w = QWidget(); row_w.setStyleSheet(
                f"background:rgba(245,158,11,0.05); border-radius:8px;")
            row_h = QHBoxLayout(row_w)
            row_h.setContentsMargins(12, 8, 12, 8)
            lbl = QLabel(label)
            lbl.setStyleSheet(f"color:{TEXT_SF}; font-size:12px; font-weight:600; background:transparent;")
            lbl.setFixedWidth(72)
            val = QLabel(value)
            val.setStyleSheet(f"color:{TEXT_DK}; font-size:13px; font-weight:600; background:transparent;")
            row_h.addWidget(lbl); row_h.addWidget(val, 1)
            self._rv_rows_lay.addWidget(row_w)
            self._rv_rows_lay.addSpacing(4)

    def _submit(self):
        data = {
            "email":      self._email.text().strip(),
            "username":   self._username.text().strip(),
            "password":   self._password.text(),
            "first_name": self._first_name.text().strip(),
            "last_name":  self._last_name.text().strip(),
            "age":        self._age.value(),
            "birthday":   self._birthday.date().toString("MM/dd/yyyy"),
            "location":   self._location.text().strip(),
            "avatar":     self._avatar.pixmap(),
        }
        self.account_created.emit(data)

    def _show_error(self, msg):
        self._err.setText(msg)
        self._err.setVisible(True)

    def _clear_error(self):
        self._err.setVisible(False)


# ── Password strength bar ──────────────────────────────────────
class _StrengthBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._score = 0
        self.setFixedHeight(28)  # was 22 — extra room for the label

    def update_strength(self, pwd):
        s = 0
        if len(pwd) >= 6:  s += 1
        if len(pwd) >= 10: s += 1
        if any(c.isupper() for c in pwd): s += 1
        if any(c.isdigit() for c in pwd): s += 1
        if any(c in "!@#$%^&*" for c in pwd): s += 1
        self._score = s
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        seg_w  = (w - 16) // 5
        labels = ["", "Weak", "Fair", "Good", "Strong", "Very strong"]
        colors = ["#E5E7EB", DANGER, "#F97316", AMBER, SUCCESS, SUCCESS]

        for i in range(5):
            x = i * (seg_w + 4)
            r = QRectF(x, 2, seg_w, 6)  # slightly taller segment, sits at y=2
            path = QPainterPath(); path.addRoundedRect(r, 3, 3)
            if i < self._score:
                p.fillPath(path, QBrush(QColor(colors[self._score])))
            else:
                p.fillPath(path, QBrush(QColor("#E5E7EB")))

        if self._score > 0:
            p.setFont(QFont("Segoe UI", 9))
            p.setPen(QColor(colors[self._score]))
            p.drawText(QRectF(0, 12, w, 16), Qt.AlignLeft, labels[self._score])  # label at y=12, height=16 → fits in 28px total
        p.end()


# ── Small review avatar ────────────────────────────────────────
class _ReviewAvatar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 60)
        self._pixmap   = None
        self._initials = "?"

    def set_pixmap(self, px):   self._pixmap = px;   self._initials = None; self.update()
    def set_initials(self, i):  self._initials = i;  self._pixmap = None;   self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        clip = QPainterPath(); clip.addEllipse(QRectF(0, 0, w, h))
        p.setClipPath(clip)
        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(w, h, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap((w - scaled.width()) // 2, (h - scaled.height()) // 2, scaled)
        else:
            grad = QLinearGradient(0, 0, w, h)
            grad.setColorAt(0, QColor(AMBER)); grad.setColorAt(1, QColor(ORANGE))
            p.fillRect(0, 0, w, h, QBrush(grad))
            p.setFont(QFont("Segoe UI", 16, QFont.Bold))
            p.setPen(QColor("#1A1B25"))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, self._initials or "?")
        p.setClipping(False)
        p.setPen(QPen(QColor(AMBER), 2))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(1, 1, w - 2, h - 2))
        p.end()


# ── CreateAccountWindow ────────────────────────────────────────
class CreateAccountWindow(QMainWindow):
    account_created  = pyqtSignal(dict)
    back_to_login    = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("HamsterPetShop — Create Account")
        self.setMinimumSize(960, 660)
        self.resize(1140, 720)

        central = QWidget()
        self.setCentralWidget(central)
        central.setStyleSheet("background: #0D0E12;")

        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._panel = ImagePanel()
        layout.addWidget(self._panel, 45)

        self._form = CreateAccountForm()
        self._form.account_created.connect(self._handle_created)
        self._form.back_to_login.connect(self.back_to_login.emit)
        layout.addWidget(self._form, 55)

        # Fade in
        eff = QGraphicsOpacityEffect(self._form)
        self._form.setGraphicsEffect(eff)
        eff.setOpacity(0.0)
        self._fade = QPropertyAnimation(eff, b"opacity")
        self._fade.setDuration(700)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        QTimer.singleShot(100, self._fade.start)

    def _handle_created(self, data):
        # Actual DB insertion is handled by LoginWindow._on_account_created
        # via database.database.create_user (MySQL sp_CreateUser).
        self.account_created.emit(data)

    def show_error(self, msg: str):
        """Surface a MySQL/DB error back into the form's error label."""
        if hasattr(self._form, '_show_error'):
            self._form._show_error(msg)