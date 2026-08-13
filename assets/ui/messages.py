import sys, os
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QFrame, QScrollArea, QSizePolicy, QFileDialog
)
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtGui import QColor, QFont, QPixmap, QPainter, QPainterPath, QIcon
import styles
from database.database import (
    get_all_users, get_messages, send_message, blob_to_pixmap, image_path_to_blob,
    get_unread_counts_db, mark_messages_as_read_db
)

AMBER = "#F59E0B"
ORANGE = "#F97316"
def _c(k): return styles.c(k)

class _ContactRow(QFrame):
    def __init__(self, c_user, unread_count=0, parent=None):
        super().__init__(parent)
        self.c_user = c_user
        self.unread_count = unread_count
        self.setFixedHeight(76)
        self.setCursor(Qt.PointingHandCursor)
        self._is_active = False
        self._apply_style()

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(14)

        # Avatar
        self.avatar_lbl = QLabel()
        self.avatar_lbl.setFixedSize(50, 50)
        blob = c_user["avatar_data"]
        if blob:
            px = blob_to_pixmap(blob)
            if px and not px.isNull():
                target = QPixmap(50, 50)
                target.fill(Qt.transparent)
                p = QPainter(target); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
                path = QPainterPath(); path.addEllipse(0, 0, 50, 50)
                p.setClipPath(path)
                scaled = px.scaled(50, 50, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                p.drawPixmap((50-scaled.width())//2, (50-scaled.height())//2, scaled)
                p.end()
                self.avatar_lbl.setPixmap(target)
            else: self._set_default_avatar()
        else: self._set_default_avatar()
        lay.addWidget(self.avatar_lbl)

        # Name
        vl = QVBoxLayout(); vl.setContentsMargins(0,0,0,0); vl.setSpacing(2)
        full = f"{c_user['first_name']} {c_user['last_name']}".strip() or c_user["username"]
        self.name_lbl = QLabel(full)
        self.name_lbl.setStyleSheet(f"color:{_c('TEXT_PRIMARY')};font-size:16px;font-weight:700;background:transparent;")
        self.user_lbl = QLabel(f"@{c_user['username']}")
        self.user_lbl.setStyleSheet(f"color:{_c('TEXT_MUTED')};font-size:13px;background:transparent;")
        vl.addWidget(self.name_lbl); vl.addWidget(self.user_lbl); vl.addStretch()
        lay.addLayout(vl, 1)

        if self.unread_count > 0:
            badge = QLabel(str(self.unread_count))
            badge.setFixedSize(22, 22)
            badge.setAlignment(Qt.AlignCenter)
            badge.setStyleSheet(f"background:#EF4444;color:white;border-radius:11px;font-size:12px;font-weight:bold;")
            lay.addWidget(badge, alignment=Qt.AlignVCenter)

    def _set_default_avatar(self):
        self.avatar_lbl.setText("👤"); self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setStyleSheet(f"color:{AMBER};font-size:24px;background:{_c('INPUT_BG')};border-radius:25px;")

    def set_active(self, active):
        self._is_active = active
        self._apply_style()

    def _apply_style(self):
        if self._is_active:
            self.setStyleSheet(f"QFrame{{background:rgba(245,158,11,0.15);border:none;border-radius:12px;outline:none;}}")
        else:
            self.setStyleSheet(f"QFrame{{background:transparent;border:none;border-radius:12px;outline:none;}}" 
                               f"QFrame:hover{{background:rgba(255,255,255,0.05);}}")

class _ChatBubble(QFrame):
    def __init__(self, msg, is_own, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background:transparent;border:none;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0,0,0,0)
        lay.setSpacing(0)
        
        container = QFrame()
        container.setStyleSheet("background:transparent;border:none;")
        c_lay = QVBoxLayout(container)
        c_lay.setContentsMargins(0,0,0,0); c_lay.setSpacing(4)
        
        # message bubble
        lbl = QLabel(msg["content"])
        lbl.setWordWrap(True)
        lbl.setMinimumWidth(300)
        lbl.setMaximumWidth(400)
        bd = "18px"
        bg = f"qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER},stop:1 {ORANGE})" if is_own else _c('INPUT_BG')
        color = "#1A1B25" if is_own else _c('TEXT_PRIMARY')
        border = "border:none;" if is_own else f"border:1px solid {_c('BORDER')};"
        rad = f"border-radius:{bd};border-bottom-right-radius:6px;" if is_own else f"border-radius:{bd};border-bottom-left-radius:6px;"
        
        lbl.setStyleSheet(f"background:{bg};color:{color};font-size:18px;padding:14px 20px;font-weight:600;{border}{rad}")
        c_lay.addWidget(lbl)
        
        # handle image
        try: img_data = msg["image_data"]
        except: img_data = None
        
        if img_data:
            px = blob_to_pixmap(img_data)
            if px and not px.isNull():
                ilbl = QLabel()
                ilbl.setPixmap(px.scaledToWidth(200, Qt.SmoothTransformation))
                ilbl.setStyleSheet(f"background:{_c('INPUT_BG')};border:1px solid {_c('BORDER')};border-radius:8px;padding:4px;")
                c_lay.addWidget(ilbl)
                
        # timestamp
        try:
            dt = datetime.strptime(msg["timestamp"], "%Y-%m-%d %H:%M:%S")
            ts_str = dt.strftime("%I:%M %p")
        except: ts_str = msg["timestamp"]
        ts = QLabel(ts_str)
        ts.setStyleSheet(f"color:{_c('TEXT_MUTED')};font-size:12px;background:transparent;border:none;")
        ts.setAlignment(Qt.AlignRight if is_own else Qt.AlignLeft)
        c_lay.addWidget(ts)
        
        if is_own:
            lay.addStretch(1)
            lay.addWidget(container)
        else:
            lay.addWidget(container)
            lay.addStretch(1)

class MessagesTab(QWidget):
    def __init__(self, user):
        super().__init__()
        self._user = user
        self._cur_contact = None
        self._contact_widgets = {}
        self._unread_counts = {}
        self._last_msg_count = -1

        self._build_ui()
        self._load_contacts()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_chat)
        self._timer.start(2000)

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(16)

        # ── Left pane: Contacts ───────────────────────────────────────
        lp = QFrame(); lp.setFixedWidth(380)
        lp.setStyleSheet(f"QFrame{{background:{_c('CARD_BG')};border:1px solid {_c('BORDER')};border-radius:14px;}}")
        ll = QVBoxLayout(lp); ll.setContentsMargins(16, 16, 16, 16); ll.setSpacing(16)
        
        tl = QLabel("Messages"); tl.setStyleSheet(f"color:{_c('TEXT_PRIMARY')};font-size:24px;font-weight:800;background:transparent;border:none;")
        ll.addWidget(tl)
        
        self.search = QLineEdit(); self.search.setPlaceholderText("Search contacts...")
        self.search.setFixedHeight(48); self.search.textChanged.connect(self._filter_contacts)
        self.search.setStyleSheet(f"QLineEdit{{background:{_c('INPUT_BG')};border:1px solid {_c('BORDER')};border-radius:12px;padding:0 18px;color:{_c('TEXT_PRIMARY')};font-size:15px;outline:none;}}"
                                  f"QLineEdit:focus{{border-color:{AMBER};outline:none;}}")
        ll.addWidget(self.search)
        
        scr_l = QScrollArea(); scr_l.setWidgetResizable(True); scr_l.setFrameShape(QFrame.NoFrame)
        scr_l.setStyleSheet("QScrollArea{background:transparent;}QScrollBar:vertical{width:4px;}")
        w_l = QWidget(); w_l.setStyleSheet("background:transparent;")
        self.contacts_lay = QVBoxLayout(w_l); self.contacts_lay.setContentsMargins(0,0,0,0); self.contacts_lay.setSpacing(4); self.contacts_lay.addStretch()
        scr_l.setWidget(w_l)
        ll.addWidget(scr_l, 1)
        root.addWidget(lp)

        # ── Right pane: Chat ──────────────────────────────────────────
        rp = QFrame()
        rp.setStyleSheet(f"QFrame{{background:{_c('CARD_BG')};border:1px solid {_c('BORDER')};border-radius:14px;}}")
        rl = QVBoxLayout(rp); rl.setContentsMargins(0,0,0,0); rl.setSpacing(0)
        
        # chat header
        self.chat_hdr = QFrame(); self.chat_hdr.setFixedHeight(76)
        self.chat_hdr.setStyleSheet(f"QFrame{{background:transparent;border-bottom:1px solid {_c('BORDER')};}}")
        chl = QHBoxLayout(self.chat_hdr); chl.setContentsMargins(24,0,24,0)
        self.chat_name = QLabel("Select a contact to start messaging")
        self.chat_name.setStyleSheet(f"color:{_c('TEXT_PRIMARY')};font-size:20px;font-weight:700;background:transparent;border:none;")
        chl.addWidget(self.chat_name)
        chl.addStretch()
        rl.addWidget(self.chat_hdr)
        self.chat_hdr.hide()

        # chat body
        self.chat_scr = QScrollArea(); self.chat_scr.setWidgetResizable(True); self.chat_scr.setFrameShape(QFrame.NoFrame)
        self.chat_scr.setStyleSheet("QScrollArea{background:transparent;}QScrollBar:vertical{width:6px;} QScrollBar::handle:vertical{background:rgba(245,158,11,0.3);border-radius:3px;}")
        w_c = QWidget(); w_c.setStyleSheet("background:transparent;")
        self.chat_lay = QVBoxLayout(w_c); self.chat_lay.setContentsMargins(20,20,20,20); self.chat_lay.setSpacing(12); self.chat_lay.addStretch()
        self.chat_scr.setWidget(w_c)
        rl.addWidget(self.chat_scr, 1)

        # empty hint
        self.empty_hint = QLabel("Select a contact to start messaging")
        self.empty_hint.setAlignment(Qt.AlignCenter)
        self.empty_hint.setStyleSheet(f"color:{_c('TEXT_MUTED')};font-size:16px;background:transparent;border:none;")
        rl.addWidget(self.empty_hint, 1)
        self.chat_scr.hide()

        # chat input
        self.chat_ftr = QFrame(); self.chat_ftr.setFixedHeight(85)
        self.chat_ftr.setStyleSheet(f"QFrame{{background:transparent;border-top:1px solid {_c('BORDER')};}}")
        cfl = QHBoxLayout(self.chat_ftr); cfl.setContentsMargins(24,16,24,16); cfl.setSpacing(12)
        
        btn_attach = QPushButton("")
        _ICONS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "icons"))
        btn_attach.setIcon(QIcon(os.path.join(_ICONS_DIR, "attachment.png")))
        btn_attach.setIconSize(QSize(24, 24))
        btn_attach.setFixedSize(48, 48)
        btn_attach.setCursor(Qt.PointingHandCursor)
        btn_attach.setStyleSheet(f"QPushButton{{background:rgba(245,158,11,0.15);border:none;border-radius:24px;}}"
                                 f"QPushButton:hover{{background:rgba(245,158,11,0.25);}}")
        btn_attach.clicked.connect(self._attach_image)
        cfl.addWidget(btn_attach)
        
        self.inp_msg = QLineEdit(); self.inp_msg.setPlaceholderText("Type a message...")
        self.inp_msg.setFixedHeight(48)
        self.inp_msg.setStyleSheet(f"QLineEdit{{background:{_c('INPUT_BG')};border:1px solid {_c('BORDER')};border-radius:24px;padding:0 22px;color:{_c('TEXT_PRIMARY')};font-size:15px;outline:none;}}"
                                   f"QLineEdit:focus{{border-color:{AMBER};outline:none;}}")
        self.inp_msg.returnPressed.connect(self._send)
        cfl.addWidget(self.inp_msg, 1)
        btn_send = QPushButton("Send"); btn_send.setFixedHeight(48); btn_send.setFixedWidth(90)
        btn_send.setCursor(Qt.PointingHandCursor)
        btn_send.setStyleSheet(f"QPushButton{{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {AMBER},stop:1 {ORANGE});color:#1A1B25;border:none;border-radius:24px;font-size:15px;font-weight:800;}}")
        btn_send.clicked.connect(self._send)
        cfl.addWidget(btn_send)
        rl.addWidget(self.chat_ftr)
        self.chat_ftr.hide()

        root.addWidget(rp, 1)

    def _load_contacts(self):
        self._all_users = get_all_users()
        self._all_users = [u for u in self._all_users if u["id"] != self._user["id"]]
        self._unread_counts = get_unread_counts_db(self._user["id"])
        
        # Sort users by last interaction timestamp
        for u in self._all_users:
            msgs = get_messages(self._user["id"], u["id"])
            if msgs:
                # msgs is ordered by timestamp, so the last element is the most recent
                u["_last_interaction"] = msgs[-1]["timestamp"]
            else:
                u["_last_interaction"] = ""
                
        self._all_users.sort(key=lambda x: x["_last_interaction"], reverse=True)
        
        self._render_contacts(self._all_users)

    def _filter_contacts(self, q):
        q = q.lower()
        if not q: self._render_contacts(self._all_users)
        else:
            f = [u for u in self._all_users if q in u["username"].lower() or q in u["first_name"].lower() or q in u["last_name"].lower()]
            self._render_contacts(f)

    def _render_contacts(self, clist):
        while self.contacts_lay.count() > 1:
            it = self.contacts_lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()
        self._contact_widgets.clear()
        
        for cu in clist:
            w = _ContactRow(dict(cu), unread_count=self._unread_counts.get(cu["id"], 0))
            w.mousePressEvent = lambda e, user=cu: self._select_contact(user)
            self.contacts_lay.insertWidget(self.contacts_lay.count()-1, w)
            self._contact_widgets[cu["id"]] = w
            if self._cur_contact and self._cur_contact["id"] == cu["id"]:
                w.set_active(True)

    def _select_contact(self, contact):
        if self._cur_contact:
            if self._cur_contact["id"] in self._contact_widgets:
                self._contact_widgets[self._cur_contact["id"]].set_active(False)
        self._cur_contact = contact
        if contact["id"] in self._contact_widgets:
            self._contact_widgets[contact["id"]].set_active(True)
            
        # Mark as read
        mark_messages_as_read_db(self._user["id"], contact["id"])
        if self._unread_counts.get(contact["id"], 0) > 0:
            self._unread_counts[contact["id"]] = 0
            self._render_contacts(self._all_users)

        self.empty_hint.hide()
        self.chat_hdr.show(); self.chat_scr.show(); self.chat_ftr.show()
        fn = f"{contact['first_name']} {contact['last_name']}".strip()
        self.chat_name.setText(fn if fn else f"@{contact['username']}")
        
        self.inp_msg.clear()
        self.inp_msg.setFocus()
        self._last_msg_count = -1
        self._refresh_chat()

    def _refresh_chat(self):
        if not self._cur_contact: return
        msgs = get_messages(self._user["id"], self._cur_contact["id"])
        if len(msgs) == self._last_msg_count: return
        self._last_msg_count = len(msgs)

        while self.chat_lay.count() > 1:
            it = self.chat_lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        for m in msgs:
            b = _ChatBubble(m, m["sender_id"] == self._user["id"])
            self.chat_lay.insertWidget(self.chat_lay.count()-1, b)

        QTimer.singleShot(50, lambda: self.chat_scr.verticalScrollBar().setValue(self.chat_scr.verticalScrollBar().maximum()))

    def _send(self):
        txt = self.inp_msg.text().strip()
        if not txt or not self._cur_contact: return
        self.inp_msg.clear()
        send_message(self._user["id"], self._cur_contact["id"], txt)
        self._refresh_chat()
        
    def _attach_image(self):
        if not self._cur_contact: return
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if file_path:
            blob = image_path_to_blob(file_path)
            if blob:
                send_message(self._user["id"], self._cur_contact["id"], "📸 Image attachment", image_blob=blob)
                self._refresh_chat()

    def refresh(self):
        self._load_contacts()
        self._refresh_chat()
