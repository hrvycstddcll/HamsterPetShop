import sys
from PyQt5.QtWidgets import (
    QApplication, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout, QWidget, QFrame,
    QGraphicsDropShadowEffect
)
from PyQt5.QtCore import Qt, QPoint, pyqtSignal, QSize
from PyQt5.QtGui import (
    QPainter, QPixmap, QColor, QPainterPath,
    QLinearGradient, QPen, QCursor, QIcon
)


# ── Palette ────────────────────────────────────────────────────────────────────
PRIMARY      = "#ff8ba7"
PRIMARY_DARK = "#ee7d99"
TERTIARY     = "#5ed8ff"
ON_SURFACE   = "#e5e3ff"
ON_SURFACE_V = "#aaa8c3"
ON_PRIMARY   = "#1e0070"
ADMIN_COLOR  = "#a78bfa"
ADMIN_DARK   = "#8b6fe0"

ACCOUNTS: dict = {}


# ── Helpers ────────────────────────────────────────────────────────────────────
def _tinted_pixmap(path: str, size: int = 20, alpha: int = 90) -> QPixmap:
    src = QPixmap(path)
    if src.isNull():
        return src
    src = src.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    result = QPixmap(src.size())
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.drawPixmap(0, 0, src)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(result.rect(), QColor(255, 255, 255, alpha))
    painter.end()
    return result


# ── Icon Input ──────────────────────────────────────────────────────────────────
class IconLineEdit(QWidget):
    def __init__(self, placeholder, icon_path, echo=QLineEdit.Normal,
                 has_toggle=False, toggle_show_path="", toggle_hide_path="",
                 parent=None):
        super().__init__(parent)
        self._focused = False
        self._pw_visible = False
        self._toggle_show_path = toggle_show_path
        self._toggle_hide_path = toggle_hide_path
        self.setFixedHeight(52)
        self.setAttribute(Qt.WA_TranslucentBackground)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(10)

        self._lbl_icon = QLabel()
        self._lbl_icon.setFixedSize(20, 20)
        self._lbl_icon.setAlignment(Qt.AlignCenter)
        self._lbl_icon.setStyleSheet("background: transparent;")
        px = _tinted_pixmap(icon_path, 20, 90)
        if not px.isNull():
            self._lbl_icon.setPixmap(px)
        row.addWidget(self._lbl_icon)

        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.edit.setEchoMode(echo)
        self.edit.setFrame(False)
        self.edit.setStyleSheet(f"""
            QLineEdit {{
                background: transparent;
                border: none;
                color: {ON_SURFACE};
                font-size: 13px;
                font-weight: 500;
                padding: 0;
            }}
        """)

        _orig_in  = self.edit.focusInEvent
        _orig_out = self.edit.focusOutEvent

        def _focus_in(e):
            self._focused = True
            self.update()
            _orig_in(e)

        def _focus_out(e):
            self._focused = False
            self.update()
            _orig_out(e)

        self.edit.focusInEvent  = _focus_in
        self.edit.focusOutEvent = _focus_out
        row.addWidget(self.edit)

        if has_toggle:
            self.toggle_btn = QPushButton()
            self.toggle_btn.setFixedSize(20, 20)
            self.toggle_btn.setCursor(QCursor(Qt.PointingHandCursor))
            self.toggle_btn.setStyleSheet("""
                QPushButton { background: transparent; border: none; padding: 0; }
            """)
            self._update_toggle_icon()
            self.toggle_btn.clicked.connect(self._toggle_echo)
            row.addWidget(self.toggle_btn)

    def _update_toggle_icon(self):
        path = self._toggle_hide_path if self._pw_visible else self._toggle_show_path
        px = _tinted_pixmap(path, 20, 90)
        if not px.isNull():
            self.toggle_btn.setIcon(QIcon(px))
            self.toggle_btn.setIconSize(QSize(20, 20))

    def _toggle_echo(self):
        self._pw_visible = not self._pw_visible
        self.edit.setEchoMode(
            QLineEdit.Normal if self._pw_visible else QLineEdit.Password
        )
        self._update_toggle_icon()

    def text(self):
        return self.edit.text()

    def clear(self):
        self.edit.clear()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        p.setClipPath(path)
        p.fillPath(path, QColor(255, 255, 255, 20 if self._focused else 13))
        p.setClipping(False)
        if self._focused:
            border = QColor(TERTIARY)
            border.setAlpha(160)
            p.setPen(QPen(border, 1.5))
        else:
            p.setPen(QPen(QColor(255, 255, 255, 25), 1))
        p.drawPath(path)


