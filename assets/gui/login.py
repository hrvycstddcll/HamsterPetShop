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


# ── Helpers ────────────────────────────────────────────────────────────────────
def _tinted_pixmap(path: str, size: int = 20, alpha: int = 90) -> QPixmap:
    """Load a black-on-black PNG and recolour it to semi-transparent white."""
    src = QPixmap(path)
    if src.isNull():
        return src
    src = src.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    # Paint white on top using SourceIn so transparency is preserved
    result = QPixmap(src.size())
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.drawPixmap(0, 0, src)
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    c = QColor(255, 255, 255, alpha)
    painter.fillRect(result.rect(), c)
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

        # Leading icon as pixmap label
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

        # Monkey-patch focus events to trigger repaint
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
                QPushButton {
                    background: transparent;
                    border: none;
                    padding: 0;
                }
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

        # SAFE: set graphics effect once in __init__, never in paintEvent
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
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setFixedHeight(50)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {PRIMARY}, stop:1 {PRIMARY_DARK});
                color: {ON_PRIMARY};
                border: none;
                border-radius: 12px;
                font-size: 13px;
                font-weight: 800;
                letter-spacing: 3px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #ffafc4, stop:1 {PRIMARY});
            }}
            QPushButton:pressed {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {PRIMARY_DARK}, stop:1 #d46a84);
            }}
        """)
        # SAFE: set graphics effect once in __init__
        fx = QGraphicsDropShadowEffect(self)
        fx.setBlurRadius(30)
        fx.setOffset(0, 8)
        c = QColor(PRIMARY)
        c.setAlpha(110)
        fx.setColor(c)
        self.setGraphicsEffect(fx)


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
            if sig is not None:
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


# ── Login Window ────────────────────────────────────────────────────────────────
class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Hamster Pet Shop")
        self.setFixedSize(800, 600)
        self._drag_pos = QPoint()

        self.bg = QPixmap("assets/images/H.png")

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Title bar ──────────────────────────────────────────────────────────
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

        # ── Center card ────────────────────────────────────────────────────────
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
            color: white;
            font-size: 20px;
            font-weight: 800;
            letter-spacing: -0.3px;
            background: transparent;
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
        cl.addSpacing(18)

        login_btn = PrimaryButton("LOGIN")
        login_btn.clicked.connect(self._on_login)
        cl.addWidget(login_btn)
        cl.addSpacing(12)

        center_row.addWidget(card)
        root.addLayout(center_row, 1)

        # ── Footer ─────────────────────────────────────────────────────────────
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
                background: transparent;
                border: none;
                color: {TERTIARY};
                font-size: 13px;
                font-weight: 700;
            }}
            QPushButton:hover {{ color: white; }}
        """)
        fl.addWidget(no_account)
        fl.addSpacing(4)
        fl.addWidget(join_btn)
        root.addWidget(footer)

    @staticmethod
    def _field_label(text):
        lbl = QLabel(text)
        lbl.setStyleSheet(f"""
            color: {ON_SURFACE_V};
            font-size: 9.5px;
            font-weight: 700;
            letter-spacing: 3px;
            background: transparent;
        """)
        return lbl

    def _on_login(self):
        u = self.username.text()
        p = self.password.text()
        print(f"[Login] username={u!r}  password={'*' * len(p)}")

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        clip = QPainterPath()
        clip.addRoundedRect(0, 0, self.width(), self.height(), 12, 12)
        p.setClipPath(clip)

        if not self.bg.isNull():
            scaled = self.bg.scaled(
                self.size(),
                Qt.KeepAspectRatioByExpanding,
                Qt.SmoothTransformation
            )
            x = (self.width()  - scaled.width())  // 2
            y = (self.height() - scaled.height()) // 2
            p.drawPixmap(x, y, scaled)
        else:
            grad = QLinearGradient(0, 0, self.width(), self.height())
            grad.setColorAt(0,   QColor("#0c0c1f"))
            grad.setColorAt(0.5, QColor("#12103a"))
            grad.setColorAt(1,   QColor("#0c0c1f"))
            p.fillPath(clip, grad)

        # Dark overlay
        p.fillPath(clip, QColor(0, 0, 0, 50))

        # Ambient glow – bottom-left pink
        glow1 = QPainterPath()
        glow1.addEllipse(-160, self.height() - 200, 400, 400)
        c1 = QColor(PRIMARY)
        c1.setAlpha(28)
        p.fillPath(glow1, c1)

        # Ambient glow – top-right teal
        glow2 = QPainterPath()
        glow2.addEllipse(self.width() - 240, -160, 400, 400)
        c2 = QColor(TERTIARY)
        c2.setAlpha(22)
        p.fillPath(glow2, c2)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and not self._drag_pos.isNull():
            self.move(event.globalPos() - self._drag_pos)


# ── Entry ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = LoginWindow()
    window.show()
    sys.exit(app.exec_())