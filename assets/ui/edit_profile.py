import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QSpinBox, QDateEdit, QWidget, QScrollArea, QGraphicsOpacityEffect
)
from PyQt5.QtCore import Qt, QDate, QPropertyAnimation, QEasingCurve, QPoint
from PyQt5.QtGui import QColor

import styles
from database.database import update_user, blob_to_pixmap, image_pixmap_to_blob, get_connection
from assets.ui.create_account import FloatField, AvatarPicker, _StrengthBar, DotToggle

AMBER  = "#F59E0B"
ORANGE = "#F97316"
TEXT_DK  = "#1A1B25"
TEXT_MD  = "#4B5563"
TEXT_SF  = "#9CA3AF"
DANGER   = "#EF4444"

def _c(k): return styles.c(k)


class EditProfileDialog(QDialog):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)
        self.setFixedWidth(700)
        self.setMinimumHeight(650)
        self._user_data = user  # This is a dict from MySQL query

        bg = _c("CARD_BG")
        bd = _c("BORDER")
        # self.setStyleSheet is no longer needed on the QDialog itself

        self._build_ui()
        self._populate_data()

    def _build_ui(self):
        # Root translucent layout
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        # Solid container frame
        self._container = QFrame()
        self._container.setObjectName("ProfileContainer")
        bg = _c("CARD_BG")
        bd = _c("BORDER")
        self._container.setStyleSheet(f"QFrame#ProfileContainer {{ background: {bg}; border: 2px solid {bd}; border-radius: 18px; }}")
        root_lay.addWidget(self._container)

        r = QVBoxLayout(self._container)
        r.setContentsMargins(40, 36, 40, 36)
        r.setSpacing(0)

        # Header
        hdr = QHBoxLayout()
        title = QLabel(f"Edit Profile: @{self._user_data['username']}")
        # Keep title border but make it clean (bottom border only)
        title.setStyleSheet(f"font-size:22px; font-weight:800; color:{_c('TEXT_PRIMARY')}; background:transparent; border:none; border-bottom: 2px solid {_c('BORDER')}; padding-bottom: 8px;")
        hdr.addWidget(title, 1)

        btn_close = QPushButton("✕")
        btn_close.setFixedSize(32, 32)
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.setStyleSheet(f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};border:none;border-radius:16px;font-size:16px;font-weight:bold;}}"
                                f"QPushButton:hover{{background:rgba(239,68,68,0.12);color:#EF4444;}}")
        btn_close.clicked.connect(self.reject)
        hdr.addWidget(btn_close)
        r.addLayout(hdr)
        r.addSpacing(24)

        # Scroll area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollBar:vertical { width: 5px; background: transparent; }"
            "QScrollBar::handle:vertical { background: rgba(245,158,11,0.35); border-radius: 2px; }"
            "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        )

        w = QWidget(); w.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(w); lay.setContentsMargins(0,0,10,0); lay.setSpacing(0)

        # Avatar
        ar = QHBoxLayout(); ar.setSpacing(16)
        self._avatar = AvatarPicker()
        al = QVBoxLayout(); al.setSpacing(2)
        al.addWidget(QLabel("Profile photo", styleSheet=f"color:{_c('TEXT_PRIMARY')}; font-size:14px; font-weight:700; background:transparent; border:none;"))
        al.addWidget(QLabel("Click to upload", styleSheet=f"color:{_c('TEXT_MUTED')}; font-size:12px; background:transparent; border:none;"))
        al.addStretch()
        ar.addWidget(self._avatar)
        ar.addLayout(al, 1)
        lay.addLayout(ar)
        lay.addSpacing(24)

        # Personal Info
        lay.addWidget(self._section_lbl("PERSONAL INFORMATION"))
        
        # Username & Email Row
        ue_row = QHBoxLayout(); ue_row.setSpacing(16)
        self._username = FloatField("Username", read_only=True, theme_aware=True)
        self._email = FloatField("Email address", read_only=True, theme_aware=True)
        ue_row.addWidget(self._username)
        ue_row.addWidget(self._email)
        lay.addLayout(ue_row)
        lay.addSpacing(4)

        self._location = FloatField("Location", theme_aware=True)
        lay.addWidget(self._location)
        lay.addSpacing(16)

        name_row = QHBoxLayout(); name_row.setSpacing(16)
        self._first_name = FloatField("First name", theme_aware=True)
        self._last_name  = FloatField("Last name", theme_aware=True)
        name_row.addWidget(self._first_name)
        name_row.addWidget(self._last_name)
        lay.addLayout(name_row)
        lay.addSpacing(4)

        dob_row = QHBoxLayout(); dob_row.setSpacing(16)
        self._age = self._build_age()
        self._birthday = self._build_birthday()
        dob_row.addWidget(self._age)
        dob_row.addWidget(self._birthday)
        lay.addLayout(dob_row)
        lay.addSpacing(24)
        
        de = self._birthday.findChild(QDateEdit)
        de.dateChanged.connect(self._calculate_age)

        # Security
        lay.addWidget(self._section_lbl("CHANGE PASSWORD (OPTIONAL)"))
        self._password = FloatField("New password", password=True, theme_aware=True)
        self._confirm_pw = FloatField("Confirm new password", password=True, theme_aware=True)
        lay.addWidget(self._password)
        lay.addSpacing(4)
        lay.addWidget(self._confirm_pw)

        lay.addStretch(1)
        scroll.setWidget(w)
        r.addWidget(scroll, 1)

        self._err = QLabel("")
        self._err.setStyleSheet(f"color:{DANGER}; font-size:13px; font-weight:600; background:transparent;")
        self._err.hide()
        r.addWidget(self._err)
        r.addSpacing(16)

        # Buttons
        btns = QHBoxLayout(); btns.setSpacing(10)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setFixedHeight(44)
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.setStyleSheet(
            f"QPushButton{{background:transparent;color:{_c('TEXT_MUTED')};border:1.5px solid {_c('BORDER')};border-radius:10px;font-size:14px;font-weight:600;}}"
            f"QPushButton:hover{{border-color:{AMBER};color:{AMBER};}}"
        )
        btn_cancel.clicked.connect(self.reject)
        btns.addWidget(btn_cancel)

        btn_save = QPushButton("Save Changes")
        btn_save.setFixedHeight(44)
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.setStyleSheet(
            f"QPushButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER},stop:1 {ORANGE});color:#111;border:none;border-radius:10px;font-size:14px;font-weight:800;}}"
            f"QPushButton:hover{{background:{AMBER};}}"
            f"QPushButton:pressed{{background:{ORANGE};color:white;}}"
        )
        btn_save.clicked.connect(self._save)
        btns.addWidget(btn_save)
        r.addLayout(btns)
        
    def _calculate_age(self, dob):
        today = QDate.currentDate()
        age = today.year() - dob.year()
        if today.month() < dob.month() or (today.month() == dob.month() and today.day() < dob.day()):
            age -= 1
        sp = self._age.findChild(QSpinBox)
        sp.setValue(max(0, age))

    def _section_lbl(self, text):
        l = QLabel(text)
        l.setStyleSheet(f"color:{AMBER}; font-size:11px; font-weight:700; letter-spacing:1.5px; background:transparent; border:none; margin-bottom:8px;")
        return l

    def _build_age(self):
        w = QWidget(); w.setFixedHeight(70); w.setStyleSheet("background:transparent;")
        vl = QVBoxLayout(w); vl.setContentsMargins(0,0,0,0); vl.setSpacing(0)
        lbl = QLabel("Age"); lbl.setStyleSheet(f"color:{AMBER};font-size:11px;font-weight:700;background:transparent;border:none;")
        sp = QSpinBox(); sp.setRange(0, 150)
        sp.setReadOnly(True)
        sp.setButtonSymbols(QSpinBox.NoButtons)
        sp.setStyleSheet(f"""
            QSpinBox {{background:transparent;border:none;border-bottom:1px solid {_c('BORDER')};color:{_c('TEXT_PRIMARY')};font-size:15px;padding:4px 0px;}}
            QSpinBox:focus {{border-bottom:2px solid {AMBER};}} QSpinBox::up-button, QSpinBox::down-button {{width:0;height:0;border:none;}}
        """)
        vl.addWidget(lbl); vl.addWidget(sp); vl.addStretch()
        return w

    def _build_birthday(self):
        w = QWidget(); w.setFixedHeight(70); w.setStyleSheet("background:transparent;")
        vl = QVBoxLayout(w); vl.setContentsMargins(0,0,0,0); vl.setSpacing(0)
        lbl = QLabel("Birthday"); lbl.setStyleSheet(f"color:{AMBER};font-size:11px;font-weight:700;background:transparent;border:none;")
        de = QDateEdit(); de.setCalendarPopup(True); de.setDisplayFormat("MM/dd/yyyy")
        de.setStyleSheet(f"""
            QDateEdit {{background:transparent;border:none;border-bottom:1px solid {_c('BORDER')};color:{_c('TEXT_PRIMARY')};font-size:15px;padding:4px 0px;}}
            QDateEdit:focus {{border-bottom:2px solid {AMBER};}} QDateEdit::drop-down {{width:0;height:0;border:none;}}
        """)
        de.calendarWidget().setStyleSheet(styles.calendar_style())
        vl.addWidget(lbl); vl.addWidget(de); vl.addStretch()
        return w

    def _populate_data(self):
        u = self._user_data
        idx_fn = "first_name"; idx_ln = "last_name"; idx_em = "email"
        idx_ag = "age"; idx_bd = "birthday"; idx_lc = "location"

        try:
            if "username" in u:
                self._username._input.setText(u["username"])
            self._first_name._input.setText(u[idx_fn])
            self._last_name._input.setText(u[idx_ln])
            self._email._input.setText(u[idx_em])
            self._location._input.setText(u[idx_lc])
            
            # extract values
            sp = self._age.findChild(QSpinBox)
            if u[idx_ag]: sp.setValue(int(u[idx_ag]))
            de = self._birthday.findChild(QDateEdit)
            if u[idx_bd]: de.setDate(QDate.fromString(u[idx_bd], "MM/dd/yyyy"))
            
            if u["avatar_data"]:
                px = blob_to_pixmap(u["avatar_data"])
                self._avatar._pixmap = px
                self._avatar.update()
        except:
            pass

    def _save(self):
        fn = self._first_name.text().strip()
        ln = self._last_name.text().strip()
        em = self._email.text().strip()
        pw = self._password.text()
        cpw = self._confirm_pw.text()

        if not fn or not ln:
            self._err.setText("⚠  First name and last name are required."); self._err.show(); return
            
        if pw and pw != cpw:
            self._err.setText("⚠  Passwords do not match."); self._err.show(); return
        
        self._err.hide()
        data = {
            "first_name": fn,
            "last_name": ln,
            "email": em,
            "birthday": self._birthday.findChild(QDateEdit).date().toString("MM/dd/yyyy"),
            "location": self._location.text().strip(),
            "avatar": self._avatar.pixmap(),
            "password": pw if pw else None
        }

        try:
            update_user(self._user_data["id"], data)
            self.accept()
        except Exception as e:
            self._err.setText("⚠  Error saving profile."); self._err.show()