# ── Glass Card ──────────────────────────────────────────────────────────────────
class GlassCard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 22, 22)
        p.setClipPath(path)
        p.fillPath(path, QColor(12, 12, 31, 178))
        hi = QPainterPath()
        hi.addRoundedRect(0, 0, self.width(), 2, 1, 1)
        p.fillPath(hi, QColor(255, 255, 255, 18))
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 25), 1))
        p.drawPath(path)


# ── Paw Badge ──────────────────────────────────────────────────────────────────
class PawBadge(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(64, 64)
        self.setAttribute(Qt.WA_TranslucentBackground)

        lbl = QLabel("🐾", self)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("font-size: 28px; background: transparent;")
        lbl.setGeometry(0, 0, 64, 64)

        fx = QGraphicsDropShadowEffect(self)
        fx.setBlurRadius(28)
        fx.setOffset(0, 6)
        c = QColor(PRIMARY)
        c.setAlpha(130)
        fx.setColor(c)
        self.setGraphicsEffect(fx)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, 64, 64, 16, 16)
        g = QLinearGradient(0, 0, 64, 64)
        g.setColorAt(0, QColor(PRIMARY))
        g.setColorAt(1, QColor(PRIMARY_DARK))
        p.fillPath(path, g)


# ── Primary Button ──────────────────────────────────────────────────────────────
class PrimaryButton(QPushButton):
    def __init__(self, text, color=PRIMARY, color_dark=PRIMARY_DARK, parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(50)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._apply_style(color, color_dark)
        fx = QGraphicsDropShadowEffect(self)
        fx.setBlurRadius(30)
        fx.setOffset(0, 8)
        c = QColor(color)
        c.setAlpha(110)
        fx.setColor(c)
        self.setGraphicsEffect(fx)

    def _apply_style(self, color, color_dark):
        self.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {color}, stop:1 {color_dark});
                color: {ON_PRIMARY};
                border: none;
                border-radius: 12px;
                font-size: 13px;
                font-weight: 800;
                letter-spacing: 3px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #ffafc4, stop:1 {color});
            }}
            QPushButton:pressed {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {color_dark}, stop:1 #d46a84);
            }}
        """)


# ── Ghost Button ───────────────────────────────────────────────────────────────
class GhostButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(44)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet(f"""
            QPushButton {{
                background: rgba(255,255,255,0.05);
                color: rgba(229,227,255,0.55);
                border: 1px solid rgba(255,255,255,0.12);
                border-radius: 12px;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 2.5px;
            }}
            QPushButton:hover {{
                background: rgba(255,255,255,0.10);
                color: {ON_SURFACE};
            }}
        """)


# ── Window Controls ─────────────────────────────────────────────────────────────
class WindowControls(QWidget):
    close_requested    = pyqtSignal()
    minimize_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)

        specs = [
            ("─", self.minimize_requested, "rgba(255,255,255,0.1)"),
            ("✕", self.close_requested,   "rgba(255,113,108,0.35)"),
        ]
        for icon, sig, hover in specs:
            btn = QPushButton(icon)
            btn.setFixedSize(28, 28)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    border: none;
                    color: rgba(229,227,255,0.6);
                    font-size: 13px;
                    border-radius: 8px;
                }}
                QPushButton:hover {{
                    background: {hover};
                    color: white;
                }}
            """)
            btn.clicked.connect(sig)
            row.addWidget(btn)


