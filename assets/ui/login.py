import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QLineEdit, QPushButton, QFrame, QGraphicsOpacityEffect, QMessageBox
)
from PyQt5.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve,
    QPoint, pyqtSignal, QRectF, QSize
)
from PyQt5.QtGui import (
    QColor, QPainter, QBrush, QPen, QLinearGradient,
    QFont, QPainterPath, QPixmap, QIcon
)

from database.database import verify_login, create_user, record_login_event, log_failed_login_db
from database.db_connection import DatabaseManager
from assets.ui.create_account import CreateAccountWindow

AMBER    = "#F59E0B"
AMBER_LT = "#FCD34D"
ORANGE   = "#F97316"
TEXT_DK  = "#1A1B25"
TEXT_MD  = "#4B5563"
TEXT_SF  = "#9CA3AF"
DANGER   = "#EF4444"

BG_IMAGE = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "..", "assets", "images", "H.png"
))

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
    def __init__(self, label: str, password: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedHeight(70)
        self._label    = label
        self._focused  = False
        self._has_text = False
        self._line_v   = 0.0
        self._line_t   = 0.0
        self._lbl_v    = 0.0
        self._lbl_t    = 0.0
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)

        self._input = _InnerEdit(self)
        if password:
            self._input.setEchoMode(QLineEdit.Password)
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: transparent;
                border: none;
                color: {TEXT_DK};
                font-size: 16px;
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

        if self._focused:
            lbl_color = QColor(AMBER)
        elif self._has_text:
            lbl_color = QColor(TEXT_MD)
        else:
            lbl_color = QColor(TEXT_SF)

        p.setPen(lbl_color)
        p.drawText(QRectF(0, lbl_y, w, 20), Qt.AlignLeft | Qt.AlignVCenter, self._label)
        p.end()

    def text(self):           return self._input.text()
    def clear(self):          self._input.clear()
    def setFocus(self):       self._input.setFocus()
    def set_echo(self, show): self._input.setEchoMode(
                                  QLineEdit.Normal if show else QLineEdit.Password)
    def on_return(self, fn):  self._input.returnPressed.connect(fn)
    def on_tab(self, fn):     self._input.returnPressed.connect(fn)


class DotToggle(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(38, 38)
        self.setCursor(Qt.PointingHandCursor)

        # Create a QIcon and add both states
        icon = QIcon()
        icons_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "icons"))
        # Normal state (Unchecked)
        icon.addFile(os.path.join(icons_dir, "non-echo.png"), QSize(24, 24), QIcon.Normal, QIcon.Off)
        # Checked state
        icon.addFile(os.path.join(icons_dir, "echo.png"), QSize(24, 24), QIcon.Normal, QIcon.On)

        self.setIcon(icon)
        self.setIconSize(QSize(24, 24))

        # Transparent background keeps only the icon visible
        self.setStyleSheet("QPushButton { background: transparent; border: none; padding: 0px; }")