# ── Divider Row ─────────────────────────────────────────────────────────────────
class DividerRow(QWidget):
    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        for item in ["line", text, "line"]:
            if item == "line":
                line = QFrame()
                line.setFrameShape(QFrame.HLine)
                line.setStyleSheet("background: rgba(255,255,255,0.10); max-height:1px; border:none;")
                row.addWidget(line, 1)
            else:
                lbl = QLabel(item)
                lbl.setStyleSheet(f"""
                    color: {ON_SURFACE_V};
                    font-size: 9px;
                    font-weight: 700;
                    letter-spacing: 3px;
                    background: transparent;
                """)
                lbl.setAlignment(Qt.AlignCenter)
                row.addWidget(lbl)


# ── Status Label ────────────────────────────────────────────────────────────────
class StatusLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setWordWrap(True)
        self.setStyleSheet("background: transparent;")
        self.hide()

    def show_error(self, msg: str):
        self.setStyleSheet("color: #ff6b6b; font-size: 11px; font-weight: 600; background: transparent;")
        self.setText(f"⚠  {msg}")
        self.show()

    def show_success(self, msg: str):
        self.setStyleSheet("color: #5ed8ff; font-size: 11px; font-weight: 600; background: transparent;")
        self.setText(f"✓  {msg}")
        self.show()

    def clear_status(self):
        self.hide()
        self.setText("")


# ── Role Toggle ─────────────────────────────────────────────────────────────────
class RoleToggle(QWidget):
    role_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedHeight(40)
        self._role = "customer"

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._pill = QWidget()
        self._pill.setAttribute(Qt.WA_TranslucentBackground)
        pill_layout = QHBoxLayout(self._pill)
        pill_layout.setContentsMargins(4, 4, 4, 4)
        pill_layout.setSpacing(4)

        self._btn_customer = self._make_btn("🐹  Customer", "customer")
        self._btn_admin    = self._make_btn("🔑  Admin",    "admin")
        pill_layout.addWidget(self._btn_customer)
        pill_layout.addWidget(self._btn_admin)
        outer.addWidget(self._pill)
        self._refresh()

    def _make_btn(self, label, role):
        btn = QPushButton(label)
        btn.setFixedHeight(32)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.clicked.connect(lambda: self._select(role))
        return btn

    def _select(self, role):
        self._role = role
        self._refresh()
        self.role_changed.emit(role)

    def _refresh(self):
        active_color = ADMIN_COLOR if self._role == "admin" else PRIMARY
        for btn, role in [(self._btn_customer, "customer"), (self._btn_admin, "admin")]:
            if role == self._role:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: {active_color};
                        color: {ON_PRIMARY};
                        border: none; border-radius: 8px;
                        font-size: 11px; font-weight: 800; letter-spacing: 1px;
                    }}
                """)
            else:
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: rgba(255,255,255,0.06);
                        color: rgba(229,227,255,0.50);
                        border: none; border-radius: 8px;
                        font-size: 11px; font-weight: 700; letter-spacing: 1px;
                    }}
                    QPushButton:hover {{
                        background: rgba(255,255,255,0.12);
                        color: {ON_SURFACE};
                    }}
                """)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        p.fillPath(path, QColor(255, 255, 255, 12))
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.drawPath(path)

    @property
    def role(self):
        return self._role


# ── Shared background painter ───────────────────────────────────────────────────
def _paint_background(widget: QWidget, painter: QPainter, bg: QPixmap,
                       extra_glow_color: QColor = None):
    clip = QPainterPath()
    clip.addRoundedRect(0, 0, widget.width(), widget.height(), 12, 12)
    painter.setClipPath(clip)

    if not bg.isNull():
        scaled = bg.scaled(widget.size(), Qt.KeepAspectRatioByExpanding,
                           Qt.SmoothTransformation)
        x = (widget.width()  - scaled.width())  // 2
        y = (widget.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)
    else:
        grad = QLinearGradient(0, 0, widget.width(), widget.height())
        grad.setColorAt(0,   QColor("#0c0c1f"))
        grad.setColorAt(0.5, QColor("#12103a"))
        grad.setColorAt(1,   QColor("#0c0c1f"))
        painter.fillPath(clip, grad)

    painter.fillPath(clip, QColor(0, 0, 0, 50))

    g1 = QPainterPath()
    g1.addEllipse(-160, widget.height() - 200, 400, 400)
    c1 = QColor(PRIMARY); c1.setAlpha(28)
    painter.fillPath(g1, c1)

    g2 = QPainterPath()
    g2.addEllipse(widget.width() - 240, -160, 400, 400)
    c2 = QColor(TERTIARY); c2.setAlpha(22)
    painter.fillPath(g2, c2)

    if extra_glow_color:
        g3 = QPainterPath()
        g3.addEllipse(widget.width() - 100, widget.height() - 100, 300, 300)
        painter.fillPath(g3, extra_glow_color)