class GlassCard(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMaximumWidth(460)
        self.setMinimumWidth(340)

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

        p.setFont(QFont("Segoe UI", 15, QFont.Bold))
        p.setPen(QColor("#E8E9EF"))
        p.drawText(lx + 72, ly, 300, 60, Qt.AlignVCenter | Qt.AlignLeft, "HamsterPetShop")

        p.setFont(QFont("Segoe UI", 27, QFont.Bold))
        p.setPen(QColor("#E8E9EF"))
        p.drawText(32, h - 172, w - 64, 38, Qt.AlignLeft | Qt.AlignVCenter, "HAMSTER")
        p.setPen(QColor(AMBER))
        p.drawText(32, h - 130, w - 64, 38, Qt.AlignLeft | Qt.AlignVCenter, "PETSHOP")
        p.setFont(QFont("Segoe UI", 11))
        p.setPen(QColor("#8A8FA8"))
        p.drawText(32, h - 96, w - 64, 30, Qt.AlignLeft | Qt.AlignVCenter, "Smart. Efficient. Fun.")
        p.end()


class LoginForm(QWidget):
    login_attempted  = pyqtSignal(str, str)
    register_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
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
        outer.setContentsMargins(40, 0, 40, 0)
        outer.addStretch(1)

        self._card = GlassCard()
        card_lay = QVBoxLayout(self._card)
        card_lay.setContentsMargins(44, 40, 44, 40)
        card_lay.setSpacing(0)

        greet = QLabel("Welcome back")
        greet.setStyleSheet(f"color:{TEXT_SF}; font-size:16px; font-weight:500; background:transparent;")
        card_lay.addWidget(greet)
        card_lay.addSpacing(4)

        title = QLabel("Sign in to your account")
        title.setStyleSheet(f"color:{TEXT_DK}; font-size:25px; font-weight:800; background:transparent;")
        card_lay.addWidget(title)
        card_lay.addSpacing(10)

        bar = QFrame()
        bar.setFixedSize(40, 3)
        bar.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {AMBER},stop:1 {ORANGE}); border-radius:2px;"
        )
        card_lay.addWidget(bar)
        card_lay.addSpacing(32)

        self._user = FloatField("Username")
        card_lay.addWidget(self._user)
        card_lay.addSpacing(20)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        pw_row.setContentsMargins(0, 0, 0, 0)
        self._pass = FloatField("Password", password=True)
        self._dot  = DotToggle()
        self._dot.toggled.connect(lambda on: self._pass.set_echo(on))
        pw_row.addWidget(self._pass)
        pw_row.addWidget(self._dot, alignment=Qt.AlignBottom)
        card_lay.addLayout(pw_row)
        card_lay.addSpacing(12)

        self._err = QLabel("")
        self._err.setStyleSheet(
            f"color:{DANGER}; font-size:18px; font-weight:500; background:transparent;"
        )
        self._err.setVisible(False)
        card_lay.addWidget(self._err)
        card_lay.addSpacing(22)

        self.btn_login = QPushButton("Sign In")
        self.btn_login.setFixedHeight(52)
        self.btn_login.setCursor(Qt.PointingHandCursor)
        self.btn_login.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER},stop:1 {ORANGE});
                color: #ffffff; border: none; border-radius: 12px;
                font-size: 20px; font-weight: 800;
            }}
            QPushButton:hover   {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER_LT},stop:1 {AMBER}); }}
            QPushButton:pressed {{ background: {ORANGE}; color: #fff; }}
        """)
        self.btn_login.clicked.connect(self._submit)
        self._pass.on_return(self._submit)
        self._user.on_tab(self._pass.setFocus)
        card_lay.addWidget(self.btn_login)
        card_lay.addSpacing(16)

        self.btn_register = QPushButton("Create Account")
        self.btn_register.setCursor(Qt.PointingHandCursor)
        self.btn_register.setStyleSheet(f"""
            QPushButton {{ background: transparent; color: {AMBER}; border: none; font-size: 15px; font-weight: 700; }}
            QPushButton:hover {{ color: {ORANGE}; text-decoration: underline; }}
        """)
        self.btn_register.clicked.connect(self.register_requested.emit)
        card_lay.addWidget(self.btn_register, 0, Qt.AlignCenter)
        card_lay.addSpacing(20)

        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setStyleSheet("background: rgba(0,0,0,0.07); max-height:1px; border:none;")
        card_lay.addWidget(div)
        card_lay.addSpacing(18)

        hint = QFrame()
        hint.setStyleSheet("QFrame { background: rgba(245,158,11,0.08); border-radius:10px; }")
        hl = QVBoxLayout(hint)
        hl.setContentsMargins(16, 12, 16, 12)
        hl.addWidget(QLabel("Tiny paws, infinite joy. Creating a home for their biggest moments.",
            styleSheet=f"color:{AMBER}; font-size:13px; font-weight:700; background:transparent;"))
        card_lay.addWidget(hint)

        outer.addWidget(self._card)
        outer.addStretch(1)

    def show_error(self, msg):
        self._err.setText(msg)
        self._err.setVisible(True)

    def clear_error(self):
        self._err.setVisible(False)

    def _submit(self):
        self.login_attempted.emit(self._user.text().strip(), self._pass.text())


class LoginWindow(QMainWindow):
    login_success     = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("HamsterPetShop - Login")
        self.setFixedSize(1140, 700)

        central = QWidget()
        self.setCentralWidget(central)
        central.setStyleSheet("background: #0D0E12;")

        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._panel = ImagePanel()
        layout.addWidget(self._panel, 55)

        self._form = LoginForm()
        self._form.login_attempted.connect(self._handle_login)
        self._form.register_requested.connect(self._show_registration)
        layout.addWidget(self._form, 45)

        eff = QGraphicsOpacityEffect(self._form)
        self._form.setGraphicsEffect(eff)
        eff.setOpacity(0.0)
        self._fade = QPropertyAnimation(eff, b"opacity")
        self._fade.setDuration(700)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        QTimer.singleShot(100, self._fade.start)

    def _show_registration(self):
        self._reg_win = CreateAccountWindow()
        self._reg_win.account_created.connect(self._on_account_created)
        self._reg_win.back_to_login.connect(self._on_registration_back)
        self.hide()
        self._reg_win.show()

    def _on_registration_back(self):
        if self._reg_win:
            self._reg_win.close()
        self.show()

    def _on_account_created(self, data):
        try:
            uid = create_user(data, role="customer")
            QMessageBox.information(self, "Success", "Account created successfully. You can now log in.")
            self._on_registration_back()
        except Exception as e:
            if hasattr(self._reg_win, "show_error"):
                self._reg_win.show_error(str(e))

    def _handle_login(self, username, password):
        self._form.clear_error()

        if not username:
            self._form.show_error("Please enter your username.")
            return

        if not password:
            self._form.show_error("Please enter your password.")
            return

        user = verify_login(username, password)

        if user:
            print(f"Login successful: {user['username']} (role={user.get('role','customer')})")

            # Check account status — allow None/missing (e.g. admin seeded via MySQL)
            status = user.get("status")
            if status is not None and status not in ("Active", "active"):
                self._form.show_error("Account is inactive.")
                return

            # Guarantee 'role' key exists (default to 'customer' for safety)
            if "role" not in user or not user["role"]:
                user["role"] = "customer"

            # Record successful login event in login_log table
            try:
                record_login_event(user)
            except Exception as e:
                print(f"Login logging error (non-blocking): {e}")

            self.login_success.emit(user)

        else:
            try:
                log_failed_login_db(username)
            except Exception as e:
                print(f"Failed login logging error (non-blocking): {e}")

            self._form.show_error("⚠  Incorrect username or password.")
            self._form._pass.clear()
            self._form._pass.setFocus()
            self._shake(self._form._card)

    def _shake(self, widget):
        orig = widget.pos()
        anim = QPropertyAnimation(widget, b"pos")
        anim.setDuration(360)
        anim.setKeyValueAt(0.00, orig)
        anim.setKeyValueAt(0.12, QPoint(orig.x() - 13, orig.y()))
        anim.setKeyValueAt(0.28, QPoint(orig.x() + 13, orig.y()))
        anim.setKeyValueAt(0.44, QPoint(orig.x() - 9,  orig.y()))
        anim.setKeyValueAt(0.60, QPoint(orig.x() + 9,  orig.y()))
        anim.setKeyValueAt(0.78, QPoint(orig.x() - 4,  orig.y()))
        anim.setKeyValueAt(1.00, orig)
        anim.setEasingCurve(QEasingCurve.InOutSine)
        anim.start()
        self._shake_anim = anim