# ── Login Window ──────────────────────────────────────────────────────────────
class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Hamster Pet Shop")
        self.setFixedSize(800, 600)
        self._drag_pos = QPoint()
        self.bg = QPixmap("assets/images/H.png")
        self._signup_win = None
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Title bar
        title_bar = QWidget()
        title_bar.setFixedHeight(40)
        title_bar.setAttribute(Qt.WA_TranslucentBackground)
        tb_row = QHBoxLayout(title_bar)
        tb_row.setContentsMargins(12, 8, 12, 0)
        tb_row.addStretch()
        controls = WindowControls()
        controls.close_requested.connect(self.close)
        controls.minimize_requested.connect(self.showMinimized)
        tb_row.addWidget(controls)
        root.addWidget(title_bar)

        # Center card
        center_row = QHBoxLayout()
        center_row.setAlignment(Qt.AlignCenter)

        card = GlassCard()
        card.setFixedWidth(360)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(36, 32, 36, 32)
        cl.setSpacing(0)

        badge_row = QHBoxLayout()
        badge_row.setAlignment(Qt.AlignCenter)
        badge_row.addWidget(PawBadge())
        cl.addLayout(badge_row)
        cl.addSpacing(16)

        title = QLabel("Hamster Pet Shop Login")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("""
            color: white; font-size: 20px; font-weight: 800;
            letter-spacing: -0.3px; background: transparent;
        """)
        cl.addWidget(title)
        cl.addSpacing(26)

        cl.addWidget(self._field_label("USERNAME"))
        cl.addSpacing(6)
        self.username = IconLineEdit("Enter your username", "assets/icons/user.png")
        cl.addWidget(self.username)
        cl.addSpacing(14)

        cl.addWidget(self._field_label("PASSWORD"))
        cl.addSpacing(6)
        self.password = IconLineEdit(
            "••••••••", "assets/icons/padlock.png",
            echo=QLineEdit.Password,
            has_toggle=True,
            toggle_show_path="assets/icons/view.png",
            toggle_hide_path="assets/icons/hide.png"
        )
        cl.addWidget(self.password)
        cl.addSpacing(6)

        self._login_status = StatusLabel()
        cl.addWidget(self._login_status)
        cl.addSpacing(6)

        login_btn = PrimaryButton("LOGIN")
        login_btn.clicked.connect(self._on_login)
        cl.addWidget(login_btn)
        cl.addSpacing(12)

        center_row.addWidget(card)
        root.addLayout(center_row, 1)

        # Footer
        footer = QWidget()
        footer.setAttribute(Qt.WA_TranslucentBackground)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(0, 0, 0, 20)
        fl.setAlignment(Qt.AlignCenter)

        no_account = QLabel("Don't have an account?")
        no_account.setStyleSheet(
            "color: rgba(229,227,255,0.65); font-size: 13px; background: transparent;"
        )
        join_btn = QPushButton("Join the Run")
        join_btn.setCursor(QCursor(Qt.PointingHandCursor))
        join_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {TERTIARY}; font-size: 13px; font-weight: 700;
            }}
            QPushButton:hover {{ color: white; }}
        """)
        join_btn.clicked.connect(self._open_signup)
        fl.addWidget(no_account)
        fl.addSpacing(4)
        fl.addWidget(join_btn)
        root.addWidget(footer)

    @staticmethod
    def _field_label(text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"""
            color: {ON_SURFACE_V}; font-size: 9.5px; font-weight: 700;
            letter-spacing: 3px; background: transparent;
        """)
        return lbl

    def _on_login(self):
        self._login_status.clear_status()
        uname = self.username.text().strip()
        pw    = self.password.text()

        if not uname or not pw:
            self._login_status.show_error("Please enter your username and password.")
            return

        account = ACCOUNTS.get(uname.lower())
        if account is None or account["password"] != pw:
            self._login_status.show_error("Incorrect username or password.")
            return

        role = account["role"].capitalize()
        self._login_status.show_success(f"Welcome back, {account['full_name']}! ({role})")
        print(f"[Login] Authenticated: username={uname!r}, role={account['role']!r}")

    def _open_signup(self):
        self._signup_win = SignUpWindow()
        self._signup_win.go_to_login.connect(self._return_from_signup)
        self._signup_win.show()
        self.hide()

    def _return_from_signup(self):
        self.show()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        _paint_background(self, p, self.bg)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and not self._drag_pos.isNull():
            self.move(event.globalPos() - self._drag_pos)


# ── Sign-Up Window ────────────────────────────────────────────────────────────
class SignUpWindow(QWidget):
    go_to_login = pyqtSignal()

    ADMIN_SECRET = "HAMSTER_ADMIN"   

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Hamster Pet Shop – Sign Up")
        self.setFixedSize(800, 640)
        self._drag_pos = QPoint()
        self.bg = QPixmap("assets/images/H.png")
        self._build_ui()
        self._on_role_changed("customer")  

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Title bar
        title_bar = QWidget()
        title_bar.setFixedHeight(40)
        title_bar.setAttribute(Qt.WA_TranslucentBackground)
        tb_row = QHBoxLayout(title_bar)
        tb_row.setContentsMargins(12, 8, 12, 0)
        tb_row.addStretch()
        controls = WindowControls()
        controls.close_requested.connect(self.close)
        controls.minimize_requested.connect(self.showMinimized)
        tb_row.addWidget(controls)
        root.addWidget(title_bar)

        # Center card
        center_row = QHBoxLayout()
        center_row.setAlignment(Qt.AlignCenter)

        self._card = GlassCard()
        self._card.setFixedWidth(380)
        cl = QVBoxLayout(self._card)
        cl.setContentsMargins(36, 24, 36, 28)
        cl.setSpacing(0)

        badge_row = QHBoxLayout()
        badge_row.setAlignment(Qt.AlignCenter)
        badge_row.addWidget(PawBadge())
        cl.addLayout(badge_row)
        cl.addSpacing(12)

        title = QLabel("Create Your Account")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("""
            color: white; font-size: 19px; font-weight: 800;
            letter-spacing: -0.3px; background: transparent;
        """)
        cl.addWidget(title)
        cl.addSpacing(4)

        subtitle = QLabel("Join the Hamster Pet Shop")
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet(f"""
            color: {ON_SURFACE_V}; font-size: 11px;
            font-weight: 500; background: transparent;
        """)
        cl.addWidget(subtitle)
        cl.addSpacing(16)

        # Role toggle
        cl.addWidget(self._field_label("ACCOUNT TYPE"))
        cl.addSpacing(6)
        self._role_toggle = RoleToggle()
        self._role_toggle.role_changed.connect(self._on_role_changed)
        cl.addWidget(self._role_toggle)
        cl.addSpacing(14)
        
        # Full name
        cl.addWidget(self._field_label("FULL NAME"))
        cl.addSpacing(6)
        self.full_name = IconLineEdit("Your full name", "assets/icons/user.png")
        cl.addWidget(self.full_name)
        cl.addSpacing(12)

        # Email
        cl.addWidget(self._field_label("EMAIL ADDRESS"))
        cl.addSpacing(6)
        self.email = IconLineEdit("you@gmail.com", "assets/icons/user.png")
        cl.addWidget(self.email)
        cl.addSpacing(12)

        # Username
        cl.addWidget(self._field_label("USERNAME"))
        cl.addSpacing(6)
        self.username = IconLineEdit("Choose a username", "assets/icons/user.png")
        cl.addWidget(self.username)
        cl.addSpacing(12)

        # Password
        cl.addWidget(self._field_label("PASSWORD"))
        cl.addSpacing(6)
        self.password = IconLineEdit(
            "Min. 8 characters", "assets/icons/padlock.png",
            echo=QLineEdit.Password,
            has_toggle=True,
            toggle_show_path="assets/icons/view.png",
            toggle_hide_path="assets/icons/hide.png"
        )
        cl.addWidget(self.password)
        cl.addSpacing(12)

        # Confirm password 
        self._confirm_lbl = self._field_label("CONFIRM PASSWORD")
        self._confirm_lbl.hide()
        cl.addWidget(self._confirm_lbl)

        self._confirm_sp = QWidget(); self._confirm_sp.setFixedHeight(6); self._confirm_sp.hide()
        cl.addWidget(self._confirm_sp)

        self.confirm_password = IconLineEdit(
            "Re-enter password", "assets/icons/padlock.png",
            echo=QLineEdit.Password,
            has_toggle=True,
            toggle_show_path="assets/icons/view.png",
            toggle_hide_path="assets/icons/hide.png"
        )
        self.confirm_password.hide()
        cl.addWidget(self.confirm_password)

        self._confirm_sp2 = QWidget(); self._confirm_sp2.setFixedHeight(12); self._confirm_sp2.hide()
        cl.addWidget(self._confirm_sp2)

        # Admin code 
        self._admin_lbl = self._field_label("ADMIN SECRET CODE")
        self._admin_lbl.hide()
        cl.addWidget(self._admin_lbl)

        self._admin_sp1 = QWidget(); self._admin_sp1.setFixedHeight(6); self._admin_sp1.hide()
        cl.addWidget(self._admin_sp1)

        self.admin_code = IconLineEdit(
            "Enter admin secret code", "assets/icons/padlock.png",
            echo=QLineEdit.Password,
            has_toggle=True,
            toggle_show_path="assets/icons/view.png",
            toggle_hide_path="assets/icons/hide.png"
        )
        self.admin_code.hide()
        cl.addWidget(self.admin_code)

        self._admin_sp2 = QWidget(); self._admin_sp2.setFixedHeight(12); self._admin_sp2.hide()
        cl.addWidget(self._admin_sp2)

        # Status
        cl.addSpacing(4)
        self._status = StatusLabel()
        cl.addWidget(self._status)
        cl.addSpacing(4)

        # Sign-up button
        self._signup_btn = PrimaryButton("CREATE ACCOUNT")
        self._signup_btn.clicked.connect(self._on_signup)
        cl.addWidget(self._signup_btn)

        center_row.addWidget(self._card)
        root.addLayout(center_row, 1)

        # Footer
        footer = QWidget()
        footer.setAttribute(Qt.WA_TranslucentBackground)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(0, 0, 0, 16)
        fl.setAlignment(Qt.AlignCenter)

        already_lbl = QLabel("Already have an account?")
        already_lbl.setStyleSheet(
            "color: rgba(229,227,255,0.65); font-size: 13px; background: transparent;"
        )
        login_btn = QPushButton("Back to Login")
        login_btn.setCursor(QCursor(Qt.PointingHandCursor))
        login_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {TERTIARY}; font-size: 13px; font-weight: 700;
            }}
            QPushButton:hover {{ color: white; }}
        """)
        login_btn.clicked.connect(self._go_login)
        fl.addWidget(already_lbl)
        fl.addSpacing(4)
        fl.addWidget(login_btn)
        root.addWidget(footer)

    @staticmethod
    def _field_label(text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"""
            color: {ON_SURFACE_V}; font-size: 9.5px; font-weight: 700;
            letter-spacing: 3px; background: transparent;
        """)
        return lbl

    def _on_role_changed(self, role: str):
        is_admin = role == "admin"

        # Confirm password
        for w in [self._confirm_lbl, self._confirm_sp,
                  self.confirm_password, self._confirm_sp2]:
            w.setVisible(not is_admin)

        # Admin secret code
        for w in [self._admin_lbl, self._admin_sp1,
                  self.admin_code, self._admin_sp2]:
            w.setVisible(is_admin)

        self._status.clear_status()

        if is_admin:
            self._signup_btn._apply_style(ADMIN_COLOR, ADMIN_DARK)
            sc = QColor(ADMIN_COLOR)
        else:
            self._signup_btn._apply_style(PRIMARY, PRIMARY_DARK)
            sc = QColor(PRIMARY)
        sc.setAlpha(110)
        self._signup_btn.graphicsEffect().setColor(sc)
        self.update()

    def _go_login(self):
        self.go_to_login.emit()
        self.close()

    def _on_signup(self):
        self._status.clear_status()
        full_name = self.full_name.text().strip()
        email_val = self.email.text().strip()
        uname     = self.username.text().strip()
        pw        = self.password.text()
        role      = self._role_toggle.role

        if not full_name:
            self._status.show_error("Full name is required."); return
        if not email_val or "@" not in email_val:
            self._status.show_error("Please enter a valid email address."); return
        if not uname:
            self._status.show_error("Username is required."); return
        if len(uname) < 3:
            self._status.show_error("Username must be at least 3 characters."); return
        if not pw:
            self._status.show_error("Password is required."); return
        if len(pw) < 8:
            self._status.show_error("Password must be at least 8 characters."); return

        # Customer: confirm password required
        if role == "customer":
            cpw = self.confirm_password.text()
            if pw != cpw:
                self._status.show_error("Passwords do not match."); return

        # Admin: secret code required
        if role == "admin":
            code = self.admin_code.text().strip()
            if not code:
                self._status.show_error("Admin secret code is required."); return
            if code != self.ADMIN_SECRET:
                self._status.show_error("Invalid admin secret code."); return

        if uname.lower() in ACCOUNTS:
            self._status.show_error("Username already taken. Try another."); return

        ACCOUNTS[uname.lower()] = {
            "full_name": full_name,
            "email":     email_val,
            "password":  pw,
            "role":      role,
        }

        role_display = "Admin" if role == "admin" else "Customer"
        self._status.show_success(f"{role_display} account '{uname}' created! 🐾")
        print(f"[SignUp] {role_display}: username={uname!r}, email={email_val!r}")

        for field in [self.full_name, self.email, self.username,
                      self.password, self.confirm_password, self.admin_code]:
            field.clear()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        extra = None
        if self._role_toggle.role == "admin":
            extra = QColor(ADMIN_COLOR); extra.setAlpha(18)
        _paint_background(self, p, self.bg, extra)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and not self._drag_pos.isNull():
            self.move(event.globalPos() - self._drag_pos)


# ── Entry ────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = LoginWindow()
    window.show()
    sys.exit(app.exec_())
