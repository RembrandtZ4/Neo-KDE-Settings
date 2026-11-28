#!/usr/bin/env python3
# Neo Settings – Einstellungen im Stil von Windows 11 für KDE Plasma
# Copyright (C) 2026 RembrandtZ4 – GPL-3.0-or-later

import configparser
import json
import os
import platform
import pwd
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QLocale, QObject, QProcess, QRectF, QSettings, QSize, QStorageInfo, QStandardPaths, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import (QBrush, QColor, QDesktopServices, QFont, QGuiApplication, QIcon, QImageReader, QPainter,
                           QPainterPath, QPalette, QPixmap)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QSlider,
                               QStackedWidget, QToolButton, QVBoxLayout, QWidget)

APP_ID = "neosettings"
VERSION = "1.2.1"
GERMAN = QLocale.system().language() == QLocale.German or os.environ.get("LANG", "").startswith("de")


def L(de, en):
    """Deutsch oder Englisch – je nach Systemsprache."""
    return de if GERMAN else en


APP_NAME = "Neo Settings"
WINDOW_TITLE = L("Einstellungen", "Settings")


# ── Hilfsfunktionen ───────────────────────────────────────────────────────────

def which(*names):
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def run(cmd, timeout=10, input=None):
    """Befehl ausführen → (Rückgabecode, Ausgabe, Fehler). Fehlt das Programm: 127."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=input)
        return r.returncode, r.stdout, r.stderr
    except FileNotFoundError:
        return 127, "", f"{cmd[0]}: not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def run_detached(cmd):
    try:
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except FileNotFoundError:
        return False


def theme_icon(*names):
    for n in names:
        for part in (n or "").split("|"):
            if part:
                ic = QIcon.fromTheme(part)
                if not ic.isNull():
                    return ic
    return QIcon()


def human_size(n):
    loc = QLocale(QLocale.German) if GERMAN else QLocale(QLocale.English)
    return loc.formattedDataSize(int(n), 1, QLocale.DataSizeTraditionalFormat)


def read_ini(path):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    try:
        cp.read(os.path.expanduser(path), encoding="utf-8")
    except (configparser.Error, OSError):
        pass
    return cp


def ini_get(path, group, key, default=""):
    cp = read_ini(path)
    try:
        return cp.get(group, key)
    except (configparser.Error, KeyError):
        return default


def nm_split(line):
    """nmcli -t trennt mit ':' und maskiert ':' als '\\:'."""
    out, cur, esc = [], "", False
    for ch in line:
        if esc:
            cur += ch
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


class Runner(QThread):
    """Langsame Befehle im Hintergrund, damit die Oberfläche nicht hängt."""
    done = Signal(int, str, str)

    def __init__(self, cmd, parent=None, timeout=120):
        super().__init__(parent)
        self.cmd, self.timeout = cmd, timeout

    def run(self):
        self.done.emit(*run(self.cmd, self.timeout))


_jobs = []


def background(cmd, callback, timeout=120):
    job = Runner(cmd, timeout=timeout)
    job.done.connect(callback)
    job.finished.connect(lambda: _jobs.remove(job) if job in _jobs else None)
    _jobs.append(job)
    job.start()
    return job


# ── KDE-Module (KCMs) ─────────────────────────────────────────────────────────

KCMSHELL = which("kcmshell6", "kcmshell5")


def installed_kcms():
    """Alle installierten KDE-Einstellungsmodule: id → (Name, Beschreibung, Symbol, Stichwörter)."""
    found = {}
    dirs = [Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)) / "applications"]
    dirs += [Path(d) / "applications" for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if d]
    lang = "de" if GERMAN else None
    for d in dirs:
        if not d.is_dir():
            continue
        for f in d.glob("kcm_*.desktop"):
            kid = f.stem
            if kid in found:
                continue
            cp = read_ini(str(f))
            if not cp.has_section("Desktop Entry"):
                continue
            e = cp["Desktop Entry"]

            def loc(key):
                return (e.get(f"{key}[{lang}]") if lang else None) or e.get(key, "")
            found[kid] = (loc("Name") or kid, loc("Comment") or loc("GenericName"), e.get("Icon", "preferences-system"),
                          (loc("X-KDE-Keywords") or loc("Keywords")).replace(";", ","))
    if KCMSHELL:
        code, out, _ = run([KCMSHELL, "--list"], timeout=15)
        if code == 0:
            for line in out.splitlines():
                m = re.match(r"^(\S+)\s+-\s+(.*)$", line.strip())
                if m and m.group(1) not in found and not m.group(1).endswith(":"):
                    found[m.group(1)] = (m.group(2) or m.group(1), "", "preferences-system", "")
    return found


def open_kcm(kid):
    if KCMSHELL and run_detached([KCMSHELL, kid]):
        return True
    return run_detached(["systemsettings", kid])


# Windows-11-Kategorien. Jeder Eintrag: (mögliche Modul-IDs, deutscher Titel, englischer Titel, Symbol)
CATALOG = {
    "system": [
        (["kcm_kscreen"], "Bildschirm (erweitert)", "Display (advanced)", "video-display"),
        (["kcm_nightlight", "kcm_nightcolor"], "Nachtlicht", "Night light", "redshift-status-on|weather-clear-night"),
        (["kcm_pulseaudio"], "Sound (erweitert)", "Sound (advanced)", "audio-volume-high"),
        (["kcm_soundtheme"], "Systemklänge", "System sounds", "preferences-desktop-sound"),
        (["kcm_notifications"], "Benachrichtigungen", "Notifications", "preferences-desktop-notification"),
        (["kcm_powerdevilprofilesconfig"], "Energie und Standby", "Power & sleep", "preferences-system-power-management"),
        (["kcm_energyinfo"], "Energieverbrauch", "Energy information", "battery"),
        (["kcm_kwin_virtualdesktops"], "Virtuelle Desktops", "Virtual desktops", "preferences-desktop-virtual"),
        (["kcm_kwintabbox"], "Fensterwechsel (Alt+Tab)", "Task switcher (Alt+Tab)", "preferences-system-tabbox"),
        (["kcm_kwinoptions"], "Fensterverhalten", "Window behavior", "preferences-system-windows-actions"),
        (["kcm_kwinrules"], "Fensterregeln", "Window rules", "preferences-system-windows-actions"),
        (["kcm_kwinscreenedges"], "Bildschirmränder", "Screen edges", "preferences-desktop-screenedges|preferences-desktop"),
        (["kcm_kwin_effects"], "Desktop-Effekte", "Desktop effects", "preferences-desktop-effects"),
        (["kcm_kwincompositing"], "Compositor", "Compositor", "preferences-desktop-effects"),
        (["kcm_workspace"], "Allgemeines Verhalten", "General behavior", "preferences-desktop"),
        (["kcm_smserver"], "Sitzung, Start und Herunterfahren", "Session, startup & shutdown", "system-log-out"),
        (["kcm_kded"], "Hintergrunddienste", "Background services", "preferences-system-session-services"),
        (["kcm_about-distro"], "Info (KDE)", "About (KDE)", "help-about"),
    ],
    "devices": [
        (["kcm_bluetooth"], "Bluetooth (erweitert)", "Bluetooth (advanced)", "preferences-system-bluetooth"),
        (["kcm_mouse"], "Maus", "Mouse", "input-mouse"),
        (["kcm_touchpad"], "Touchpad", "Touchpad", "input-touchpad"),
        (["kcm_keyboard"], "Tastatur", "Keyboard", "input-keyboard"),
        (["kcm_keys"], "Tastenkürzel", "Shortcuts", "preferences-desktop-keyboard-shortcut"),
        (["kcm_printer_manager"], "Drucker", "Printers", "printer"),
        (["kcm_gamecontroller"], "Gamecontroller", "Game controllers", "input-gaming"),
        (["kcm_tablet", "kcm_wacomtablet"], "Grafiktablett", "Drawing tablet", "input-tablet"),
        (["kcm_touchscreen"], "Touchscreen", "Touchscreen", "input-touchscreen"),
        (["kcm_kwintouchscreen"], "Touchscreen-Gesten", "Touchscreen gestures", "input-touchscreen"),
        (["kcm_device_automounter"], "Wechselmedien", "Removable storage", "drive-removable-media"),
        (["kcm_solid_actions"], "Geräteaktionen", "Device actions", "device-notifier"),
        (["kcm_kdeconnect"], "KDE Connect (Smartphone)", "KDE Connect (phone)", "kdeconnect|smartphone"),
        (["kcm_virtualkeyboard"], "Bildschirmtastatur", "Virtual keyboard", "input-keyboard-virtual"),
        (["kcm_kgamma"], "Monitor-Gamma", "Monitor gamma", "preferences-desktop-display-color"),
        (["kcm_colord", "kcm_colordkcm"], "Farbprofile", "Color profiles", "preferences-desktop-display-color"),
    ],
    "network": [
        (["kcm_networkmanagement"], "Verbindungen (erweitert)", "Connections (advanced)", "preferences-system-network"),
        (["kcm_proxy"], "Proxy", "Proxy", "preferences-system-network-proxy"),
        (["kcm_firewall"], "Firewall", "Firewall", "security-high"),
        (["kcm_netpref"], "Verbindungseinstellungen", "Connection preferences", "preferences-web-browser-cache"),
        (["kcm_smb"], "Windows-Freigaben", "Windows shares", "network-workgroup"),
        (["kcm_webshortcuts"], "Web-Suchkürzel", "Web search keywords", "preferences-web-browser-shortcuts"),
    ],
    "personalization": [
        (["kcm_wallpaper"], "Hintergrund (erweitert)", "Wallpaper (advanced)", "preferences-desktop-wallpaper"),
        (["kcm_lookandfeel"], "Globales Design", "Global theme", "preferences-desktop-theme-global"),
        (["kcm_colors"], "Farben", "Colors", "preferences-desktop-color"),
        (["kcm_desktoptheme"], "Plasma-Stil", "Plasma style", "preferences-desktop-plasma-theme"),
        (["kcm_style"], "Anwendungsstil", "Application style", "preferences-desktop-theme-applications"),
        (["kcm_kwindecoration"], "Fensterdekoration", "Window decorations", "preferences-desktop-theme-windowdecorations"),
        (["kcm_icons"], "Symbole", "Icons", "preferences-desktop-icons"),
        (["kcm_cursortheme"], "Mauszeiger", "Cursors", "preferences-cursors"),
        (["kcm_fonts"], "Schriftarten", "Fonts", "preferences-desktop-font"),
        (["kcm_fontinst"], "Schriftverwaltung", "Font management", "preferences-desktop-font-installer"),
        (["kcm_screenlocker"], "Sperrbildschirm", "Lock screen", "preferences-desktop-user-password|system-lock-screen"),
        (["kcm_splashscreen"], "Startbildschirm", "Splash screen", "preferences-desktop-splash-screen"),
        (["kcm_plasmalogin", "kcm_sddm"], "Anmeldebildschirm", "Login screen", "preferences-system-login"),
        (["kcm_landingpage"], "Schnelleinstellungen", "Quick settings", "preferences-desktop"),
    ],
    "apps": [
        (["kcm_componentchooser"], "Standard-Apps", "Default apps", "preferences-desktop-default-applications"),
        (["kcm_filetypes"], "Dateizuordnungen", "File associations", "preferences-desktop-filetype-association"),
        (["kcm_autostart"], "Autostart", "Startup apps", "system-run"),
        (["kcm_flatpak"], "Flatpak-Berechtigungen", "Flatpak permissions", "flatpak-discover|package-x-generic"),
        (["kcm_app-permissions"], "App-Berechtigungen", "App permissions", "preferences-desktop-user"),
        (["kcm_trash"], "Papierkorb", "Trash", "user-trash"),
        (["kcm_plasmasearch", "kcm_krunnersettings"], "Suche (KRunner)", "Search (KRunner)", "preferences-desktop-search|search"),
        (["kcm_qtquicksettings"], "Qt-Quick-Einstellungen", "Qt Quick settings", "qt"),
    ],
    "accounts": [
        (["kcm_users"], "Benutzerkonten", "User accounts", "system-users|user-identity"),
        (["kcm_kaccounts"], "Onlinekonten", "Online accounts", "applications-internet|preferences-online-accounts"),
        (["kcm_kwallet5", "kcm_kwallet"], "Passwortspeicher (KWallet)", "Password storage (KWallet)", "kwalletmanager|wallet-open"),
    ],
    "time": [
        (["kcm_clock"], "Datum und Uhrzeit", "Date & time", "preferences-system-time"),
        (["kcm_regionandlang"], "Region und Sprache", "Region & language", "preferences-desktop-locale"),
        (["kcm_spellchecking"], "Rechtschreibung", "Spell check", "tools-check-spelling"),
        (["kcm_fcitx5", "kcm_imchooser"], "Eingabemethoden", "Input methods", "fcitx|input-keyboard"),
    ],
    "gaming": [
        (["kcm_gamecontroller"], "Gamecontroller", "Game controllers", "input-gaming"),
    ],
    "accessibility": [
        (["kcm_access"], "Barrierefreiheit", "Accessibility", "preferences-desktop-accessibility"),
        (["kcm_virtualkeyboard"], "Bildschirmtastatur", "Virtual keyboard", "input-keyboard-virtual"),
        (["kcm_kwin_effects"], "Zoom und visuelle Hilfen", "Zoom & visual aids", "zoom-in"),
    ],
    "privacy": [
        (["kcm_screenlocker"], "Bildschirmsperre", "Screen locking", "system-lock-screen"),
        (["kcm_recentFiles", "kcm_activities"], "Verlauf und Aktivitäten", "History & activities", "document-open-recent"),
        (["kcm_baloofile"], "Dateisuche (Indizierung)", "File search (indexing)", "baloo|edit-find"),
        (["kcm_firewall"], "Firewall", "Firewall", "security-high"),
        (["kcm_feedback"], "Rückmeldung an KDE", "Feedback to KDE", "preferences-desktop-feedback|help-feedback"),
        (["kcm_kwallet5", "kcm_kwallet"], "Passwortspeicher (KWallet)", "Password storage (KWallet)", "kwalletmanager"),
        (["kcm_flatpak"], "Flatpak-Berechtigungen", "Flatpak permissions", "flatpak-discover"),
    ],
}

CATEGORIES = [
    ("home", L("Startseite", "Home"), "go-home|user-home", ""),
    ("system", "System", "computer", L("Bildschirm, Sound, Speicher, Info", "Display, sound, storage, about")),
    ("devices", L("Bluetooth und Geräte", "Bluetooth & devices"), "preferences-system-bluetooth|bluetooth",
     L("Bluetooth, Maus, Tastatur, Drucker", "Bluetooth, mouse, keyboard, printers")),
    ("network", L("Netzwerk und Internet", "Network & internet"), "preferences-system-network|network-wired",
     L("WLAN, Ethernet, VPN, Proxy", "Wi-Fi, Ethernet, VPN, proxy")),
    ("personalization", L("Personalisierung", "Personalization"), "preferences-desktop-theme|preferences-desktop-color",
     L("Hintergrund, Farben, Designs", "Background, colors, themes")),
    ("apps", "Apps", "preferences-desktop-default-applications|applications-other",
     L("Standard-Apps, Autostart, Dateizuordnungen", "Default apps, startup, file types")),
    ("accounts", L("Konten", "Accounts"), "system-users|user-identity", L("Benutzer, Onlinekonten", "Users, online accounts")),
    ("time", L("Zeit und Sprache", "Time & language"), "preferences-system-time|preferences-desktop-locale",
     L("Datum, Uhrzeit, Region, Sprache", "Date, time, region, language")),
    ("gaming", "Gaming", "input-gaming|applications-games", L("Controller, Grafikkarte", "Controllers, graphics card")),
    ("accessibility", L("Barrierefreiheit", "Accessibility"), "preferences-desktop-accessibility",
     L("Sehen, Hören, Bedienung", "Vision, hearing, interaction")),
    ("privacy", L("Datenschutz und Sicherheit", "Privacy & security"), "security-high|preferences-system-privacy",
     L("Sperre, Verlauf, Firewall", "Lock, history, firewall")),
    ("update", "Updates", "system-software-update|update-none", L("Systemaktualisierungen", "System updates")),
    ("all", L("Alle Einstellungen", "All settings"), "preferences-system|configure",
     L("Jedes installierte Einstellungsmodul", "Every installed settings module")),
]

# ── Aussehen ──────────────────────────────────────────────────────────────────

DARK = dict(window="#202020", nav="#202020", card="#2b2b2b", cardHover="#323232", border="#1d1d1d", line="#3a3a3a",
            text="#ffffff", textDim="#c5c5c5", textOff="#7a7a7a", field="#2d2d2d", fieldBorder="#3d3d3d",
            hover="rgba(255,255,255,0.06)", hover2="rgba(255,255,255,0.09)", menu="#2c2c2c", scroll="#5a5a5a",
            button="#2d2d2d", buttonHover="#353535", trough="#454545")
LIGHT = dict(window="#f3f3f3", nav="#f3f3f3", card="#fbfbfb", cardHover="#f6f6f6", border="#e5e5e5", line="#e0e0e0",
             text="#1b1b1b", textDim="#5d5d5d", textOff="#a0a0a0", field="#ffffff", fieldBorder="#d6d6d6",
             hover="rgba(0,0,0,0.04)", hover2="rgba(0,0,0,0.07)", menu="#f9f9f9", scroll="#a8a8a8",
             button="#fefefe", buttonHover="#f5f5f5", trough="#cfcfcf")

STYLE = """
QMainWindow, QWidget#central, QDialog { background: %(window)s; }
QWidget { color: %(text)s; font-size: 10pt; }
QWidget#nav { background: %(nav)s; }
QScrollArea, QWidget#pagebody { background: transparent; border: none; }
QLabel#h1 { font-size: 20pt; font-weight: 600; padding: 2px 0 10px 0; }
QLabel#h2 { font-size: 11pt; font-weight: 600; padding: 14px 0 4px 2px; }
QLabel#dim, QLabel#sub { color: %(textDim)s; }
QLabel#sub { font-size: 9pt; }
QLabel#big { font-size: 15pt; font-weight: 600; }
QFrame#card { background: %(card)s; border: 1px solid %(border)s; border-radius: 6px; }
QFrame#card[clickable="true"]:hover { background: %(cardHover)s; }
QFrame#sep { background: %(line)s; min-height: 1px; max-height: 1px; border: none; }
QWidget#exphead { border-radius: 6px; }
QWidget#exphead:hover { background: %(cardHover)s; }
QTimeEdit { background: %(button)s; border: 1px solid %(fieldBorder)s; border-radius: 5px; padding: 4px 8px; }
QFrame#hero { background: %(card)s; border: 1px solid %(border)s; border-radius: 8px; }
QToolButton#navitem { background: transparent; border: none; border-radius: 5px; padding: 7px 10px; text-align: left; }
QToolButton#navitem:hover { background: %(hover)s; }
QToolButton#navitem:checked { background: %(hover2)s; font-weight: 600; }
QLineEdit { background: %(field)s; border: 1px solid %(fieldBorder)s; border-bottom: 1px solid %(textOff)s; border-radius: 5px;
    padding: 6px 10px; selection-background-color: %(accentStrong)s; }
QLineEdit:focus { border-bottom: 2px solid %(accent)s; }
QPushButton { background: %(button)s; border: 1px solid %(fieldBorder)s; border-radius: 5px; padding: 6px 16px; }
QPushButton:hover { background: %(buttonHover)s; }
QPushButton:disabled { color: %(textOff)s; }
QPushButton#accent { background: %(accent)s; color: %(onAccent)s; border: 1px solid %(accent)s; font-weight: 600; }
QPushButton#accent:hover { background: %(accentHover)s; }
QComboBox { background: %(button)s; border: 1px solid %(fieldBorder)s; border-radius: 5px; padding: 5px 10px; min-width: 180px; }
QComboBox:hover { background: %(buttonHover)s; }
QComboBox QAbstractItemView { background: %(menu)s; border: 1px solid %(fieldBorder)s; outline: 0; selection-background-color: %(hover2)s; selection-color: %(text)s; }
QSlider::groove:horizontal { height: 4px; background: %(trough)s; border-radius: 2px; }
QSlider::sub-page:horizontal { background: %(accent)s; border-radius: 2px; }
QSlider::handle:horizontal { background: %(accent)s; border: 5px solid %(card)s; width: 10px; height: 10px; margin: -8px 0; border-radius: 10px; }
QCheckBox::indicator { width: 40px; height: 20px; }
QProgressBar { background: %(trough)s; border: none; border-radius: 3px; max-height: 6px; text-align: center; }
QProgressBar::chunk { background: %(accent)s; border-radius: 3px; }
QListWidget { background: transparent; border: none; outline: 0; }
QListWidget::item { border-radius: 6px; padding: 4px; }
QListWidget::item:hover { background: %(hover)s; }
QListWidget::item:selected { background: %(hover2)s; border: 2px solid %(accent)s; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: %(scroll)s; border-radius: 3px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QMenu { background: %(menu)s; border: 1px solid %(fieldBorder)s; border-radius: 8px; padding: 4px; }
QMenu::item { padding: 6px 24px 6px 10px; border-radius: 4px; }
QMenu::item:selected { background: %(hover2)s; }
QToolTip { background: %(menu)s; color: %(text)s; border: 1px solid %(fieldBorder)s; padding: 4px; }
"""


def kde_accent():
    """Akzentfarbe wie im System: AccentColor > DecorationFocus > Silber."""
    raw = ini_get("~/.config/kdeglobals", "General", "AccentColor") or ini_get("~/.config/kdeglobals", "Colors:View", "DecorationFocus")
    try:
        parts = [int(x) for x in raw.split(",")[:3]]
        return QColor(*parts)
    except ValueError:
        return QColor("#c8c8c8")


class Toggle(QCheckBox):
    """Ein-/Aus-Schalter wie in Windows 11."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(24)

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(44 + (fm.horizontalAdvance(self.text()) + 10 if self.text() else 0), 24)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _e):
        win = self.window()
        c = getattr(win, "colors", DARK)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 3, 40, 18)
        on = self.isChecked()
        if on:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c["accent"]))
        else:
            p.setPen(QColor(c["textDim"]))
            p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 9, 9)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c["onAccent"] if on else c["textDim"]))
        x = r.right() - 13 if on else r.left() + 5
        p.drawEllipse(QRectF(x, r.top() + 5, 8, 8) if not on else QRectF(x - 1, r.top() + 4, 10, 10))
        if self.text():
            p.setPen(QColor(c["text"]))
            p.drawText(QRectF(50, 0, self.width() - 50, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class Card(QFrame):
    clicked = Signal()

    def __init__(self, icon, title, subtitle="", right=None, clickable=False, chevron=None):
        super().__init__()
        self.setObjectName("card")
        self.setProperty("clickable", "true" if clickable else "false")
        if clickable:
            self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 12, 14, 12)
        lay.setSpacing(14)
        self.icon = QLabel()
        if icon is not None:
            ic = icon if isinstance(icon, QIcon) else theme_icon(icon, "preferences-system")
            self.icon.setPixmap(ic.pixmap(24, 24))
            self.icon.setFixedSize(26, 26)
            lay.addWidget(self.icon)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.title = QLabel(title)
        self.title.setWordWrap(True)
        texts.addWidget(self.title)
        self.sub = QLabel(subtitle)
        self.sub.setObjectName("sub")
        self.sub.setWordWrap(True)
        self.sub.setVisible(bool(subtitle))
        texts.addWidget(self.sub)
        lay.addLayout(texts, 1)
        if right is not None:
            if isinstance(right, QWidget):
                lay.addWidget(right)
            else:
                lay.addLayout(right)
        if chevron is None:
            chevron = clickable
        if chevron:
            ch = QLabel("›")
            ch.setObjectName("dim")
            f = ch.font()
            f.setPointSize(16)
            ch.setFont(f)
            lay.addWidget(ch)
        self.search_text = f"{title} {subtitle}".lower()

    def set_subtitle(self, text):
        self.sub.setText(text)
        self.sub.setVisible(bool(text))

    def mouseReleaseEvent(self, e):
        if self.property("clickable") == "true" and e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


def h2(text):
    lab = QLabel(text)
    lab.setObjectName("h2")
    return lab


def dim(text, wrap=True):
    lab = QLabel(text)
    lab.setObjectName("dim")
    lab.setWordWrap(wrap)
    return lab


class Page(QScrollArea):
    """Eine Seite mit großer Überschrift und Karten darunter (max. 1000 px breit, wie Windows)."""

    def __init__(self, win, title):
        super().__init__()
        self.win = win
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        body.setObjectName("pagebody")
        outer = QHBoxLayout(body)
        outer.setContentsMargins(28, 12, 28, 28)
        col = QWidget()
        col.setMaximumWidth(1000)
        self.lay = QVBoxLayout(col)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(4)
        self.title = QLabel(title)
        self.title.setObjectName("h1")
        self.lay.addWidget(self.title)
        outer.addWidget(col, 1)
        self.setWidget(body)
        self.loaded = False

    def add(self, w):
        self.lay.addWidget(w)
        return w

    def finish(self):
        self.lay.addStretch(1)

    def clear(self):
        while self.lay.count() > 1:
            item = self.lay.takeAt(1)
            w = item.widget()
            if w:
                w.deleteLater()
            elif item.layout():
                _clear_layout(item.layout())

    def on_show(self):
        """Wird beim Anzeigen aufgerufen – Seiten laden ihre Daten erst dann (schneller Start)."""
        if not self.loaded:
            self.loaded = True
            self.build()
            self.finish()

    def build(self):
        pass

    def reload(self):
        self.clear()
        self.loaded = False
        self.on_show()


def _clear_layout(lay):
    while lay.count():
        item = lay.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            _clear_layout(item.layout())


# ── Kategorieseiten ───────────────────────────────────────────────────────────

class CategoryPage(Page):
    """Eigene Bereiche (build_native) + alle passenden KDE-Module als Karten."""

    def __init__(self, win, key, title):
        super().__init__(win, title)
        self.key = key

    def build(self):
        self.build_native()
        entries = []
        kcms = self.win.kcms
        for ids, de, en, icon in CATALOG.get(self.key, []):
            kid = next((i for i in ids if i in kcms), None)
            if kid:
                name, comment, kicon, _kw = kcms[kid]
                entries.append((L(de, en), comment, theme_icon(kicon, icon), kid))
        if entries:
            self.add(h2(L("Weitere Einstellungen", "More settings") if self.native_count else L("Einstellungen", "Settings")))
            for title, comment, icon, kid in entries:
                c = Card(icon, title, comment, clickable=True)
                c.clicked.connect(lambda k=kid: self.win.open_module(k))
                self.add(c)
        elif not self.native_count:
            self.add(dim(L("Für diesen Bereich sind keine Einstellungsmodule installiert.",
                           "No settings modules are installed for this area.")))

    native_count = 0

    def build_native(self):
        pass


# ── Startseite ────────────────────────────────────────────────────────────────

def user_info():
    name = os.environ.get("USER") or pwd.getpwuid(os.getuid()).pw_name
    try:
        full = pwd.getpwnam(name).pw_gecos.split(",")[0].strip()
    except KeyError:
        full = ""
    avatar = None
    for p in (os.path.expanduser("~/.face.icon"), os.path.expanduser("~/.face"), f"/var/lib/AccountsService/icons/{name}"):
        if os.path.isfile(p):
            avatar = p
            break
    return name, full or name, avatar


def round_pixmap(path_or_none, size, letter="?", color="#6e6e6e"):
    out = QPixmap(size, size)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addEllipse(0, 0, size, size)
    p.setClipPath(clip)
    pm = QPixmap(path_or_none) if path_or_none else QPixmap()
    if not pm.isNull():
        pm = pm.scaled(size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        p.drawPixmap(0, 0, pm)
    else:
        p.fillRect(0, 0, size, size, QColor(color))
        p.setPen(QColor("#ffffff"))
        f = QFont()
        f.setPointSize(int(size / 3))
        f.setBold(True)
        p.setFont(f)
        p.drawText(out.rect(), Qt.AlignCenter, letter.upper())
    p.end()
    return out


def _resolve_wallpaper(value):
    path = QUrl(value).toLocalFile() if value.startswith("file:") else value
    if os.path.isdir(path):  # Hintergrund-Paket → größtes Bild nehmen
        imgs = [f for f in Path(path, "contents", "images").glob("*") if f.is_file()]
        path = str(max(imgs, key=lambda f: f.stat().st_size)) if imgs else ""
    return path if path and os.path.isfile(path) else None


def plasma_wallpapers():
    """(aktuelles Bild, zuletzt benutzte Bilder) aus der Plasma-Konfiguration.
    Dort gibt es oft mehrere Desktops (alte Bildschirme, Aktivitäten) – genommen wird der Desktop auf
    Bildschirm 0 mit Bild-Hintergrund; bei mehreren der neueste."""
    cfg = Path.home() / ".config" / "plasma-org.kde.plasma.desktop-appletsrc"
    try:
        lines = cfg.read_text(errors="replace").splitlines()
    except OSError:
        return None, []
    conts, section = {}, ""
    for line in lines:
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        if "=" not in line:
            continue
        m = re.match(r"^\[Containments\]\[(\d+)\](.*)$", section)
        if not m:
            continue
        cid, rest = int(m.group(1)), m.group(2)
        key, value = line.split("=", 1)
        c = conts.setdefault(cid, {"recent": []})
        if rest == "":
            c[key] = value
        elif rest == "[Wallpaper][org.kde.image][General]":
            if key == "Image":
                c["image"] = value
            elif key == "usersWallpapers":
                c["recent"] += [v.strip() for v in value.split(",") if v.strip()]
    desktops = [(cid, c) for cid, c in conts.items() if c.get("formfactor", "0") in ("0", "") and "image" in c
                and c.get("plugin", "").endswith(("desktop", "folder"))] or [(cid, c) for cid, c in conts.items() if "image" in c]
    if not desktops:
        return None, []

    def rank(item):
        cid, c = item
        screen = c.get("lastScreen", "")
        on_screen0 = screen == "0"
        image_plugin = c.get("wallpaperplugin", "org.kde.image") == "org.kde.image"
        return (image_plugin, on_screen0, screen not in ("", "-1"), cid)
    desktops.sort(key=rank, reverse=True)
    current = _resolve_wallpaper(desktops[0][1]["image"])
    recent = []
    for _cid, c in desktops:
        for v in [c.get("image", "")] + c["recent"]:
            r = _resolve_wallpaper(v)
            if r and r != current and r not in recent:
                recent.append(r)
    return current, recent


def set_lockscreen_wallpaper(path):
    """Hintergrund des Sperrbildschirms setzen (kscreenlockerrc, eigener Eintrag – unabhängig vom Desktop)."""
    if not path:
        return False
    url = QUrl.fromLocalFile(path).toString()
    groups = ["Greeter", "Wallpaper", "org.kde.image", "General"]
    ok = kwrite("kscreenlockerrc", ["Greeter"], "WallpaperPlugin", "org.kde.image")
    ok = kwrite("kscreenlockerrc", groups, "Image", url) and ok
    kwrite("kscreenlockerrc", groups, "PreviewImage", url)
    return ok


def current_wallpaper():
    return plasma_wallpapers()[0]


class HomePage(Page):
    def build(self):
        name, full, avatar = user_info()
        hero = QFrame()
        hero.setObjectName("hero")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(18, 18, 18, 18)
        hl.setSpacing(18)
        wp = QLabel()
        wp.setFixedSize(200, 120)
        pm = QPixmap()
        path = current_wallpaper()
        if path and os.path.isfile(path):
            r = QImageReader(path)
            r.setScaledSize(QSize(200, 120) if not r.size().isValid() else r.size().scaled(240, 160, Qt.KeepAspectRatioByExpanding))
            img = r.read()
            if not img.isNull():
                pm = QPixmap.fromImage(img).copy(0, 0, 200, 120)
        if pm.isNull():
            pm = QPixmap(200, 120)
            pm.fill(QColor(self.win.colors["line"]))
        rounded = QPixmap(200, 120)
        rounded.fill(Qt.transparent)
        pp = QPainter(rounded)
        pp.setRenderHint(QPainter.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, 200, 120, 8, 8)
        pp.setClipPath(clip)
        pp.drawPixmap(0, 0, pm)
        pp.end()
        wp.setPixmap(rounded)
        hl.addWidget(wp)
        info = QVBoxLayout()
        host = QLabel(platform.node() or "PC")
        host.setObjectName("big")
        info.addWidget(host)
        info.addWidget(dim(SystemInfo.get().get("product") or SystemInfo.get().get("board", ""), False))
        ren = QPushButton(L("Umbenennen", "Rename"))
        ren.clicked.connect(self.rename_host)
        info.addWidget(ren, 0, Qt.AlignLeft)
        info.addStretch(1)
        hl.addLayout(info, 1)
        self.add(hero)

        self.add(h2(L("Empfohlene Einstellungen", "Recommended settings")))
        grid = QGridLayout()
        grid.setSpacing(6)
        tiles = [("system", "display", L("Bildschirm", "Display"), "video-display"),
                 ("system", "sound", "Sound", "audio-volume-high"),
                 ("personalization", None, L("Personalisierung", "Personalization"), "preferences-desktop-theme"),
                 ("network", None, L("Netzwerk", "Network"), "preferences-system-network"),
                 ("devices", None, "Bluetooth", "preferences-system-bluetooth"),
                 ("update", None, "Updates", "system-software-update")]
        for i, (cat, _anchor, title, icon) in enumerate(tiles):
            c = Card(icon, title, clickable=True)
            c.clicked.connect(lambda k=cat: self.win.show_category(k))
            grid.addWidget(c, i // 3, i % 3)
        w = QWidget()
        w.setLayout(grid)
        self.add(w)

        self.add(h2(L("Konto", "Account")))
        acc = Card(QIcon(round_pixmap(avatar, 48, full[:1])), full,
                   L(f"Lokales Konto · {name}", f"Local account · {name}"), clickable=True)
        acc.icon.setFixedSize(50, 50)
        acc.icon.setPixmap(round_pixmap(avatar, 48, full[:1]))
        acc.clicked.connect(lambda: self.win.open_module("kcm_users"))
        self.add(acc)

        self.add(h2(L("Speicher", "Storage")))
        self.add(StorageWidget(self.win, compact=True))

    def rename_host(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(L("PC umbenennen", "Rename your PC"))
        lay = QVBoxLayout(dlg)
        lay.addWidget(dim(L("Nur Buchstaben, Zahlen und Bindestriche. Wird mit Administratorrechten geändert.",
                            "Letters, numbers and hyphens only. Requires administrator rights.")))
        edit = QLineEdit(platform.node())
        lay.addWidget(edit)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        new = edit.text().strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}", new):
            QMessageBox.warning(self, WINDOW_TITLE, L("Ungültiger Name.", "Invalid name."))
            return
        code, _o, err = run(["hostnamectl", "set-hostname", new], timeout=60)
        if code != 0:
            QMessageBox.warning(self, WINDOW_TITLE, err.strip() or L("Umbenennen fehlgeschlagen.", "Rename failed."))
        self.reload()


# ── System ────────────────────────────────────────────────────────────────────

class SystemInfo:
    _cache = None

    @classmethod
    def get(cls):
        if cls._cache is not None:
            return cls._cache
        info = {}
        try:
            for line in open("/proc/cpuinfo"):
                if line.startswith("model name"):
                    info["cpu"] = line.split(":", 1)[1].strip()
                    break
        except OSError:
            pass
        info["threads"] = os.cpu_count() or 0
        try:
            for line in open("/proc/meminfo"):
                if line.startswith("MemTotal"):
                    info["ram"] = int(line.split()[1]) * 1024
                    break
        except OSError:
            pass
        code, out, _ = run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"], 5)
        if code == 0 and out.strip():
            parts = [p.strip() for p in out.strip().splitlines()[0].split(",")]
            info["gpu"] = parts[0]
            info["gpu_driver"] = "NVIDIA " + parts[1] if len(parts) > 1 else ""
            info["gpu_mem"] = parts[2] if len(parts) > 2 else ""
        else:
            code, out, _ = run(["lspci", "-mm"], 5)
            for line in out.splitlines():
                if '"VGA' in line or '"3D' in line or '"Display' in line:
                    parts = re.findall(r'"([^"]*)"', line)
                    if len(parts) >= 3:
                        info["gpu"] = f"{parts[1]} {parts[2]}"
                        break
        os_release = {}
        try:
            for line in open("/etc/os-release"):
                if "=" in line:
                    k, v = line.rstrip().split("=", 1)
                    os_release[k] = v.strip('"')
        except OSError:
            pass
        info["os"] = os_release.get("PRETTY_NAME", platform.system())
        info["kernel"] = platform.release()
        code, out, _ = run(["plasmashell", "--version"], 5)
        info["plasma"] = out.strip().split()[-1] if code == 0 and out.strip() else ""
        from PySide6 import __version__ as pyside_version
        info["qt"] = pyside_version

        def dmi(name):
            try:
                return Path("/sys/class/dmi/id", name).read_text().strip()
            except OSError:
                return ""
        info["board"] = " ".join(x for x in (dmi("board_vendor"), dmi("board_name")) if x)
        prod = " ".join(x for x in (dmi("sys_vendor"), dmi("product_name")) if x and "To Be Filled" not in x and "System" not in x)
        info["product"] = prod or info["board"]
        try:
            up = float(open("/proc/uptime").read().split()[0])
            h, m = int(up // 3600), int(up % 3600 // 60)
            info["uptime"] = L(f"{h // 24} Tage, {h % 24} Std., {m} Min.", f"{h // 24} days, {h % 24} h, {m} min")
        except OSError:
            pass
        info["host"] = platform.node()
        cls._cache = info
        return info


class StorageWidget(QWidget):
    def __init__(self, win, compact=False):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        drives = []
        for st in QStorageInfo.mountedVolumes():
            if not (st.isValid() and st.isReady()):
                continue
            rp = st.rootPath()
            if not (rp in ("/", "/home") or rp.startswith(("/mnt/", "/run/media/", "/media/"))):
                continue
            name = L("System", "System") if rp == "/" else (st.name() if st.name() and st.name() != rp else os.path.basename(rp))
            drives.append((rp != "/", name, rp, st.bytesAvailable(), st.bytesTotal()))
        drives.sort()
        if compact:
            drives = drives[:3]
        for _o, name, rp, free, total in drives:
            used = total - free
            bar = QProgressBar()
            bar.setRange(0, 1000)
            bar.setValue(int(1000 * used / total) if total else 0)
            bar.setTextVisible(False)
            bar.setFixedWidth(220)
            if total and used / total >= 0.9:
                bar.setStyleSheet("QProgressBar::chunk { background: #c42b1c; }")
            right = QVBoxLayout()
            right.addWidget(bar)
            right.addWidget(dim(L(f"{human_size(free)} frei von {human_size(total)}", f"{human_size(free)} free of {human_size(total)}"), False))
            c = Card("drive-harddisk-root|drive-harddisk" if rp == "/" else "drive-harddisk", name, rp, right, clickable=True)
            c.clicked.connect(lambda p=rp: win.open_folder(p))
            lay.addWidget(c)


class SystemPage(CategoryPage):
    native_count = 1

    def build_native(self):
        # Bildschirm
        self.add(h2(L("Bildschirm", "Display")))
        self.display = DisplaySection(self.win)
        self.add(self.display)
        self.add(night_light_expander())
        # Sound
        self.add(h2("Sound"))
        self.add(SoundSection(self.win))
        self.add(h2(L("Benachrichtigungen und Energie", "Notifications & power")))
        self.add(notifications_expander())
        self.add(power_expander())
        # Speicher
        self.add(h2(L("Speicher", "Storage")))
        self.add(StorageWidget(self.win))
        # Info
        self.add(h2(L("Info", "About")))
        info = SystemInfo.get()
        rows = [(L("Gerätename", "Device name"), info.get("host", "")),
                (L("Prozessor", "Processor"), f"{info.get('cpu', '?')} ({info.get('threads', '?')} {L('Threads', 'threads')})"),
                (L("Arbeitsspeicher", "Installed RAM"), human_size(info.get("ram", 0))),
                (L("Grafikkarte", "Graphics card"), " · ".join(x for x in (info.get("gpu", "?"), info.get("gpu_mem", ""), info.get("gpu_driver", "")) if x)),
                ("Mainboard", info.get("board", "")),
                (L("Betriebssystem", "Operating system"), info.get("os", "")),
                ("Kernel", info.get("kernel", "")),
                ("KDE Plasma", info.get("plasma", "")),
                (L("Laufzeit", "Uptime"), info.get("uptime", ""))]
        box = QFrame()
        box.setObjectName("card")
        g = QGridLayout(box)
        g.setContentsMargins(18, 14, 18, 14)
        g.setHorizontalSpacing(30)
        g.setVerticalSpacing(8)
        for i, (k, v) in enumerate(r for r in rows if r[1]):
            g.addWidget(dim(k, False), i, 0, Qt.AlignTop)
            val = QLabel(v)
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            g.addWidget(val, i, 1)
        g.setColumnStretch(1, 1)
        copy = QPushButton(L("Kopieren", "Copy"))
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText("\n".join(f"{k}: {v}" for k, v in rows if v)))
        g.addWidget(copy, 0, 2, Qt.AlignTop | Qt.AlignRight)
        self.add(box)


class DisplaySection(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(4)
        self.tool = which("kscreen-doctor")
        self.load()

    def load(self):
        _clear_layout(self.lay)
        if not self.tool:
            self.lay.addWidget(Card("video-display", L("Bildschirm", "Display"),
                                    L("kscreen-doctor nicht gefunden – bitte „Bildschirm (erweitert)“ verwenden.",
                                      "kscreen-doctor not found – please use “Display (advanced)”.")))
            return
        code, out, _ = run([self.tool, "-j"], 10)
        try:
            outputs = [o for o in json.loads(out).get("outputs", []) if o.get("connected") and o.get("enabled")]
        except (ValueError, AttributeError):
            outputs = []
        if not outputs:
            self.lay.addWidget(Card("video-display", L("Kein Bildschirm erkannt", "No display detected")))
            return
        for o in outputs:
            name = o.get("name", "?")
            modes = o.get("modes", [])
            cur = o.get("currentModeId")
            res = {}
            for m in modes:
                sz = m.get("size", {})
                res.setdefault((sz.get("width", 0), sz.get("height", 0)), []).append(m)
            cur_mode = next((m for m in modes if str(m.get("id")) == str(cur)), None)
            cur_size = (cur_mode["size"]["width"], cur_mode["size"]["height"]) if cur_mode else None
            title = f"{name}" + (f" · {o.get('model') or ''}" if o.get("model") else "")

            # Auflösung
            rc = QComboBox()
            for (w, h) in sorted(res, key=lambda s: (s[0] * s[1]), reverse=True):
                rc.addItem(f"{w} × {h}", (w, h))
            if cur_size:
                rc.setCurrentIndex(max(0, rc.findData(cur_size)))
            # Bildwiederholrate
            hz = QComboBox()

            def fill_hz(_=None, rc=rc, hz=hz, res=res, cur=cur):
                hz.blockSignals(True)
                hz.clear()
                for m in sorted(res.get(rc.currentData(), []), key=lambda m: -m.get("refreshRate", 0)):
                    hz.addItem(f"{m.get('refreshRate', 0):.2f} Hz".replace(".", "," if GERMAN else "."), m.get("id"))
                idx = hz.findData(cur)
                hz.setCurrentIndex(idx if idx >= 0 else 0)
                hz.blockSignals(False)
            fill_hz()
            rc.currentIndexChanged.connect(lambda _=0, f=fill_hz, n=name, hz=hz, old=cur: (f(), self.apply_mode(n, hz.currentData(), old)))
            hz.currentIndexChanged.connect(lambda _=0, n=name, hz=hz, old=cur: self.apply_mode(n, hz.currentData(), old))
            # Skalierung
            sc = QComboBox()
            for v in (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0):
                sc.addItem(f"{int(v * 100)} %", v)
            scale = float(o.get("scale", 1.0))
            idx = sc.findData(round(scale * 4) / 4)
            if idx < 0:
                sc.addItem(f"{int(scale * 100)} %", scale)
                idx = sc.count() - 1
            sc.setCurrentIndex(idx)
            sc.currentIndexChanged.connect(lambda _=0, n=name, sc=sc, old=scale: self.apply_scale(n, sc.currentData(), old))

            self.lay.addWidget(Card("video-display", L("Bildschirmauflösung", "Display resolution"), title, rc))
            self.lay.addWidget(Card("chronometer|preferences-system-time", L("Bildwiederholrate", "Refresh rate"),
                                    L("Höhere Werte sorgen für flüssigere Bewegung", "Higher rates give smoother motion"), hz))
            self.lay.addWidget(Card("zoom-in|preferences-desktop-font", L("Skalierung", "Scale"),
                                    L("Größe von Text, Apps und anderen Elementen", "Size of text, apps and other items"), sc))

    def apply_mode(self, output, mode_id, old_id):
        if mode_id is None or str(mode_id) == str(old_id):
            return
        run([self.tool, f"output.{output}.mode.{mode_id}"], 15)
        self.confirm(lambda: run([self.tool, f"output.{output}.mode.{old_id}"], 15))

    def apply_scale(self, output, value, old):
        if value is None or abs(value - old) < 0.01:
            return
        run([self.tool, f"output.{output}.scale.{value}"], 15)
        self.confirm(lambda: run([self.tool, f"output.{output}.scale.{old}"], 15))

    def confirm(self, revert):
        """Wie Windows: Änderung nach 15 Sekunden zurücknehmen, wenn nicht bestätigt."""
        box = QMessageBox(self)
        box.setWindowTitle(L("Anzeigeeinstellungen beibehalten?", "Keep these display settings?"))
        keep = box.addButton(L("Änderungen beibehalten", "Keep changes"), QMessageBox.AcceptRole)
        box.addButton(L("Zurücksetzen", "Revert"), QMessageBox.RejectRole)
        left = [15]

        def tick():
            box.setText(L(f"Die Änderungen werden in {left[0]} Sekunden zurückgesetzt.",
                          f"Reverting to previous display settings in {left[0]} seconds."))
            left[0] -= 1
            if left[0] < 0:
                box.reject()
        timer = QTimer(box)
        timer.timeout.connect(tick)
        tick()
        timer.start(1000)
        box.exec()
        timer.stop()
        if box.clickedButton() is not keep:
            revert()
        QTimer.singleShot(300, self.load)


class SoundSection(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.pactl = which("pactl")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        if not self.pactl:
            lay.addWidget(Card("audio-volume-high", "Sound", L("pactl nicht gefunden – „Sound (erweitert)“ verwenden.",
                                                                 "pactl not found – use “Sound (advanced)”.")))
            return
        for kind in ("sink", "source"):
            devices = self.devices(kind)
            default = run([self.pactl, f"get-default-{kind}"], 5)[1].strip()
            combo = QComboBox()
            for d in devices:
                combo.addItem(d["description"], d["name"])
            combo.setCurrentIndex(max(0, combo.findData(default)))
            combo.currentIndexChanged.connect(lambda _=0, k=kind, c=combo: self.set_default(k, c.currentData()))
            title = L("Ausgabegerät", "Output device") if kind == "sink" else L("Eingabegerät", "Input device")
            icon = "audio-speakers|audio-volume-high" if kind == "sink" else "audio-input-microphone"
            lay.addWidget(Card(icon, title, L("Wählen Sie, wo Sound abgespielt wird", "Choose where to play sound")
                               if kind == "sink" else L("Mikrofon oder Eingang", "Microphone or input"), combo))
            dev = next((d for d in devices if d["name"] == default), devices[0] if devices else None)
            row = QHBoxLayout()
            mute = QToolButton()
            mute.setCheckable(True)
            mute.setAutoRaise(True)
            slider = QSlider(Qt.Horizontal)
            slider.setRange(0, 100)
            slider.setFixedWidth(240)
            value = QLabel()
            value.setFixedWidth(40)
            vol = dev["volume"] if dev else 0
            slider.setValue(min(100, vol))
            value.setText(str(vol))
            mute.setChecked(bool(dev and dev["mute"]))
            self._mute_icon(mute, kind)
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(60)
            timer.timeout.connect(lambda k=kind, s=slider: run([self.pactl, f"set-{k}-volume", f"@DEFAULT_{k.upper()}@", f"{s.value()}%"], 5))
            slider.valueChanged.connect(lambda v, t=timer, lab=value: (lab.setText(str(v)), t.start()))
            mute.toggled.connect(lambda on, k=kind, b=mute: (run([self.pactl, f"set-{k}-mute", f"@DEFAULT_{k.upper()}@", "1" if on else "0"], 5),
                                                             self._mute_icon(b, k)))
            row.addWidget(mute)
            row.addWidget(slider)
            row.addWidget(value)
            lay.addWidget(Card(None, L("Lautstärke", "Volume"), "", row))

    def _mute_icon(self, b, kind):
        if kind == "sink":
            b.setIcon(theme_icon("audio-volume-muted" if b.isChecked() else "audio-volume-high"))
        else:
            b.setIcon(theme_icon("microphone-sensitivity-muted|audio-input-microphone-muted" if b.isChecked()
                                 else "audio-input-microphone"))
        b.setToolTip(L("Stummschalten", "Mute"))

    def devices(self, kind):
        code, out, _ = run([self.pactl, "-f", "json", "list", f"{kind}s"], 8)
        out_list = []
        try:
            data = json.loads(out) if code == 0 else []
        except ValueError:
            data = []
        for d in data:
            if kind == "source" and d.get("monitor_of_sink") not in (None, "n/a"):
                continue
            if kind == "source" and str(d.get("name", "")).endswith(".monitor"):
                continue
            vols = [int(str(v.get("value_percent", "0")).rstrip("%") or 0) for v in (d.get("volume") or {}).values()]
            out_list.append(dict(name=d.get("name"), description=d.get("description") or d.get("name"),
                                 volume=max(vols) if vols else 0, mute=bool(d.get("mute"))))
        return out_list

    def set_default(self, kind, name):
        if name:
            run([self.pactl, f"set-default-{kind}", name], 5)


# ── Bluetooth und Geräte ──────────────────────────────────────────────────────

class DevicesPage(CategoryPage):
    native_count = 1

    def build_native(self):
        self.add(h2("Bluetooth"))
        self.bt = QWidget()
        self.bt_lay = QVBoxLayout(self.bt)
        self.bt_lay.setContentsMargins(0, 0, 0, 0)
        self.bt_lay.setSpacing(4)
        self.add(self.bt)
        self.load_bt()
        self.add(h2(L("Eingabegeräte", "Input devices")))
        self.add(InputSection(self.win))

    def load_bt(self):
        _clear_layout(self.bt_lay)
        ctl = which("bluetoothctl")
        if not ctl:
            self.bt_lay.addWidget(Card("preferences-system-bluetooth", "Bluetooth",
                                       L("bluetoothctl nicht gefunden (Paket bluez-utils).", "bluetoothctl not found (bluez-utils).")))
            return
        code, out, _ = run([ctl, "show"], 5)
        if code != 0 or "Controller" not in out:
            self.bt_lay.addWidget(Card("preferences-system-bluetooth", "Bluetooth",
                                       L("Kein Bluetooth-Adapter gefunden", "No Bluetooth adapter found")))
            return
        powered = "Powered: yes" in out
        tg = Toggle(L("Ein", "On") if powered else L("Aus", "Off"))
        tg.setChecked(powered)
        tg.toggled.connect(lambda on: background([ctl, "power", "on" if on else "off"], lambda *_: QTimer.singleShot(800, self.load_bt)))
        add = QPushButton(L("Gerät hinzufügen", "Add device"))
        add.clicked.connect(lambda: run_detached(["bluedevil-wizard"]) or self.win.open_module("kcm_bluetooth"))
        right = QHBoxLayout()
        right.addWidget(add)
        right.addWidget(tg)
        self.bt_lay.addWidget(Card("preferences-system-bluetooth", "Bluetooth",
                                   L("Für dieses Gerät sichtbar machen und koppeln", "Discoverable as and pairs with this device"), right))
        if not powered:
            return
        code, out, _ = run([ctl, "devices", "Paired"], 5)
        if code != 0 or not out.strip():
            code, out, _ = run([ctl, "paired-devices"], 5)
        for line in out.splitlines():
            m = re.match(r"Device\s+([0-9A-F:]{17})\s+(.*)", line.strip())
            if not m:
                continue
            mac, name = m.groups()
            info = run([ctl, "info", mac], 5)[1]
            connected = "Connected: yes" in info
            icon_m = re.search(r"Icon:\s*(\S+)", info)
            bat = re.search(r"Battery Percentage:.*\((\d+)\)", info)
            sub = (L("Verbunden", "Connected") if connected else L("Gekoppelt", "Paired")) + (f" · {bat.group(1)} %" if bat else "")
            btn = QPushButton(L("Trennen", "Disconnect") if connected else L("Verbinden", "Connect"))
            btn.clicked.connect(lambda _=False, a=("disconnect" if connected else "connect"), mac=mac, b=btn:
                                (b.setEnabled(False), background([ctl, a, mac], lambda *_: self.load_bt(), 30)))
            rm = QToolButton()
            rm.setIcon(theme_icon("edit-delete|list-remove"))
            rm.setAutoRaise(True)
            rm.setToolTip(L("Gerät entfernen", "Remove device"))
            rm.clicked.connect(lambda _=False, mac=mac, n=name: self.remove(ctl, mac, n))
            right = QHBoxLayout()
            right.addWidget(btn)
            right.addWidget(rm)
            self.bt_lay.addWidget(Card(icon_m.group(1) if icon_m else "preferences-system-bluetooth", name, sub, right))

    def remove(self, ctl, mac, name):
        if QMessageBox.question(self, "Bluetooth", L(f"„{name}“ entfernen?", f"Remove “{name}”?")) == QMessageBox.Yes:
            background([ctl, "remove", mac], lambda *_: self.load_bt())


# ── Netzwerk ──────────────────────────────────────────────────────────────────

class NetworkPage(CategoryPage):
    native_count = 1

    def build_native(self):
        self.box = QWidget()
        self.box_lay = QVBoxLayout(self.box)
        self.box_lay.setContentsMargins(0, 0, 0, 0)
        self.box_lay.setSpacing(4)
        self.add(self.box)
        self.load()

    def load(self):
        _clear_layout(self.box_lay)
        nm = which("nmcli")
        if not nm:
            self.box_lay.addWidget(Card("preferences-system-network", L("Netzwerk", "Network"),
                                        L("nmcli nicht gefunden (NetworkManager).", "nmcli not found (NetworkManager).")))
            return
        code, out, _ = run([nm, "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"], 5)
        wifi_dev = None
        lay = self.box_lay
        lay.addWidget(h2(L("Verbindungen", "Connections")))
        for line in out.splitlines():
            dev, typ, state, con = (nm_split(line) + ["", "", "", ""])[:4]
            if typ not in ("ethernet", "wifi"):
                continue
            if typ == "wifi":
                wifi_dev = dev
            online = state.startswith("connected") or state.startswith("verbunden")
            ip = ""
            if online:
                details = run([nm, "-t", "-f", "IP4.ADDRESS", "device", "show", dev], 5)[1]
                ip = details.split(":", 1)[1].split("/")[0] if ":" in details else ""
            icon = "network-wired" if typ == "ethernet" else "network-wireless"
            title = "Ethernet" if typ == "ethernet" else "WLAN"
            sub = (f"{con} · {L('Verbunden', 'Connected')}" + (f" · {ip}" if ip else "")) if online else L("Nicht verbunden", "Not connected")
            c = Card(icon, f"{title} ({dev})", sub, clickable=True)
            c.clicked.connect(lambda: self.win.open_module("kcm_networkmanagement"))
            lay.addWidget(c)
        if wifi_dev:
            radio = run([nm, "radio", "wifi"], 5)[1].strip()
            tg = Toggle(L("Ein", "On") if radio == "enabled" else L("Aus", "Off"))
            tg.setChecked(radio == "enabled")
            tg.toggled.connect(lambda on: (run([nm, "radio", "wifi", "on" if on else "off"], 10), QTimer.singleShot(1500, self.load)))
            lay.addWidget(Card("network-wireless", "WLAN", L("WLAN ein- oder ausschalten", "Turn Wi-Fi on or off"), tg))
            if radio == "enabled":
                lay.addWidget(h2(L("Verfügbare Netzwerke", "Available networks")))
                self.wifi_box = QVBoxLayout()
                self.wifi_box.setSpacing(4)
                self.wifi_box.setContentsMargins(0, 0, 0, 0)
                holder = QWidget()
                holder.setLayout(self.wifi_box)
                lay.addWidget(holder)
                self.wifi_box.addWidget(dim(L("Suche Netzwerke …", "Scanning …")))
                background([nm, "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "auto"],
                           lambda c, o, e, nm=nm: self.show_wifi(nm, c, o), 30)
        vpn = run([nm, "-t", "-f", "NAME,TYPE,ACTIVE", "connection"], 5)[1]
        vpns = [nm_split(l) for l in vpn.splitlines() if len(nm_split(l)) >= 3 and nm_split(l)[1] in ("vpn", "wireguard")]
        if vpns:
            lay.addWidget(h2("VPN"))
            for name, typ, active in [v[:3] for v in vpns]:
                tg = Toggle()
                tg.setChecked(active == "yes")
                tg.toggled.connect(lambda on, n=name: background([nm, "connection", "up" if on else "down", "id", n],
                                                                lambda *_: self.load(), 60))
                lay.addWidget(Card("network-vpn", name, "WireGuard" if typ == "wireguard" else "VPN", tg))

    def show_wifi(self, nm, code, out):
        _clear_layout(self.wifi_box)
        seen = set()
        for line in out.splitlines():
            inuse, ssid, signal, sec = (nm_split(line) + ["", "", "", ""])[:4]
            if not ssid or ssid in seen:
                continue
            seen.add(ssid)
            active = inuse.strip() == "*"
            sig = int(signal or 0)
            icon = "network-wireless-signal-" + ("excellent" if sig > 75 else "good" if sig > 50 else "ok" if sig > 25 else "weak")
            sub = (L("Verbunden", "Connected") + " · " if active else "") + (L("Gesichert", "Secured") if sec and sec != "--" else L("Offen", "Open"))
            btn = QPushButton(L("Trennen", "Disconnect") if active else L("Verbinden", "Connect"))
            btn.clicked.connect(lambda _=False, s=ssid, a=active, secured=bool(sec and sec != "--"): self.connect_wifi(nm, s, a, secured))
            self.wifi_box.addWidget(Card(f"{icon}|network-wireless", ssid, f"{sub} · {sig} %", btn))
        if not seen:
            self.wifi_box.addWidget(dim(L("Keine Netzwerke gefunden.", "No networks found.")))

    def connect_wifi(self, nm, ssid, active, secured):
        if active:
            background([nm, "connection", "down", "id", ssid], lambda *_: self.load(), 30)
            return
        known = [nm_split(l)[0] for l in run([nm, "-t", "-f", "NAME", "connection"], 5)[1].splitlines()]
        if ssid in known:
            background([nm, "connection", "up", "id", ssid], lambda c, o, e: self._wifi_result(c, e), 60)
            return
        cmd = [nm, "device", "wifi", "connect", ssid]
        if secured:
            dlg = QDialog(self)
            dlg.setWindowTitle(ssid)
            lay = QVBoxLayout(dlg)
            lay.addWidget(QLabel(L("Netzwerksicherheitsschlüssel eingeben", "Enter the network security key")))
            pw = QLineEdit()
            pw.setEchoMode(QLineEdit.Password)
            lay.addWidget(pw)
            bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            bb.accepted.connect(dlg.accept)
            bb.rejected.connect(dlg.reject)
            lay.addWidget(bb)
            if dlg.exec() != QDialog.Accepted:
                return
            cmd += ["password", pw.text()]
        background(cmd, lambda c, o, e: self._wifi_result(c, e), 60)

    def _wifi_result(self, code, err):
        if code != 0:
            QMessageBox.warning(self, "WLAN", err.strip() or L("Verbindung fehlgeschlagen.", "Connection failed."))
        self.load()


# ── Personalisierung ──────────────────────────────────────────────────────────

def parse_theme_list(out):
    """Ausgabe von plasma-apply-* --list… → [(Anzeigename, ID, aktuell?)]"""
    items = []
    for line in out.splitlines():
        line = line.rstrip()
        m = re.match(r"^\s*\*\s*(.+?)\s*$", line)
        if not m:
            continue
        text = m.group(1)
        current = bool(re.search(r"\((current|aktuell|derzeit)[^)]*\)\s*$", text, re.I))
        text = re.sub(r"\s*\((current|aktuell|derzeit)[^)]*\)\s*$", "", text, flags=re.I)
        idm = re.match(r"^(.*?)\s*\[(.+?)\]$", text)
        name, tid = (idm.group(1), idm.group(2)) if idm else (text, text)
        items.append((name, tid, current))
    return items


def icon_themes():
    seen, out = set(), []
    dirs = [Path.home() / ".local/share/icons", Path.home() / ".icons", Path("/usr/share/icons")]
    for d in dirs:
        if not d.is_dir():
            continue
        for t in sorted(d.iterdir()):
            idx = t / "index.theme"
            if t.name in seen or not idx.is_file():
                continue
            cp = read_ini(str(idx))
            if not cp.has_option("Icon Theme", "Directories"):
                continue  # nur Mauszeiger-Themen
            if cp.get("Icon Theme", "Hidden", fallback="false").lower() == "true":
                continue
            seen.add(t.name)
            out.append((cp.get("Icon Theme", "Name", fallback=t.name), t.name))
    return out


def change_icons_tool():
    for p in ("/usr/lib/plasma-changeicons", "/usr/libexec/plasma-changeicons", "/usr/lib/x86_64-linux-gnu/libexec/plasma-changeicons",
              "/usr/lib64/libexec/plasma-changeicons"):
        if os.path.isfile(p):
            return p
    return which("plasma-changeicons")


WIN_ACCENTS = ["#c8c8c8", "#ffb900", "#e74856", "#0078d4", "#0099bc", "#00b294", "#10893e", "#8764b8", "#c239b3", "#ff8c00", "#767676", "#ffffff"]


class PersonalizationPage(CategoryPage):
    native_count = 1

    def build_native(self):
        # Hintergrund
        self.add(h2(L("Hintergrund", "Background")))
        self.wall_list = QListWidget()
        self.wall_list.setViewMode(QListWidget.IconMode)
        self.wall_list.setIconSize(QSize(176, 99))
        self.wall_list.setGridSize(QSize(190, 116))
        self.wall_list.setMovement(QListWidget.Static)
        self.wall_list.setResizeMode(QListWidget.Adjust)
        self.wall_list.setFixedHeight(130)
        self.wall_list.itemClicked.connect(lambda it: self.set_wallpaper(it.data(Qt.UserRole)))
        browse = QPushButton(L("Fotos durchsuchen", "Browse photos"))
        browse.clicked.connect(self.browse_wallpaper)
        self.add(Card("preferences-desktop-wallpaper", L("Hintergrundbild", "Background image"),
                      L("Ein Bild auswählen oder eigenes suchen", "Choose a picture or browse your own"), browse))
        self.add(self.wall_list)
        self.wall_list.hide()
        self.prefs = QSettings(APP_ID, APP_ID)
        sync = self.prefs.value("syncLockscreen", True, bool)

        def set_sync(on):
            self.prefs.setValue("syncLockscreen", on)
            if on:
                set_lockscreen_wallpaper(current_wallpaper())
        self.add(Card("system-lock-screen", L("Sperrbildschirm: gleiches Bild wie Desktop", "Lock screen: same picture as desktop"),
                      L("Wenn du hier ein Hintergrundbild wählst, bekommt der Sperrbildschirm es automatisch mit",
                        "When you pick a background here, the lock screen gets it too"), toggle(sync, set_sync)))
        QTimer.singleShot(50, self.fill_wallpapers)

        # Farben
        self.add(h2(L("Farben", "Colors")))
        tool = which("plasma-apply-colorscheme")
        if tool:
            schemes = parse_theme_list(run([tool, "--list-schemes"], 10)[1])
            combo = QComboBox()
            for name, tid, cur in schemes:
                combo.addItem(name, tid)
                if cur:
                    combo.setCurrentIndex(combo.count() - 1)
            combo.currentIndexChanged.connect(lambda _=0: self.apply([tool, combo.currentData()]))
            self.add(Card("preferences-desktop-color", L("Farbmodus und Farbschema", "Color mode and scheme"),
                          L("Neo11 = dunkel, Breeze Hell = hell", "Neo11 = dark, Breeze Light = light"), combo))
            sw = QHBoxLayout()
            sw.setSpacing(6)
            for col in WIN_ACCENTS:
                b = QToolButton()
                b.setFixedSize(28, 28)
                b.setStyleSheet(f"QToolButton {{ background: {col}; border: 1px solid rgba(128,128,128,0.5); border-radius: 4px; }}"
                                f"QToolButton:hover {{ border: 2px solid {self.win.colors['text']}; }}")
                b.setToolTip(col)
                b.clicked.connect(lambda _=False, c=col: self.set_accent(c))
                sw.addWidget(b)
            reset = QPushButton(L("Vom Farbschema", "From scheme"))
            reset.clicked.connect(lambda: self.set_accent(None))
            sw.addWidget(reset)
            self.add(Card("color-picker|preferences-desktop-color", L("Akzentfarbe", "Accent color"), "", sw))
        # Designs
        self.add(h2(L("Designs", "Themes")))
        lnf = which("plasma-apply-lookandfeel")
        if lnf:
            items = [(x.strip(), x.strip(), False) for x in run([lnf, "--list"], 10)[1].splitlines() if x.strip()]
            cur = ini_get("~/.config/kdeglobals", "KDE", "LookAndFeelPackage")
            self.add(self.combo_card("preferences-desktop-theme-global", L("Globales Design", "Global theme"),
                                     L("Komplettpaket aus Farben, Symbolen, Stil", "Complete package of colors, icons, style"),
                                     items, cur, lambda t: self.apply([lnf, "-a", t])))
        dt = which("plasma-apply-desktoptheme")
        if dt:
            items = parse_theme_list(run([dt, "--list-themes"], 10)[1])
            self.add(self.combo_card("preferences-desktop-plasma-theme", L("Plasma-Stil", "Plasma style"),
                                     L("Kontrollleiste, Startmenü, Benachrichtigungen", "Panel, menu, notifications"),
                                     items, None, lambda t: self.apply([dt, t])))
        ic = change_icons_tool()
        themes = icon_themes()
        if ic and themes:
            cur = ini_get("~/.config/kdeglobals", "Icons", "Theme", "breeze")
            self.add(self.combo_card("preferences-desktop-icons", L("Symbole", "Icons"), "",
                                     [(n, t, t == cur) for n, t in themes], cur, lambda t: self.apply([ic, t])))
        ct = which("plasma-apply-cursortheme")
        if ct:
            items = parse_theme_list(run([ct, "--list-themes"], 10)[1])
            self.add(self.combo_card("preferences-cursors", L("Mauszeiger", "Mouse pointer"), "", items, None,
                                     lambda t: self.apply([ct, t])))
        # Taskleiste
        for w in neo11_icons_widgets():
            self.add(w)
        self.add(h2(L("Taskleiste", "Taskbar")))
        for w in taskbar_widgets(self):
            self.add(w)

    def combo_card(self, icon, title, sub, items, current_id, apply):
        combo = QComboBox()
        for name, tid, cur in items:
            combo.addItem(name, tid)
            if cur or tid == current_id:
                combo.setCurrentIndex(combo.count() - 1)
        combo.currentIndexChanged.connect(lambda _=0: apply(combo.currentData()))
        return Card(icon, title, sub, combo)

    def apply(self, cmd):
        background(cmd, lambda c, o, e: QMessageBox.warning(self, WINDOW_TITLE, (e or o).strip()) if c != 0 else None, 60)

    def set_accent(self, color):
        tool = which("plasma-apply-colorscheme")
        if color:
            self.apply([tool, "--accent-color", color])
        else:
            kw = which("kwriteconfig6", "kwriteconfig5")
            if kw:
                run([kw, "--file", "kdeglobals", "--group", "General", "--key", "AccentColor", "--delete"], 5)
            scheme = ini_get("~/.config/kdeglobals", "General", "ColorScheme")
            if scheme:
                run([tool, "BreezeDark" if scheme != "BreezeDark" else "BreezeClassic"], 10)
                self.apply([tool, scheme])

    def fill_wallpapers(self):
        paths = []
        for base in (Path.home() / ".local/share/wallpapers", Path("/usr/share/wallpapers")):
            if not base.is_dir():
                continue
            for d in sorted(base.iterdir()):
                if d.is_dir():
                    imgs = [f for f in (d / "contents" / "images").glob("*") if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")]
                    if imgs:
                        paths.append(str(max(imgs, key=lambda f: f.stat().st_size)))
                elif d.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    paths.append(str(d))
        cur, recent = plasma_wallpapers()
        for p in reversed([x for x in [cur, *recent] if x]):
            if p in paths:
                paths.remove(p)
            paths.insert(0, p)
        self.wall_list.setVisible(bool(paths))
        for p in paths[:60]:
            r = QImageReader(p)
            sz = r.size()
            if sz.isValid():
                r.setScaledSize(sz.scaled(176, 99, Qt.KeepAspectRatioByExpanding))
            img = r.read()
            if img.isNull():
                continue
            pm = QPixmap.fromImage(img).copy(0, 0, 176, 99)
            it = QListWidgetItem(QIcon(pm), "")
            it.setData(Qt.UserRole, p)
            it.setToolTip(Path(p).parent.parent.parent.name if "contents/images" in p else Path(p).name)
            self.wall_list.addItem(it)
            if p == cur:
                it.setSelected(True)
        self._fit_walls()

    def _fit_walls(self):
        n = self.wall_list.count()
        if not n:
            return
        per_row = max(1, (self.wall_list.viewport().width() or 760) // self.wall_list.gridSize().width())
        rows = min(3, (n + per_row - 1) // per_row)
        self.wall_list.setFixedHeight(rows * self.wall_list.gridSize().height() + 8)

    def browse_wallpaper(self):
        start = QStandardPaths.writableLocation(QStandardPaths.PicturesLocation)
        f, _ = QFileDialog.getOpenFileName(self, L("Hintergrundbild wählen", "Choose background"), start,
                                           L("Bilder", "Images") + " (*.jpg *.jpeg *.png *.webp *.bmp)")
        if f:
            self.set_wallpaper(f)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "wall_list"):
            self._fit_walls()

    def set_wallpaper(self, path):
        tool = which("plasma-apply-wallpaperimage")
        if not tool:
            QMessageBox.warning(self, WINDOW_TITLE, "plasma-apply-wallpaperimage " + L("nicht gefunden.", "not found."))
            return
        self.apply([tool, path])
        if QSettings(APP_ID, APP_ID).value("syncLockscreen", True, bool):
            set_lockscreen_wallpaper(path)
        for i in range(self.wall_list.count()):
            it = self.wall_list.item(i)
            it.setSelected(it.data(Qt.UserRole) == path)


# ── Updates ───────────────────────────────────────────────────────────────────

class UpdatePage(CategoryPage):
    native_count = 1

    def build_native(self):
        self.hero = QFrame()
        self.hero.setObjectName("hero")
        hl = QHBoxLayout(self.hero)
        hl.setContentsMargins(20, 18, 20, 18)
        hl.setSpacing(16)
        self.state_icon = QLabel()
        self.state_icon.setPixmap(theme_icon("system-software-update|update-none").pixmap(48, 48))
        hl.addWidget(self.state_icon)
        texts = QVBoxLayout()
        self.state = QLabel(L("Nach Updates suchen", "Check for updates"))
        self.state.setObjectName("big")
        self.state_sub = dim(self.last_update_text(), False)
        texts.addWidget(self.state)
        texts.addWidget(self.state_sub)
        hl.addLayout(texts, 1)
        self.check_btn = QPushButton(L("Nach Updates suchen", "Check for updates"))
        self.check_btn.setObjectName("accent")
        self.check_btn.clicked.connect(self.check)
        self.install_btn = QPushButton(L("Alle installieren", "Install all"))
        self.install_btn.setObjectName("accent")
        self.install_btn.clicked.connect(self.install)
        self.install_btn.hide()
        hl.addWidget(self.check_btn)
        hl.addWidget(self.install_btn)
        self.add(self.hero)
        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(4)
        self.list_box.setContentsMargins(0, 0, 0, 0)
        holder = QWidget()
        holder.setLayout(self.list_box)
        self.add(holder)
        self.add(h2(L("Weitere Optionen", "More options")))
        hist = Card("view-history|document-open-recent", L("Updateverlauf", "Update history"),
                    L("Die letzten installierten Pakete", "Recently installed packages"), clickable=True)
        hist.clicked.connect(self.show_history)
        self.add(hist)
        if which("pamac-manager", "octopi", "plasma-discover"):
            store = Card("system-software-install|plasma-discover", L("Software verwalten", "Manage software"),
                         L("Programme suchen, installieren und entfernen", "Find, install and remove apps"), clickable=True)
            store.clicked.connect(lambda: run_detached([which("pamac-manager", "octopi", "plasma-discover")]))
            self.add(store)
        if self.win.cfg_auto_check:
            QTimer.singleShot(300, self.check)

    @staticmethod
    def last_update_text():
        try:
            with open("/var/log/pacman.log", "rb") as f:
                f.seek(0, 2)
                size = f.tell()
                f.seek(max(0, size - 400_000))
                data = f.read().decode(errors="replace")
            hits = re.findall(r"^\[([^\]]+)\] \[PACMAN\] starting full system upgrade", data, re.M)
            if hits:
                stamp = hits[-1].replace("T", " ")[:16]
                return L(f"Zuletzt aktualisiert: {stamp}", f"Last updated: {stamp}")
        except OSError:
            pass
        return L("Hält CachyOS mit den neuesten Paketen aktuell", "Keeps CachyOS up to date with the latest packages")

    def check(self):
        self.check_btn.setEnabled(False)
        self.state.setText(L("Suche nach Updates …", "Checking for updates …"))
        _clear_layout(self.list_box)
        self.repo_updates, self.aur_updates = [], []
        tool = which("checkupdates")
        if tool:
            background([tool], self._repo_done, 180)
        else:
            background(["pacman", "-Qu"], self._repo_done, 60)

    def _repo_done(self, code, out, err):
        self.repo_updates = [l.split() for l in out.splitlines() if " -> " in l]
        helper = which("paru", "yay")
        if helper:
            background([helper, "-Qua"], self._aur_done, 180)
        else:
            self._aur_done(1, "", "")

    def _aur_done(self, code, out, err):
        self.aur_updates = [l.split() for l in out.splitlines() if " -> " in l]
        self.check_btn.setEnabled(True)
        total = len(self.repo_updates) + len(self.aur_updates)
        if not total:
            self.state.setText(L("Sie sind auf dem neuesten Stand", "You're up to date"))
            self.state_icon.setPixmap(theme_icon("security-high|checkmark|emblem-ok").pixmap(48, 48))
            self.install_btn.hide()
            self.check_btn.show()
            self.state_sub.setText(self.last_update_text())
            return
        self.state.setText(L(f"{total} Updates verfügbar", f"{total} updates available"))
        self.state_icon.setPixmap(theme_icon("system-software-update|update-high").pixmap(48, 48))
        self.install_btn.show()
        self.check_btn.hide()
        important = [u for u in self.repo_updates if re.match(r"^(linux(-cachyos)?|nvidia|mesa|systemd|glibc|plasma-|kwin|qt6-base)", u[0])]
        self.state_sub.setText(L(f"{len(self.repo_updates)} aus den Paketquellen, {len(self.aur_updates)} aus dem AUR",
                                 f"{len(self.repo_updates)} from repositories, {len(self.aur_updates)} from the AUR")
                               + (L(f" · {len(important)} wichtige (Kernel/Treiber/Desktop)", f" · {len(important)} important")
                                  if important else ""))
        shown = 0
        for src, items in ((L("Paketquellen", "Repositories"), self.repo_updates), ("AUR", self.aur_updates)):
            for u in items:
                if shown >= 200:
                    break
                name, old, new = u[0], u[1] if len(u) > 1 else "", u[3] if len(u) > 3 else ""
                tag = QLabel(src)
                tag.setObjectName("dim")
                self.list_box.addWidget(Card("package-x-generic|application-x-archive", name, f"{old} → {new}", tag))
                shown += 1

    def install(self):
        helper = which("paru", "yay")
        cmd = f"{helper} -Syu" if helper else "sudo pacman -Syu"
        msg = L("Fertig – Fenster mit Enter schließen", "Done – press Enter to close")
        script = f'{cmd}; echo; read -p "{msg} "'
        term = which("konsole")
        run_detached([term or "xterm", "-e", "bash", "-c", script])
        self.state.setText(L("Updates werden im Terminal installiert …", "Installing updates in the terminal …"))
        self.state_sub.setText(L("Danach hier erneut nach Updates suchen.", "Check again here when it's done."))
        self.install_btn.hide()
        self.check_btn.show()

    def show_history(self):
        try:
            with open("/var/log/pacman.log", "rb") as f:
                f.seek(0, 2)
                f.seek(max(0, f.tell() - 300_000))
                data = f.read().decode(errors="replace")
        except OSError:
            data = ""
        lines = [l for l in data.splitlines() if "[ALPM] upgraded" in l or "[ALPM] installed" in l][-150:]
        dlg = QDialog(self)
        dlg.setWindowTitle(L("Updateverlauf", "Update history"))
        dlg.resize(720, 520)
        lay = QVBoxLayout(dlg)
        lst = QListWidget()
        for l in reversed(lines):
            m = re.match(r"^\[([^\]]+)\] \[ALPM\] (upgraded|installed) (\S+) \((.*)\)", l)
            if m:
                stamp, kind, name, ver = m.groups()
                lst.addItem(f"{stamp.replace('T', ' ')[:16]}   {name}   {ver}")
        if not lst.count():
            lst.addItem(L("Kein Verlauf gefunden.", "No history found."))
        lay.addWidget(lst)
        close = QPushButton(L("Schließen", "Close"))
        close.clicked.connect(dlg.accept)
        lay.addWidget(close, 0, Qt.AlignRight)
        dlg.exec()


# ── Gaming ────────────────────────────────────────────────────────────────────

class GamingPage(CategoryPage):
    native_count = 1

    def build_native(self):
        info = SystemInfo.get()
        self.add(h2(L("Grafik", "Graphics")))
        self.add(Card("video-display|preferences-desktop-display", info.get("gpu", L("Grafikkarte", "Graphics card")),
                      " · ".join(x for x in (info.get("gpu_mem", ""), info.get("gpu_driver", "")) if x)))
        if which("nvidia-settings"):
            c = Card("nvidia|preferences-desktop-display", L("NVIDIA-Einstellungen", "NVIDIA settings"),
                     L("Treiber- und Grafikoptionen", "Driver and graphics options"), clickable=True)
            c.clicked.connect(lambda: run_detached(["nvidia-settings"]))
            self.add(c)
        if which("steam"):
            c = Card("input-gaming", "Steam", L("Spielebibliothek öffnen", "Open game library"), clickable=True)
            c.clicked.connect(lambda: run_detached(["steam"]))
            self.add(c)
        c = Card("video-display", L("Bildwiederholrate und Auflösung", "Refresh rate & resolution"),
                 L("Unter System → Bildschirm", "Under System → Display"), clickable=True)
        c.clicked.connect(lambda: self.win.show_category("system"))
        self.add(c)


# ── KDE-Konfiguration lesen/schreiben ─────────────────────────────────────────

KWRITE = which("kwriteconfig6", "kwriteconfig5")
KREAD = which("kreadconfig6", "kreadconfig5")


def kread(file, groups, key, default=""):
    if not KREAD:
        return str(default)
    cmd = [KREAD, "--file", file]
    for g in groups:
        cmd += ["--group", g]
    cmd += ["--key", key, "--default", str(default)]
    code, out, _ = run(cmd, 5)
    return out.strip() if code == 0 else str(default)


def kbool(file, groups, key, default=False):
    return kread(file, groups, key, "true" if default else "false").lower() in ("true", "1", "yes")


def kint(file, groups, key, default=0):
    try:
        return int(float(kread(file, groups, key, default)))
    except ValueError:
        return default


def kwrite(file, groups, key, value):
    """Wert schreiben und Plasma benachrichtigen (--notify) – None löscht den Eintrag."""
    if not KWRITE:
        return False
    cmd = [KWRITE, "--notify", "--file", file]
    for g in groups:
        cmd += ["--group", g]
    cmd += ["--key", key]
    if value is None:
        cmd += ["--delete"]
    elif isinstance(value, bool):
        cmd += ["--type", "bool", "true" if value else "false"]
    else:
        cmd += [str(value)]
    return run(cmd, 5)[0] == 0


def busctl(*args, timeout=10):
    return run(["busctl", "--user", *args], timeout)


def kwin_reconfigure():
    busctl("call", "org.kde.KWin", "/KWin", "org.kde.KWin", "reconfigure")


def kwin_effect(name, on):
    busctl("call", "org.kde.KWin", "/Effects", "org.kde.kwin.Effects", "loadEffect" if on else "unloadEffect", "s", name)


def bus_value(text):
    """Ausgabe von busctl get-property ('b true', 'd 0.5', 's \"Name\"') → Python-Wert."""
    text = text.strip()
    if not text or " " not in text:
        return None
    t, v = text.split(" ", 1)
    if t == "b":
        return v == "true"
    if t in ("d",):
        return float(v)
    if t in ("i", "u", "x", "t", "y", "n", "q"):
        return int(v)
    if t == "s":
        return json.loads(v) if v.startswith('"') else v
    return v


# ── Aufklappbare Karten (wie die „Expander“ in Windows 11) ────────────────────

class ClickArea(QWidget):
    clicked = Signal()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(e)


class Expander(QFrame):
    def __init__(self, icon, title, subtitle="", summary="", expanded=False, right=None):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        head = ClickArea()
        head.setObjectName("exphead")
        head.setAttribute(Qt.WA_StyledBackground, True)
        head.setCursor(Qt.PointingHandCursor)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(16, 12, 14, 12)
        hl.setSpacing(14)
        ic = QLabel()
        ic.setPixmap((icon if isinstance(icon, QIcon) else theme_icon(icon, "preferences-system")).pixmap(24, 24))
        ic.setFixedSize(26, 26)
        hl.addWidget(ic)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(QLabel(title))
        self.sub = QLabel(subtitle)
        self.sub.setObjectName("sub")
        self.sub.setWordWrap(True)
        self.sub.setVisible(bool(subtitle))
        texts.addWidget(self.sub)
        hl.addLayout(texts, 1)
        self.summary = dim(summary, False)
        hl.addWidget(self.summary)
        if right is not None:
            hl.addWidget(right)
        self.chev = QLabel()
        self.chev.setObjectName("dim")
        hl.addWidget(self.chev)
        head.clicked.connect(self.toggle)
        lay.addWidget(head)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 0, 0)
        self.body_lay.setSpacing(0)
        lay.addWidget(self.body)
        self.expanded = expanded
        self.body.setVisible(expanded)
        self._chev()
        self.search_text = f"{title} {subtitle}".lower()

    def _chev(self):
        self.chev.setText("▴" if self.expanded else "▾")

    def toggle(self):
        self.expanded = not self.expanded
        self.body.setVisible(self.expanded)
        self._chev()

    def set_summary(self, text):
        self.summary.setText(text)

    def add_row(self, title, widget=None, subtitle=""):
        sep = QFrame()
        sep.setObjectName("sep")
        self.body_lay.addWidget(sep)
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(56, 10, 16, 10)
        rl.setSpacing(12)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        lab = QLabel(title)
        lab.setWordWrap(True)
        texts.addWidget(lab)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("sub")
            s.setWordWrap(True)
            texts.addWidget(s)
        rl.addLayout(texts, 1)
        if widget is not None:
            if isinstance(widget, QWidget):
                rl.addWidget(widget)
            else:
                rl.addLayout(widget)
        self.body_lay.addWidget(row)
        return row


def toggle(checked, on_change, labels=True):
    t = Toggle((L("Ein", "On") if checked else L("Aus", "Off")) if labels else "")
    t.setChecked(checked)

    def changed(v):
        if labels:
            t.setText(L("Ein", "On") if v else L("Aus", "Off"))
            t.updateGeometry()
        on_change(v)
    t.toggled.connect(changed)
    return t


def slider(minimum, maximum, value, on_change, fmt=str, width=220, delay=150):
    box = QHBoxLayout()
    s = QSlider(Qt.Horizontal)
    s.setRange(minimum, maximum)
    s.setValue(value)
    s.setFixedWidth(width)
    lab = QLabel(fmt(value))
    lab.setMinimumWidth(56)
    timer = QTimer(s)
    timer.setSingleShot(True)
    timer.setInterval(delay)
    timer.timeout.connect(lambda: on_change(s.value()))
    s.valueChanged.connect(lambda v: (lab.setText(fmt(v)), timer.start()))
    box.addWidget(s)
    box.addWidget(lab)
    box.slider = s
    return box


def combo(items, current, on_change, width=None):
    c = QComboBox()
    for value, label in items:
        c.addItem(label, value)
    idx = c.findData(current)
    c.setCurrentIndex(idx if idx >= 0 else 0)
    if width:
        c.setMinimumWidth(width)
    c.currentIndexChanged.connect(lambda _=0: on_change(c.currentData()))
    return c


def minutes_items(values, never=True):
    items = [(0, L("Nie", "Never"))] if never else []
    for m in values:
        items.append((m, L(f"{m} Minuten", f"{m} minutes") if m < 60 else L(f"{m // 60} Stunde{'n' if m >= 120 else ''}",
                                                                              f"{m // 60} hour{'s' if m >= 120 else ''}")))
    return items


# ── Maus, Touchpad, Tastatur ──────────────────────────────────────────────────

KWIN_DEV = "org.kde.KWin.InputDevice"


def input_devices():
    code, out, _ = busctl("get-property", "org.kde.KWin", "/org/kde/KWin/InputDevice",
                          "org.kde.KWin.InputDeviceManager", "devicesSysNames")
    devices = []
    for sys_name in re.findall(r'"([^"]+)"', out if code == 0 else ""):
        path = f"/org/kde/KWin/InputDevice/{sys_name}"
        props = ["name", "pointer", "touchpad", "keyboard", "pointerAcceleration", "pointerAccelerationProfileFlat",
                 "naturalScroll", "leftHanded", "scrollFactor", "tapToClick", "disableWhileTyping",
                 "supportsPointerAcceleration", "supportsNaturalScroll", "supportsLeftHanded", "supportsDisableWhileTyping"]
        code, out, _ = busctl("get-property", "org.kde.KWin", path, KWIN_DEV, *props)
        if code != 0:
            continue
        values = [bus_value(l) for l in out.splitlines()]
        d = dict(zip(props, values))
        d["path"] = path
        devices.append(d)
    return devices


def set_device(path, prop, typ, value):
    v = ("true" if value else "false") if typ == "b" else str(value)
    busctl("set-property", "org.kde.KWin", path, KWIN_DEV, prop, typ, v)


class InputSection(QWidget):
    def __init__(self, win):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        devices = input_devices()
        mice = [d for d in devices if d.get("pointer") and not d.get("touchpad") and d.get("supportsPointerAcceleration")]
        pads = [d for d in devices if d.get("touchpad")]
        seen = set()
        for d in mice + pads:
            name = d.get("name") or "?"
            if name in seen:
                continue
            seen.add(name)
            pad = bool(d.get("touchpad"))
            e = Expander("input-touchpad" if pad else "input-mouse", "Touchpad" if pad else L("Maus", "Mouse"), name)
            path = d["path"]
            acc = int(round((d.get("pointerAcceleration") or 0) * 100))
            e.add_row(L("Zeigergeschwindigkeit", "Pointer speed"),
                      slider(-100, 100, acc, lambda v, p=path: set_device(p, "pointerAcceleration", "d", v / 100),
                             fmt=lambda v: f"{v:+d}" if v else "0"))
            e.add_row(L("Zeigerbeschleunigung", "Enhance pointer precision"),
                      toggle(not d.get("pointerAccelerationProfileFlat"),
                             lambda on, p=path: (set_device(p, "pointerAccelerationProfileFlat", "b", not on),
                                                 set_device(p, "pointerAccelerationProfileAdaptive", "b", on))),
                      L("Aus = jede Bewegung gleich weit (gut für Spiele)", "Off = consistent movement (good for games)"))
            sf = d.get("scrollFactor") or 1.0
            e.add_row(L("Scrollgeschwindigkeit", "Scroll speed"),
                      slider(10, 300, int(round(sf * 100)), lambda v, p=path: set_device(p, "scrollFactor", "d", v / 100),
                             fmt=lambda v: f"{v / 100:.1f}×".replace(".", "," if GERMAN else ".")))
            if d.get("supportsNaturalScroll"):
                e.add_row(L("Natürliches Scrollen", "Natural scrolling"),
                          toggle(bool(d.get("naturalScroll")), lambda on, p=path: set_device(p, "naturalScroll", "b", on)),
                          L("Inhalt folgt den Fingern wie am Handy", "Content follows your fingers like on a phone"))
            if d.get("supportsLeftHanded"):
                e.add_row(L("Primäre Maustaste rechts (Linkshänder)", "Primary button on the right (left-handed)"),
                          toggle(bool(d.get("leftHanded")), lambda on, p=path: set_device(p, "leftHanded", "b", on)))
            if pad:
                e.add_row(L("Tippen zum Klicken", "Tap to click"),
                          toggle(bool(d.get("tapToClick")), lambda on, p=path: set_device(p, "tapToClick", "b", on)))
                if d.get("supportsDisableWhileTyping"):
                    e.add_row(L("Beim Tippen deaktivieren", "Disable while typing"),
                              toggle(bool(d.get("disableWhileTyping")), lambda on, p=path: set_device(p, "disableWhileTyping", "b", on)))
            lay.addWidget(e)
        if not seen:
            lay.addWidget(Card("input-mouse", L("Maus", "Mouse"),
                               L("Geräte konnten nicht über KWin gelesen werden – „Maus“ unten verwenden.",
                                 "Couldn't read devices from KWin – use “Mouse” below.")))

        # Tastatur
        kb = Expander("input-keyboard", L("Tastatur", "Keyboard"), L("NumLock, Tastenwiederholung", "Num Lock, key repeat"))
        f, g = "kcminputrc", ["Keyboard"]
        kb.add_row(L("NumLock beim Start", "Num Lock at startup"),
                   combo([(0, L("Einschalten", "Turn on")), (1, L("Ausschalten", "Turn off")), (2, L("Nicht ändern", "Leave unchanged"))],
                         kint(f, g, "NumLock", 2), lambda v: kwrite(f, g, "NumLock", v)),
                   L("Gilt ab der nächsten Anmeldung", "Applies from the next login"))
        rep = kread(f, g, "KeyRepeat", "repeat")
        kb.add_row(L("Tastenwiederholung", "Key repeat"),
                   toggle(rep == "repeat", lambda on: kwrite(f, g, "KeyRepeat", "repeat" if on else "nothing")))
        kb.add_row(L("Verzögerung bis zur Wiederholung", "Repeat delay"),
                   slider(100, 1000, kint(f, g, "RepeatDelay", 600), lambda v: kwrite(f, g, "RepeatDelay", v),
                          fmt=lambda v: f"{v} ms"))
        try:
            rate = int(float(kread(f, g, "RepeatRate", "25")))
        except ValueError:
            rate = 25
        kb.add_row(L("Wiederholrate", "Repeat rate"),
                   slider(5, 60, rate, lambda v: kwrite(f, g, "RepeatRate", v), fmt=lambda v: L(f"{v}/s", f"{v}/s")))
        lay.addWidget(kb)


# ── Nachtlicht, Benachrichtigungen, Energie ───────────────────────────────────

def hhmm_to_qtime(text, default):
    from PySide6.QtCore import QTime
    t = QTime.fromString(text.zfill(4), "HHmm")
    return t if t.isValid() else QTime.fromString(default, "HHmm")


def night_light_expander():
    from PySide6.QtWidgets import QTimeEdit
    f, g = "kwinrc", ["NightColor"]

    def w(key, value):
        kwrite(f, g, key, value)
        kwin_reconfigure()
    active = kbool(f, g, "Active", False)
    e = Expander("redshift-status-on|weather-clear-night", L("Nachtlicht", "Night light"),
                 L("Wärmere Farben, die beim Einschlafen helfen", "Warmer colors to help you sleep"),
                 right=toggle(active, lambda on: w("Active", on)))
    e.add_row(L("Stärke (Farbtemperatur)", "Strength (color temperature)"),
              slider(-6500, -1900, -kint(f, g, "NightTemperature", 4500), lambda v: w("NightTemperature", -v),
                     fmt=lambda v: f"{-v} K"),
              L("Weiter rechts = wärmer", "Further right = warmer"))
    mode = kread(f, g, "Mode", "Automatic")
    e.add_row(L("Zeitplan", "Schedule"),
              combo([("Automatic", L("Sonnenuntergang bis Sonnenaufgang", "Sunset to sunrise")),
                     ("Times", L("Feste Uhrzeiten", "Set hours")), ("Constant", L("Immer an", "Always on"))],
                    mode if mode in ("Automatic", "Times", "Constant") else "Automatic", lambda v: w("Mode", v)))
    row = QHBoxLayout()
    on_t = QTimeEdit(hhmm_to_qtime(kread(f, g, "EveningBeginFixed", "2000"), "2000"))
    off_t = QTimeEdit(hhmm_to_qtime(kread(f, g, "MorningBeginFixed", "0600"), "0600"))
    for t in (on_t, off_t):
        t.setDisplayFormat("HH:mm")
    on_t.timeChanged.connect(lambda t: w("EveningBeginFixed", t.toString("HHmm")))
    off_t.timeChanged.connect(lambda t: w("MorningBeginFixed", t.toString("HHmm")))
    row.addWidget(QLabel(L("Ein", "On")))
    row.addWidget(on_t)
    row.addSpacing(12)
    row.addWidget(QLabel(L("Aus", "Off")))
    row.addWidget(off_t)
    e.add_row(L("Feste Uhrzeiten", "Set hours"), row, L("Nur bei Zeitplan „Feste Uhrzeiten“", "Only with “Set hours”"))
    return e


def notifications_expander():
    f = "plasmanotifyrc"
    until = kread(f, ["DoNotDisturb"], "Until", "")
    dnd = bool(until) and until > __import__("datetime").datetime.now().isoformat()

    def set_dnd(on):
        kwrite(f, ["DoNotDisturb"], "Until", "2099-12-31T23:59:59" if on else None)
    e = Expander("preferences-desktop-notification", L("Benachrichtigungen", "Notifications"),
                 L("Meldungen von Apps und System", "Alerts from apps and system"))
    e.add_row(L("Nicht stören", "Do not disturb"), toggle(dnd, set_dnd),
              L("Benachrichtigungen werden nur still gesammelt", "Notifications are only collected silently"))
    e.add_row(L("Im Vollbild nicht stören", "Don't disturb in full screen"),
              toggle(kbool(f, ["DoNotDisturb"], "WhenFullscreen", True), lambda on: kwrite(f, ["DoNotDisturb"], "WhenFullscreen", on)),
              L("Z. B. bei Spielen und Videos", "E.g. in games and videos"))
    e.add_row(L("Anzeigedauer", "Show notifications for"),
              combo([(3000, "3 s"), (5000, "5 s"), (7000, "7 s"), (10000, "10 s"), (20000, "20 s"), (30000, "30 s")],
                    kint(f, ["Notifications"], "PopupTimeout", 5000), lambda v: kwrite(f, ["Notifications"], "PopupTimeout", v)))
    e.add_row(L("Position", "Position"),
              combo([("CloseToWidget", L("Beim Benachrichtigungssymbol", "Near the notification icon")),
                     ("BottomRight", L("Unten rechts", "Bottom right")), ("TopRight", L("Oben rechts", "Top right")),
                     ("TopCenter", L("Oben Mitte", "Top center")), ("BottomLeft", L("Unten links", "Bottom left")),
                     ("TopLeft", L("Oben links", "Top left"))],
                    kread(f, ["Notifications"], "PopupPosition", "CloseToWidget"),
                    lambda v: kwrite(f, ["Notifications"], "PopupPosition", v)))
    e.add_row(L("Unwichtige Benachrichtigungen anzeigen", "Show low-priority notifications"),
              toggle(kbool(f, ["Notifications"], "LowPriorityPopups", True), lambda on: kwrite(f, ["Notifications"], "LowPriorityPopups", on)))
    return e


def power_expander():
    f = "powerdevilrc"

    def refresh():
        busctl("call", "org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
               "org.kde.Solid.PowerManagement", "refreshStatus")

    def set_display(minutes):
        kwrite(f, ["AC", "Display"], "TurnOffDisplayWhenIdle", minutes > 0)
        if minutes > 0:
            kwrite(f, ["AC", "Display"], "TurnOffDisplayIdleTimeoutSec", minutes * 60)
        refresh()

    def set_suspend(minutes):
        kwrite(f, ["AC", "SuspendAndShutdown"], "AutoSuspendAction", 1 if minutes > 0 else 0)
        if minutes > 0:
            kwrite(f, ["AC", "SuspendAndShutdown"], "AutoSuspendIdleTimeoutSec", minutes * 60)
        refresh()

    def set_dim(minutes):
        kwrite(f, ["AC", "Display"], "DimDisplayWhenIdle", minutes > 0)
        if minutes > 0:
            kwrite(f, ["AC", "Display"], "DimDisplayIdleTimeoutSec", minutes * 60)
        refresh()
    e = Expander("preferences-system-power-management", L("Energie und Standby", "Power & sleep"),
                 L("Bildschirm aus, Standby, Energiemodus", "Screen off, sleep, power mode"))
    disp = kint(f, ["AC", "Display"], "TurnOffDisplayIdleTimeoutSec", 600) // 60 if kbool(f, ["AC", "Display"], "TurnOffDisplayWhenIdle", True) else 0
    dim_m = kint(f, ["AC", "Display"], "DimDisplayIdleTimeoutSec", 300) // 60 if kbool(f, ["AC", "Display"], "DimDisplayWhenIdle", True) else 0
    susp = kint(f, ["AC", "SuspendAndShutdown"], "AutoSuspendIdleTimeoutSec", 900) // 60 \
        if kint(f, ["AC", "SuspendAndShutdown"], "AutoSuspendAction", 1) else 0
    steps = [1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 120, 180, 300]

    def items(cur):
        it = minutes_items(steps)
        if cur and cur not in steps:
            it.append((cur, L(f"{cur} Minuten", f"{cur} minutes")))
        return it
    e.add_row(L("Bildschirm abdunkeln nach", "Dim screen after"), combo(items(dim_m), dim_m, set_dim))
    e.add_row(L("Bildschirm ausschalten nach", "Turn off screen after"), combo(items(disp), disp, set_display))
    e.add_row(L("Standbymodus nach", "Put the PC to sleep after"), combo(items(susp), susp, set_suspend))
    ppc = which("powerprofilesctl")
    if ppc:
        code, out, _ = run([ppc, "list"], 5)
        profiles = re.findall(r"^\s*\*?\s*([a-z-]+):\s*$", out, re.M)
        cur = run([ppc, "get"], 5)[1].strip()
        names = {"performance": L("Höchstleistung", "Best performance"), "balanced": L("Ausbalanciert", "Balanced"),
                 "power-saver": L("Energiesparmodus", "Power saver")}
        if profiles:
            e.add_row(L("Energiemodus", "Power mode"),
                      combo([(p, names.get(p, p)) for p in profiles], cur, lambda v: background([ppc, "set", v], lambda *a: None)))
    return e


# ── Neo11-Symbole (Varianten des Icon-Themes) ────────────────────────────────

NEO11_ICONS_CONF = Path.home() / ".config/neo11-icons.conf"
NEO11_ICONS_APPLY = Path.home() / ".local/share/neo11-icons/tools/apply.sh"
NEO11_ICONS_DEFAULTS = {"STIL": "farbe", "SEITE": "farbig", "MEDIEN": "neonote", "GROESSE": "90"}


def neo11_icons_conf():
    conf = dict(NEO11_ICONS_DEFAULTS)
    try:
        for line in NEO11_ICONS_CONF.read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                conf[k.strip()] = v.strip()
    except OSError:
        pass
    return conf


def neo11_icons_widgets():
    """Expander „Neo11-Symbole“: Farbe/Silber, Dateitypen, Musik/Video, Größe."""
    if not NEO11_ICONS_APPLY.exists():
        gh = QPushButton(L("Auf GitHub ansehen", "View on GitHub"))
        gh.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/RembrandtZ4/Neo11-Icons")))
        return [Card("preferences-desktop-icons|preferences-desktop-theme", L("Neo11-Symbole", "Neo11 icons"),
                     L("Nicht installiert oder zu alt – im Ordner Neo11-Icons einmal ./install.sh ausführen",
                       "Not installed or too old – run ./install.sh once in the Neo11-Icons folder"), gh)]
    conf = neo11_icons_conf()
    status = QLabel("")
    status.setObjectName("sub")
    proc = {"p": None}

    def save_and_apply(key, value):
        conf[key] = str(value)
        try:
            NEO11_ICONS_CONF.parent.mkdir(parents=True, exist_ok=True)
            NEO11_ICONS_CONF.write_text("".join(f"{k}={conf[k]}\n" for k in ("STIL", "SEITE", "MEDIEN", "GROESSE")))
        except OSError:
            return
        status.setText(L("Wird angewendet …", "Applying …"))
        p = QProcess()
        p.finished.connect(lambda *_: status.setText(
            L("Fertig – geöffnete Programme zeigen die neuen Symbole nach einem Neustart.",
              "Done – open apps show the new icons after a restart.")))
        p.start("bash", [str(NEO11_ICONS_APPLY)])
        proc["p"] = p   # Referenz halten, solange der Vorgang läuft

    active = kread("kdeglobals", ["Icons"], "Theme", "") == "Neo11-Silber"
    e = Expander("preferences-desktop-icons|preferences-desktop-theme", L("Neo11-Symbole", "Neo11 icons"),
                 L("Farbige oder silberne Ordner und Dateitypen, Musik und Video im NeoNote-Stil",
                   "Colored or silver folders and file types, music and video in NeoNote style"))
    e.add_row(L("Stil", "Style"),
              combo([("farbe", L("Farbig – Ordner gelb, Dateitypen bunt, Programme silbern", "Colored – yellow folders, colorful file types, silver apps")),
                     ("silber", L("Alles silbern", "Everything silver"))],
                    conf["STIL"], lambda v: save_and_apply("STIL", v)))
    e.add_row(L("Dateitypen", "File types"),
              combo([("farbig", L("Farbiges Blatt mit weißem Motiv", "Colored sheet with white emblem")),
                     ("gross", L("Silbernes Blatt, großes farbiges Motiv", "Silver sheet, large colored emblem")),
                     ("klein", L("Silbernes Blatt, kleines Motiv", "Silver sheet, small emblem"))],
                    conf["SEITE"], lambda v: save_and_apply("SEITE", v)),
              L("Gilt nur beim farbigen Stil", "Only with the colored style"))
    e.add_row(L("Musik und Video", "Music and video"),
              combo([("neonote", L("Wie NeoNote – Neon-Note mit Formatkürzel (MP3, MKV …)", "Like NeoNote – neon note with format label (MP3, MKV …)")),
                     ("normal", L("Wie die anderen Dateitypen", "Like the other file types"))],
                    conf["MEDIEN"], lambda v: save_and_apply("MEDIEN", v)),
              L("Gilt nur beim farbigen Stil", "Only with the colored style"))
    try:
        size = int(conf["GROESSE"])
    except ValueError:
        size = 90
    e.add_row(L("Symbolgröße", "Icon size"),
              slider(60, 100, size, lambda v: save_and_apply("GROESSE", v), fmt=lambda v: f"{v} %", delay=800),
              L("Wie viel der Fläche die Motive füllen", "How much of the area the glyphs fill"))
    e.add_row(L("Status", "Status"), status,
              "" if active else L("Hinweis: Das Symbol-Design „Neo11 Silber“ ist gerade nicht aktiv (Farben & Design ▸ Symbole).",
                                    "Note: the icon theme “Neo11 Silber” is not active right now (Colors & Themes ▸ Icons)."))
    return [e]


# ── Taskleiste (Plasma-Leiste + Neo11 Taskleiste) ─────────────────────────────

NEO11_TASKBAR = "de.rembrandtz4.neo11taskbar"
NEO11_TASKBAR_DEFAULTS = {
    "alignment": 0, "iconSize": 24, "buttonSize": 40, "spacing": 4, "hoverRadius": 5, "hoverStrength": 8,
    "indicatorStyle": 0, "indicatorAccent": False, "showThumbnails": True, "showToolTips": True,
    "groupWindows": True, "minimizeActive": True, "middleClickAction": 0, "onlyCurrentDesktop": True,
}
# Die Leiste mit der Neo11 Taskleiste – sonst die untere – sonst die erste
JS_PANEL = ('var P = panels().filter(function (p) { return p.widgets("%s").length > 0; })[0]'
            ' || panels().filter(function (p) { return p.location == "bottom"; })[0] || panels()[0];' % NEO11_TASKBAR)


def plasma_eval(js, timeout=10):
    """Plasma-Skript in der laufenden Arbeitsfläche ausführen, Ausgabe von print() zurückgeben."""
    code, out, _ = busctl("--json=short", "call", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell",
                          "evaluateScript", "s", js, timeout=timeout)
    if code != 0:
        return None
    try:
        return json.loads(out)["data"][0]
    except (ValueError, KeyError, IndexError):
        return None


def panel_state():
    js = JS_PANEL + """
if (!P) { print("{}"); } else {
  var r = {height: P.height, floating: P.floating, hiding: P.hiding, opacity: P.opacity,
           lengthMode: P.lengthMode, location: P.location, taskbar: null};
  var w = P.widgets("%s")[0];
  if (w) {
    w.currentConfigGroup = ["General"];
    var d = %s;
    r.taskbar = {};
    for (var k in d) { r.taskbar[k] = w.readConfig(k, d[k]); }
  }
  print(JSON.stringify(r));
}""" % (NEO11_TASKBAR, json.dumps(NEO11_TASKBAR_DEFAULTS))
    out = plasma_eval(js)
    try:
        return json.loads(out) if out else None
    except ValueError:
        return None


def set_panel(prop, value):
    plasma_eval(JS_PANEL + "if (P) { P.%s = %s; }" % (prop, json.dumps(value)))


def set_taskbar(key, value):
    plasma_eval(JS_PANEL + """
if (P) { P.widgets("%s").forEach(function (w) {
  w.currentConfigGroup = ["General"]; w.writeConfig("%s", %s); w.reloadConfig(); }); }""" % (NEO11_TASKBAR, key, json.dumps(value)))


def restart_plasmashell():
    """Plasma neu starten (so wie install-plasma.sh – auch wenn der Dienst sein Startlimit erreicht hat)."""
    run(["systemctl", "--user", "reset-failed", "plasma-plasmashell.service"], 5)
    run_detached(["setsid", "-f", "plasmashell", "--replace"])


def clear_plasma_svg_cache():
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    for pattern in ("ksvg-elements*", "plasma_theme_*.kcache", "plasma-svgelements*"):
        for p in cache.glob(pattern):
            try:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
            except OSError:
                pass


# Rahmenteile des Leistenhintergrunds, deren Deckkraft wir ändern
PANEL_FRAME_IDS = {"center", "top", "bottom", "left", "right", "topleft", "topright", "bottomleft", "bottomright"}


def panel_theme_files():
    """Leistenhintergrund des aktiven Plasma-Stils – nur wenn er im eigenen Ordner liegt (dort dürfen wir schreiben)."""
    name = kread("plasmarc", ["Theme"], "name", "default")
    base = Path.home() / ".local/share/plasma/desktoptheme" / name
    files = [base / sub / "panel-background.svgz" for sub in ("widgets", "translucent/widgets")]
    files += [f.with_suffix(".svg") for f in files]
    return name, [f for f in files if f.is_file()]


def _read_svg(path):
    import gzip
    data = path.read_bytes()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def panel_opacity_percent():
    """Aktuelle Deckkraft des Leistenhintergrunds in Prozent (aus dem Plasma-Stil gelesen)."""
    _, files = panel_theme_files()
    if not files:
        return None
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(_read_svg(files[-1]))
    except ET.ParseError:
        return None
    for g in root:
        if g.get("id") == "center":
            for child in g:
                m = re.search(r"opacity:\s*([0-9.]+)", child.get("style") or "")
                if m:
                    return round(float(m.group(1)) * 100)
            return 100
    return None


def set_panel_opacity_percent(pct):
    """Deckkraft der Rahmenteile im Plasma-Stil setzen (Sicherung *.neo-orig wird einmalig angelegt)."""
    import gzip
    import io
    import xml.etree.ElementTree as ET
    _, files = panel_theme_files()
    alpha = max(0.05, min(1.0, pct / 100))
    for path in files:
        backup = path.with_name(path.name + ".neo-orig")
        if not backup.exists():
            shutil.copy2(path, backup)
        raw = _read_svg(path)
        for _, (prefix, uri) in ET.iterparse(io.BytesIO(raw), events=("start-ns",)):
            ET.register_namespace(prefix, uri)
        ET.register_namespace("", "http://www.w3.org/2000/svg")  # <svg> ohne Präfix – sonst liest Qt es nicht
        root = ET.fromstring(raw)
        for el in root:
            eid = el.get("id") or ""
            targets = list(el) if eid in PANEL_FRAME_IDS else ([el] if eid == "thick-center" else [])
            for t in targets:
                style = t.get("style") or ""
                if "fill:none" in style.replace(" ", "") or t.get("fill") == "none":
                    continue
                if re.search(r"(^|;)\s*opacity:", style):
                    style = re.sub(r"((?:^|;)\s*opacity:)\s*[0-9.]+", r"\g<1>%.2f" % alpha, style)
                else:
                    style = (style + ";" if style else "") + "opacity:%.2f" % alpha
                t.set("style", style)
        out = ET.tostring(root, xml_declaration=True, encoding="UTF-8")
        path.write_bytes(gzip.compress(out) if path.suffix == ".svgz" else out)
    clear_plasma_svg_cache()
    return bool(files)


def taskbar_widgets(page):
    """Abschnitt „Taskleiste“ in Personalisierung: Leiste, Transparenz, Neo11 Taskleiste."""
    out = []
    st = panel_state()
    if not st:
        out.append(Card("preferences-desktop-panel|configure", L("Taskleiste", "Taskbar"),
                        L("Die Plasma-Arbeitsfläche ist gerade nicht erreichbar.", "The Plasma desktop can't be reached right now.")))
        return out

    # 1) Leiste
    e = Expander("preferences-desktop-panel|configure", L("Taskleistenverhalten", "Taskbar behaviors"),
                 L("Höhe, Position, automatisch ausblenden", "Height, position, auto-hide"))
    e.add_row(L("Höhe", "Height"),
              slider(28, 72, int(st.get("height") or 44), lambda v: set_panel("height", v), fmt=lambda v: f"{v} px", delay=300),
              L("Windows 11: 48 px", "Windows 11: 48 px"))
    e.add_row(L("Position am Bildschirm", "Position on screen"),
              combo([("bottom", L("Unten", "Bottom")), ("top", L("Oben", "Top")),
                     ("left", L("Links", "Left")), ("right", L("Rechts", "Right"))],
                    st.get("location") or "bottom", lambda v: set_panel("location", v)))
    e.add_row(L("Taskleiste automatisch ausblenden", "Automatically hide the taskbar"),
              combo([("none", L("Nie", "Never")), ("autohide", L("Immer", "Always")),
                     ("dodgewindows", L("Wenn Fenster sie verdecken", "When windows cover it")),
                     ("windowsgobelow", L("Fenster dürfen darüber liegen", "Windows can cover it"))],
                    st.get("hiding") or "none", lambda v: set_panel("hiding", v)))
    e.add_row(L("Schwebend", "Floating"), toggle(bool(st.get("floating")), lambda on: set_panel("floating", on)),
              L("Mit Abstand zum Bildschirmrand und runden Ecken", "With a gap to the screen edge and rounded corners"))
    e.add_row(L("Breite", "Width"),
              combo([("fill", L("Ganze Bildschirmbreite", "Full width")), ("fit", L("An Inhalt anpassen", "Fit content"))],
                    st.get("lengthMode") if st.get("lengthMode") in ("fill", "fit") else "fill",
                    lambda v: set_panel("lengthMode", v)))
    out.append(e)

    # 2) Transparenz
    t = Expander("preferences-desktop-effects|preferences-desktop-theme", L("Transparenz", "Transparency"),
                 L("Wie durchsichtig die Taskleiste ist", "How see-through the taskbar is"))
    t.add_row(L("Modus", "Mode"),
              combo([("adaptive", L("Automatisch – deckend, wenn ein Fenster maximiert ist", "Adaptive – opaque when a window is maximized")),
                     ("translucent", L("Immer durchsichtig", "Always translucent")),
                     ("opaque", L("Immer deckend", "Always opaque"))],
                    st.get("opacity") or "adaptive", lambda v: set_panel("opacity", v)))
    theme, files = panel_theme_files()
    cur = panel_opacity_percent()
    if files and cur is not None:
        row = slider(10, 100, 100 - cur, lambda v: None, fmt=lambda v: f"{v} %", width=200)
        apply_btn = QPushButton(L("Übernehmen", "Apply"))

        def apply_alpha():
            set_panel_opacity_percent(100 - row.slider.value())
            if st.get("opacity") == "opaque":
                set_panel("opacity", "translucent")
            restart_plasmashell()
        apply_btn.clicked.connect(apply_alpha)
        row.addWidget(apply_btn)
        # Werkseinstellung des Stils wiederherstellen
        if any(f.with_name(f.name + ".neo-orig").exists() for f in files):
            reset_btn = QPushButton(L("Zurücksetzen", "Reset"))

            def reset_alpha():
                for f in files:
                    b = f.with_name(f.name + ".neo-orig")
                    if b.exists():
                        shutil.copy2(b, f)
                clear_plasma_svg_cache()
                restart_plasmashell()
            reset_btn.clicked.connect(reset_alpha)
            row.addWidget(reset_btn)
        t.add_row(L("Durchsichtigkeit", "Transparency level"), row,
                  L(f"Ändert den Plasma-Stil „{theme}“. Beim Übernehmen lädt die Taskleiste kurz neu.",
                    f"Changes the Plasma style “{theme}”. The taskbar reloads briefly when applied."))
    else:
        t.add_row(L("Durchsichtigkeit", "Transparency level"), None,
                  L(f"Nur mit einem Plasma-Stil aus deinem Benutzerordner möglich (z. B. Neo11) – aktiv ist „{theme}“.",
                    f"Only possible with a Plasma style in your home folder (e.g. Neo11) – active is “{theme}”."))
    blur = kbool("kwinrc", ["Plugins"], "blurEnabled", True)

    def set_blur(on):
        kwrite("kwinrc", ["Plugins"], "blurEnabled", on)
        kwin_effect("blur", on)
    t.add_row(L("Unschärfe dahinter (Acryl-Effekt)", "Blur behind (acrylic effect)"), toggle(blur, set_blur),
              L("Der Hintergrund schimmert verschwommen durch – wie bei Windows 11",
                "The background shows through blurred – like Windows 11"))
    out.append(t)

    # 3) Neo11 Taskleiste
    tb = st.get("taskbar")
    if tb is None:
        gh = QPushButton(L("Auf GitHub ansehen", "View on GitHub"))
        gh.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/RembrandtZ4/Neo11-Taskbar")))
        out.append(Card("neo11taskbar|preferences-desktop-panel", L("Neo11 Taskleiste", "Neo11 Taskbar"),
                        L("Nicht in der Leiste – damit lassen sich Symbolgröße und Abstände frei einstellen",
                          "Not in the panel – it lets you freely set icon size and spacing"), gh))
        return out

    def g(k):
        v = tb.get(k, NEO11_TASKBAR_DEFAULTS[k])
        if isinstance(NEO11_TASKBAR_DEFAULTS[k], bool):
            return v if isinstance(v, bool) else str(v).lower() in ("true", "1")
        try:
            return int(v)
        except (TypeError, ValueError):
            return NEO11_TASKBAR_DEFAULTS[k]

    n = Expander("neo11taskbar|preferences-desktop-panel", L("Neo11 Taskleiste", "Neo11 Taskbar"),
                 L("Symbole, Abstände, Anzeige der laufenden Apps", "Icons, spacing, running apps"), expanded=True)
    n.add_row(L("Taskleistenausrichtung", "Taskbar alignment"),
              combo([(0, L("Links", "Left")), (1, L("Zentriert", "Center"))], g("alignment"),
                    lambda v: set_taskbar("alignment", v)))
    n.add_row(L("Symbolgröße", "Icon size"),
              slider(16, 48, g("iconSize"), lambda v: set_taskbar("iconSize", v), fmt=lambda v: f"{v} px", delay=250),
              L("Windows 11: 24 px", "Windows 11: 24 px"))
    n.add_row(L("Knopfgröße", "Button size"),
              slider(24, 64, g("buttonSize"), lambda v: set_taskbar("buttonSize", v), fmt=lambda v: f"{v} px", delay=250),
              L("Das Feld, das beim Drüberfahren aufleuchtet – nie größer als die Leiste",
                "The area that lights up on hover – never larger than the panel"))
    n.add_row(L("Abstand zwischen den Symbolen", "Spacing between icons"),
              slider(0, 16, g("spacing"), lambda v: set_taskbar("spacing", v), fmt=lambda v: f"{v} px", delay=250))
    n.add_row(L("Eckenrundung", "Corner radius"),
              slider(0, 12, g("hoverRadius"), lambda v: set_taskbar("hoverRadius", v), fmt=lambda v: f"{v} px", delay=250))
    n.add_row(L("Markierung laufender Apps", "Running app indicator"),
              combo([(0, L("Strich (wie Windows 11)", "Line (like Windows 11)")), (1, L("Punkt", "Dot")),
                     (2, L("Keine", "None"))], g("indicatorStyle"), lambda v: set_taskbar("indicatorStyle", v)))
    n.add_row(L("Markierung in Akzentfarbe", "Indicator in accent color"),
              toggle(g("indicatorAccent"), lambda on: set_taskbar("indicatorAccent", on)))
    n.add_row(L("Fenster derselben App zusammenfassen", "Combine windows of the same app"),
              toggle(g("groupWindows"), lambda on: set_taskbar("groupWindows", on)))
    n.add_row(L("Fenstervorschau beim Drüberfahren", "Window preview on hover"),
              toggle(g("showThumbnails"), lambda on: set_taskbar("showThumbnails", on)))
    n.add_row(L("Aktives Fenster per Klick minimieren", "Minimize the active window on click"),
              toggle(g("minimizeActive"), lambda on: set_taskbar("minimizeActive", on)))
    n.add_row(L("Mittlere Maustaste", "Middle mouse button"),
              combo([(0, L("Neues Fenster öffnen", "Open new window")), (1, L("Fenster schließen", "Close window")),
                     (2, L("Nichts tun", "Do nothing"))], g("middleClickAction"), lambda v: set_taskbar("middleClickAction", v)))
    n.add_row(L("Nur Fenster der aktuellen Arbeitsfläche", "Only windows on the current desktop"),
              toggle(g("onlyCurrentDesktop"), lambda on: set_taskbar("onlyCurrentDesktop", on)))
    out.append(n)
    return out


# ── Apps: Standard-Apps und Autostart ─────────────────────────────────────────

APP_DIRS = None


def app_dirs():
    global APP_DIRS
    if APP_DIRS is None:
        APP_DIRS = [Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation)) / "applications"]
        APP_DIRS += [Path(d) / "applications" for d in os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":") if d]
    return APP_DIRS


_APPS = None


def all_apps():
    """Alle sichtbaren Programme: Desktop-ID → (Name, Symbol, MIME-Typen)."""
    global _APPS
    if _APPS is not None:
        return _APPS
    apps = {}
    for d in app_dirs():
        if not d.is_dir():
            continue
        for f in d.glob("*.desktop"):
            if f.name in apps:
                continue
            cp = read_ini(str(f))
            if not cp.has_section("Desktop Entry"):
                continue
            e = cp["Desktop Entry"]
            if e.get("NoDisplay") == "true" or e.get("Hidden") == "true" or e.get("Type", "Application") != "Application":
                apps[f.name] = None
                continue
            name = (e.get("Name[de]") if GERMAN else None) or e.get("Name", f.stem)
            apps[f.name] = (name, e.get("Icon", ""), [m for m in e.get("MimeType", "").split(";") if m],
                            e.get("Categories", ""))
    _APPS = {k: v for k, v in apps.items() if v}
    return _APPS


DEFAULT_KINDS = [
    ("web", L("Webbrowser", "Web browser"), "internet-web-browser",
     ["x-scheme-handler/http", "x-scheme-handler/https", "text/html", "application/xhtml+xml"]),
    ("mail", "E-Mail", "internet-mail", ["x-scheme-handler/mailto"]),
    ("files", L("Dateimanager", "File manager"), "system-file-manager", ["inode/directory"]),
    ("image", L("Bilder", "Photos"), "image-x-generic", ["image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp", "image/tiff"]),
    ("music", L("Musik", "Music"), "audio-x-generic", ["audio/mpeg", "audio/flac", "audio/x-flac", "audio/ogg", "audio/x-wav",
                                                       "audio/mp4", "audio/aac", "audio/x-vorbis+ogg", "audio/opus"]),
    ("video", "Video", "video-x-generic", ["video/mp4", "video/x-matroska", "video/webm", "video/x-msvideo", "video/quicktime", "video/mpeg"]),
    ("pdf", "PDF", "application-pdf", ["application/pdf"]),
    ("text", L("Texteditor", "Text editor"), "text-x-generic", ["text/plain"]),
    ("archive", L("Archive (ZIP, RAR …)", "Archives (ZIP, RAR …)"), "package-x-generic",
     ["application/zip", "application/x-7z-compressed", "application/vnd.rar", "application/x-tar", "application/x-compressed-tar"]),
]


def default_apps_expander():
    e = Expander("preferences-desktop-default-applications", L("Standard-Apps", "Default apps"),
                 L("Welche App Links, Ordner, Musik, Videos … öffnet", "Which app opens links, folders, music, videos …"), expanded=True)
    xm = which("xdg-mime")
    if not xm:
        e.add_row(L("xdg-mime nicht gefunden (Paket xdg-utils).", "xdg-mime not found (xdg-utils)."))
        return e
    apps = all_apps()
    for key, title, icon, mimes in DEFAULT_KINDS:
        cands = sorted(((v[0], k) for k, v in apps.items() if any(m in v[2] for m in mimes)), key=lambda t: t[0].lower())
        if not cands:
            continue
        cur = run([xm, "query", "default", mimes[0]], 5)[1].strip()
        items = [(k, n) for n, k in cands]
        if cur and cur not in [k for k, _ in items]:
            items.insert(0, (cur, cur.removesuffix(".desktop")))

        def apply(desktop, mimes=mimes, key=key):
            run([xm, "default", desktop, *mimes], 10)
            if key == "web":
                xs = which("xdg-settings")
                if xs:
                    run([xs, "set", "default-web-browser", desktop], 10)
                kwrite("kdeglobals", ["General"], "BrowserApplication", desktop)
        c = combo(items, cur, apply, width=240)
        lab_icon = theme_icon(apps.get(cur, ("", "", [], ""))[1], icon) if cur else theme_icon(icon)
        c.setItemIcon(c.currentIndex(), lab_icon)
        e.add_row(title, c)
    term_items = [(k, v[0]) for k, v in apps.items() if "TerminalEmulator" in v[3]]
    if term_items:
        cur = kread("kdeglobals", ["General"], "TerminalService", "org.kde.konsole.desktop")
        e.add_row("Terminal", combo(sorted(term_items, key=lambda t: t[1].lower()), cur,
                                    lambda v: (kwrite("kdeglobals", ["General"], "TerminalService", v),
                                               kwrite("kdeglobals", ["General"], "TerminalApplication", v.removesuffix(".desktop"))),
                                    width=240))
    return e


def autostart_entries():
    user_dir = Path.home() / ".config" / "autostart"
    entries = {}
    for d in (Path("/etc/xdg/autostart"), user_dir):
        if not d.is_dir():
            continue
        for f in d.glob("*.desktop"):
            cp = read_ini(str(f))
            if not cp.has_section("Desktop Entry"):
                continue
            e = cp["Desktop Entry"]
            only = [x for x in e.get("OnlyShowIn", "").split(";") if x]
            nots = [x for x in e.get("NotShowIn", "").split(";") if x]
            if (only and "KDE" not in only) or "KDE" in nots:
                entries.pop(f.name, None)
                continue
            if e.get("NoDisplay") == "true" and d != user_dir and not e.get("X-KDE-autostart-phase"):
                pass
            name = (e.get("Name[de]") if GERMAN else None) or e.get("Name", f.stem)
            enabled = e.get("Hidden", "false") != "true" and e.get("X-GNOME-Autostart-enabled", "true") != "false"
            entries[f.name] = dict(file=f, name=name, icon=e.get("Icon", "application-x-executable"), enabled=enabled,
                                   system=d != user_dir and not (user_dir / f.name).exists(), user=d == user_dir,
                                   comment=(e.get("Comment[de]") if GERMAN else None) or e.get("Comment", ""),
                                   plasma=e.get("X-KDE-autostart-phase") is not None or f.name.startswith(("org.kde.", "kde-", "polkit")))
    return sorted(entries.values(), key=lambda x: (x["plasma"], x["name"].lower()))


def set_autostart(entry, on):
    user_dir = Path.home() / ".config" / "autostart"
    user_dir.mkdir(parents=True, exist_ok=True)
    target = user_dir / entry["file"].name
    if not target.exists():
        shutil.copy2(entry["file"], target)
    lines = target.read_text(errors="replace").splitlines()
    out, in_entry, done = [], False, False
    for line in lines:
        s = line.strip()
        if s.startswith("["):
            if in_entry and not done:
                out.append(f"Hidden={'false' if on else 'true'}")
                done = True
            in_entry = s == "[Desktop Entry]"
        elif in_entry and (s.startswith("Hidden=") or s.startswith("X-GNOME-Autostart-enabled=")):
            if not done:
                out.append(f"Hidden={'false' if on else 'true'}")
                done = True
            continue
        out.append(line)
    if in_entry and not done:
        out.append(f"Hidden={'false' if on else 'true'}")
    target.write_text("\n".join(out) + "\n")


class AppsPage(CategoryPage):
    native_count = 1

    def build_native(self):
        self.add(default_apps_expander())
        self.add(h2("Autostart"))
        add = QPushButton(L("App hinzufügen", "Add app"))
        add.clicked.connect(lambda: self.win.open_module("kcm_autostart"))
        self.add(Card("system-run", L("Autostart-Apps", "Startup apps"),
                      L("Diese Apps starten automatisch nach der Anmeldung", "These apps start automatically when you sign in"), add))
        entries = autostart_entries()
        plasma_hdr = False
        for en in entries:
            if en["plasma"] and not plasma_hdr:
                self.add(dim(L("Systemdienste (nur ändern, wenn du weißt, was sie tun):",
                               "System services (only change if you know what they do):")))
                plasma_hdr = True
            self.add(Card(en["icon"], en["name"], en["comment"], toggle(en["enabled"], lambda on, x=en: set_autostart(x, on))))
        if not entries:
            self.add(dim(L("Keine Autostart-Einträge gefunden.", "No startup entries found.")))


# ── Konten ────────────────────────────────────────────────────────────────────

class AccountsPage(CategoryPage):
    native_count = 1

    def build_native(self):
        name, full, avatar = user_info()
        c = Card(None, full, L(f"Lokales Konto · {name}", f"Local account · {name}"), clickable=True)
        pic = QLabel()
        pic.setPixmap(round_pixmap(avatar, 56, full[:1], self.win.colors["line"]))
        c.layout().insertWidget(0, pic)
        c.clicked.connect(lambda: self.win.open_module("kcm_users"))
        self.add(c)
        self.add(h2(L("Anmeldeoptionen", "Sign-in options")))
        f, g = "ksmserverrc", ["General"]
        mode = kread(f, g, "loginMode", "restorePreviousLogout")
        self.add(Card("system-reboot|view-refresh", L("Apps beim Anmelden wiederherstellen", "Restart apps when signing in"),
                      L("Öffnet die Programme, die beim Abmelden offen waren", "Reopens the apps that were open when you signed out"),
                      toggle(mode != "emptySession", lambda on: kwrite(f, g, "loginMode", "restorePreviousLogout" if on else "emptySession"))))
        self.add(Card("system-shutdown", L("Herunterfahren bestätigen", "Confirm shutdown"),
                      L("Vor dem Abmelden, Neustarten und Ausschalten nachfragen", "Ask before signing out, restarting or shutting down"),
                      toggle(kbool(f, g, "confirmLogout", True), lambda on: kwrite(f, g, "confirmLogout", on))))


# ── Zeit und Sprache ──────────────────────────────────────────────────────────

class TimePage(CategoryPage):
    native_count = 1

    def build_native(self):
        td = which("timedatectl")
        self.clock = QLabel()
        self.clock.setObjectName("big")
        self._tick()
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(1000)
        self.add(self.clock)
        if not td:
            self.add(dim(L("timedatectl nicht gefunden.", "timedatectl not found.")))
            return
        info = dict(l.split("=", 1) for l in run([td, "show"], 5)[1].splitlines() if "=" in l)
        self.add(h2(L("Datum und Uhrzeit", "Date & time")))
        self.add(Card("preferences-system-time", L("Uhrzeit automatisch festlegen", "Set time automatically"),
                      L("Über das Internet (NTP) – braucht Administratorrechte", "Via the internet (NTP) – needs admin rights"),
                      toggle(info.get("NTP") == "yes", lambda on: background([td, "set-ntp", "true" if on else "false"], self._done))))
        zones = run([td, "list-timezones"], 10)[1].split()
        cur = info.get("Timezone", "")
        zc = combo([(z, z.replace("_", " ")) for z in zones], cur, lambda z: background([td, "set-timezone", z], self._done), width=260)
        zc.setEditable(True)
        zc.setInsertPolicy(QComboBox.NoInsert)
        self.add(Card("preferences-desktop-locale|globe", L("Zeitzone", "Time zone"), "", zc))

    def _tick(self):
        from PySide6.QtCore import QDateTime
        loc = QLocale(QLocale.German) if GERMAN else QLocale(QLocale.English)
        self.clock.setText(loc.toString(QDateTime.currentDateTime(), "dddd, d. MMMM yyyy   HH:mm:ss" if GERMAN else "dddd, MMMM d, yyyy   h:mm:ss AP"))

    def _done(self, code, out, err):
        if code != 0 and err.strip():
            QMessageBox.warning(self, WINDOW_TITLE, err.strip())


# ── Barrierefreiheit ──────────────────────────────────────────────────────────

class AccessibilityPage(CategoryPage):
    native_count = 1

    def build_native(self):
        self.add(h2(L("Visuelle Effekte", "Visual effects")))
        factor = kread("kdeglobals", ["KDE"], "AnimationDurationFactor", "1")
        try:
            factor = float(factor)
        except ValueError:
            factor = 1.0
        speed = slider(0, 200, int(factor * 100) if factor > 0 else 100,
                       lambda v: kwrite("kdeglobals", ["KDE"], "AnimationDurationFactor", round(v / 100, 2)),
                       fmt=lambda v: f"{v} %")
        self.add(Card("preferences-desktop-effects", L("Animationseffekte", "Animation effects"),
                      L("Aus = alles erscheint sofort", "Off = everything appears instantly"),
                      toggle(factor > 0, lambda on: kwrite("kdeglobals", ["KDE"], "AnimationDurationFactor", 1.0 if on else 0.0))))
        self.add(Card("chronometer|speedometer|preferences-desktop-effects", L("Animationsdauer", "Animation duration"),
                      L("Kleiner = schneller", "Lower = faster"), speed))
        blur = kbool("kwinrc", ["Plugins"], "blurEnabled", True)

        def set_blur(on):
            kwrite("kwinrc", ["Plugins"], "blurEnabled", on)
            kwrite("kwinrc", ["Plugins"], "contrastEnabled", on)
            kwin_effect("blur", on)
            kwin_effect("contrast", on)
        self.add(Card("preferences-desktop-color", L("Transparenzeffekte", "Transparency effects"),
                      L("Durchscheinende Fenster und Leisten", "Translucent windows and panels"), toggle(blur, set_blur)))
        self.add(h2(L("Sehen", "Vision")))
        zoom = kbool("kwinrc", ["Plugins"], "zoomEnabled", True)

        def set_zoom(on):
            kwrite("kwinrc", ["Plugins"], "zoomEnabled", on)
            kwin_effect("zoom", on)
        self.add(Card("zoom-in", L("Bildschirmlupe", "Magnifier"),
                      L("Vergrößern mit Meta + Plus, verkleinern mit Meta + Minus", "Zoom in with Meta + Plus, out with Meta + Minus"),
                      toggle(zoom, set_zoom)))
        f = "kcminputrc"
        size = kint(f, ["Mouse"], "cursorSize", 24)
        ct = which("plasma-apply-cursortheme")
        if ct:
            theme = kread(f, ["Mouse"], "cursorTheme", "breeze_cursors")
            self.add(Card("preferences-cursors", L("Mauszeigergröße", "Mouse pointer size"), "",
                          combo([(24, L("Normal (24)", "Normal (24)")), (32, "32"), (36, "36"), (48, L("Groß (48)", "Large (48)")),
                                 (64, "64"), (72, "72"), (96, L("Sehr groß (96)", "Extra large (96)"))], size,
                                lambda v: background([ct, "--size", str(v), theme], lambda *a: None))))


# ── Datenschutz und Sicherheit ────────────────────────────────────────────────

class PrivacyPage(CategoryPage):
    native_count = 1

    def build_native(self):
        f, g = "kscreenlockerrc", ["Daemon"]

        def w(key, value):
            kwrite(f, g, key, value)
            busctl("call", "org.freedesktop.ScreenSaver", "/ScreenSaver", "org.kde.screensaver", "configure")
        e = Expander("system-lock-screen", L("Bildschirmsperre", "Screen lock"),
                     L("Automatisch sperren und beim Aufwachen sperren", "Lock automatically and on wake"), expanded=True)
        auto = kint(f, g, "Timeout", 5) if kbool(f, g, "Autolock", True) else 0
        steps = [1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 120]
        items = minutes_items(steps)
        if auto and auto not in steps:
            items.append((auto, f"{auto} min"))
        e.add_row(L("Automatisch sperren nach", "Lock automatically after"),
                  combo(items, auto, lambda m: (w("Autolock", m > 0), w("Timeout", m) if m else None)))
        e.add_row(L("Nach dem Standby sperren", "Lock after waking from sleep"),
                  toggle(kbool(f, g, "LockOnResume", True), lambda on: w("LockOnResume", on)))
        e.add_row(L("Ohne Passwort entsperren innerhalb von", "Unlock without password within"),
                  combo([(0, L("Sofort Passwort", "Password right away")), (5, "5 s"), (10, "10 s"), (30, "30 s"), (60, "1 min")],
                        kint(f, g, "LockGrace", 5), lambda v: w("LockGrace", v)))
        self.add(e)
        self.add(h2(L("Suche", "Search")))
        bc = which("balooctl6", "balooctl")
        if bc:
            on = kbool("baloofilerc", ["Basic Settings"], "Indexing-Enabled", True)
            self.add(Card("edit-find|baloo", L("Dateisuche (Indizierung)", "File search (indexing)"),
                          L("Durchsucht Dateien im Hintergrund für eine schnelle Suche – kostet etwas Leistung",
                            "Indexes files in the background for fast search – uses some resources"),
                          toggle(on, lambda v: background([bc, "enable" if v else "disable"], lambda *a: None))))
        self.add(Card("document-open-recent", L("Zuletzt geöffnete Dateien merken", "Remember recently opened files"),
                      L("Für „Zuletzt verwendet“ im Startmenü und in Apps", "For “Recent” in the start menu and apps"),
                      toggle(kread("kdeglobals", ["RecentDocuments"], "UseRecent", "true") != "false",
                             lambda v: kwrite("kdeglobals", ["RecentDocuments"], "UseRecent", v))))


# ── Alle Einstellungen ────────────────────────────────────────────────────────

class AllPage(Page):
    def build(self):
        kcms = self.win.kcms
        self.add(dim(L(f"{len(kcms)} Einstellungsmodule installiert.", f"{len(kcms)} settings modules installed.")))
        for kid, (name, comment, icon, _kw) in sorted(kcms.items(), key=lambda kv: kv[1][0].lower()):
            c = Card(theme_icon(icon, "preferences-system"), name, comment, clickable=True)
            c.setToolTip(kid)
            c.clicked.connect(lambda k=kid: self.win.open_module(k))
            self.add(c)


class SearchPage(Page):
    def __init__(self, win):
        super().__init__(win, L("Suchergebnisse", "Search results"))

    def search(self, text):
        self.clear()
        q = text.strip().lower()
        results = []
        for kid, (name, comment, icon, kw) in self.win.kcms.items():
            hay = f"{name} {comment} {kw} {kid}".lower()
            if all(part in hay for part in q.split()):
                score = 0 if name.lower().startswith(q) else 1 if q in name.lower() else 2
                results.append((score, name.lower(), name, comment, icon, kid))
        for key, title, icon, sub in CATEGORIES:
            if q in title.lower() or q in sub.lower():
                results.append((0, title.lower(), title, sub, icon, "cat:" + key))
        for title, key, words in NATIVE_INDEX():
            if q in title.lower() or q in words:
                results.append((0, title.lower(), title, CAT_TITLES[key], dict((k, i) for k, _t, i, _s in CATEGORIES)[key], "cat:" + key))
        results.sort()
        seen = set()
        for _s, _n, name, comment, icon, target in results:
            if (name, target) in seen:
                continue
            seen.add((name, target))
            c = Card(theme_icon(icon, "preferences-system"), name, comment, clickable=True)
            if target.startswith("cat:"):
                c.clicked.connect(lambda k=target[4:]: self.win.show_category(k))
            else:
                c.clicked.connect(lambda k=target: self.win.open_module(k))
            self.add(c)
        if not seen:
            self.add(dim(L("Keine Ergebnisse.", "No results.")))
        self.finish()


CAT_TITLES = {k: t for k, t, _i, _s in CATEGORIES}


def NATIVE_INDEX():
    return [
        (L("Bildschirmauflösung", "Display resolution"), "system", "auflösung resolution monitor bildschirm display"),
        (L("Bildwiederholrate", "Refresh rate"), "system", "hz bildwiederholrate refresh frequenz"),
        (L("Skalierung", "Scale"), "system", "skalierung scale zoom größe dpi"),
        (L("Lautstärke", "Volume"), "system", "lautstärke volume sound ton audio lautsprecher mikrofon"),
        (L("Speicher", "Storage"), "system", "speicher festplatte storage disk platz"),
        (L("Info / Systeminfo", "About"), "system", "info prozessor cpu ram grafik gpu kernel version"),
        ("Bluetooth", "devices", "bluetooth kopfhörer koppeln pair"),
        ("WLAN", "network", "wlan wifi wi-fi netzwerk internet ethernet lan ip vpn"),
        (L("Hintergrundbild", "Background"), "personalization", "hintergrund wallpaper bild desktop"),
        (L("Akzentfarbe", "Accent color"), "personalization", "akzent farbe accent color hell dunkel dark light"),
        (L("Symbole und Mauszeiger", "Icons & cursor"), "personalization", "symbole icons mauszeiger cursor design theme"),
        (L("Neo11-Symbole", "Neo11 icons"), "personalization", "symbole icons neo11 silber farbig ordner dateitypen neonote musik video"),
        (L("Taskleiste", "Taskbar"), "personalization", "taskleiste taskbar leiste panel höhe transparenz durchsichtig symbolgröße ausrichtung zentriert ausblenden"),
        ("Updates", "update", "update aktualisieren pacman paru aur upgrade"),
        (L("Nachtlicht", "Night light"), "system", "nachtlicht night light blaulicht farbtemperatur"),
        (L("Benachrichtigungen / Nicht stören", "Notifications / Do not disturb"), "system", "benachrichtigung nicht stören notification dnd"),
        (L("Energie und Standby", "Power & sleep"), "system", "energie standby sleep bildschirm aus energiemodus power"),
        (L("Maus und Touchpad", "Mouse & touchpad"), "devices", "maus mouse zeiger geschwindigkeit beschleunigung scrollen touchpad linkshänder"),
        (L("Tastatur / NumLock", "Keyboard / Num Lock"), "devices", "tastatur keyboard numlock wiederholung"),
        (L("Standard-Apps", "Default apps"), "apps", "standard browser mail musik video bilder pdf dateimanager default"),
        ("Autostart", "apps", "autostart startup start anmeldung"),
        (L("Zeitzone und Uhrzeit", "Time zone & time"), "time", "zeit uhrzeit datum zeitzone ntp time"),
        (L("Animationen und Transparenz", "Animations & transparency"), "accessibility", "animation transparenz effekte blur"),
        (L("Bildschirmlupe / Zeigergröße", "Magnifier / pointer size"), "accessibility", "lupe zoom mauszeiger größe"),
        (L("Bildschirmsperre", "Screen lock"), "privacy", "sperre sperrbildschirm lock passwort"),
        (L("Dateisuche (Baloo)", "File search (Baloo)"), "privacy", "baloo dateisuche indizierung suche"),
        (L("Apps beim Anmelden wiederherstellen", "Restart apps at sign-in"), "accounts", "sitzung anmelden wiederherstellen session"),
    ]


# ── Hauptfenster ──────────────────────────────────────────────────────────────

class Settings(QMainWindow):
    def __init__(self, start=None):
        super().__init__()
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowIcon(theme_icon(APP_ID, "preferences-system", "configure"))
        self.cfg_auto_check = os.environ.get("NEO_SETTINGS_NO_AUTOCHECK") is None
        self.apply_theme()
        self.kcms = installed_kcms()

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        nav = QWidget()
        nav.setObjectName("nav")
        nav.setFixedWidth(290)
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(14, 16, 10, 14)
        nl.setSpacing(2)
        name, full, avatar = user_info()
        prof = QHBoxLayout()
        pic = QLabel()
        pic.setPixmap(round_pixmap(avatar, 56, full[:1], self.colors["line"]))
        prof.addWidget(pic)
        pt = QVBoxLayout()
        n1 = QLabel(full)
        n1.setStyleSheet("font-weight: 600;")
        pt.addWidget(n1)
        pt.addWidget(dim(L("Lokales Konto", "Local account"), False))
        prof.addLayout(pt, 1)
        nl.addLayout(prof)
        nl.addSpacing(14)
        self.search = QLineEdit()
        self.search.setPlaceholderText(L("Einstellung suchen", "Find a setting"))
        self.search.addAction(theme_icon("edit-find"), QLineEdit.TrailingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.on_search)
        nl.addWidget(self.search)
        nl.addSpacing(8)
        self.nav_buttons = {}
        for key, title, icon, _sub in CATEGORIES:
            b = QToolButton()
            b.setObjectName("navitem")
            b.setText("  " + title.replace("&", "&&"))
            b.setIcon(theme_icon(icon, "preferences-system"))
            b.setIconSize(QSize(18, 18))
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.clicked.connect(lambda _=False, k=key: self.show_category(k))
            if key == "all":
                nl.addSpacing(6)
            nl.addWidget(b)
            self.nav_buttons[key] = b
        nl.addStretch(1)
        root.addWidget(nav)

        self.pages = QStackedWidget()
        self.page_widgets = {}
        classes = {"home": HomePage, "system": SystemPage, "devices": DevicesPage, "network": NetworkPage,
                   "personalization": PersonalizationPage, "update": UpdatePage, "gaming": GamingPage, "all": AllPage,
                   "apps": AppsPage, "accounts": AccountsPage, "time": TimePage, "accessibility": AccessibilityPage,
                   "privacy": PrivacyPage}
        for key, title, _icon, _sub in CATEGORIES:
            cls = classes.get(key, CategoryPage)
            page = cls(self, title) if cls in (HomePage, AllPage) else cls(self, key, title)
            self.pages.addWidget(page)
            self.page_widgets[key] = page
        self.search_page = SearchPage(self)
        self.pages.addWidget(self.search_page)
        root.addWidget(self.pages, 1)
        self.resize(1180, 780)
        self.show_category(start if start in self.page_widgets else "home")

    def apply_theme(self):
        light = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light
        c = dict(LIGHT if light else DARK)
        acc = kde_accent()
        if light and acc.lightness() > 170:
            acc = acc.darker(160)
        c["accent"] = acc.name()
        c["accentHover"] = acc.lighter(112).name() if not light else acc.darker(110).name()
        c["accentStrong"] = acc.darker(140).name() if not light else acc.name()
        c["onAccent"] = "#000000" if acc.lightness() > 150 else "#ffffff"
        self.colors = c
        app = QApplication.instance()
        p = QPalette()
        p.setColor(QPalette.Window, QColor(c["window"]))
        p.setColor(QPalette.WindowText, QColor(c["text"]))
        p.setColor(QPalette.Base, QColor(c["field"]))
        p.setColor(QPalette.AlternateBase, QColor(c["card"]))
        p.setColor(QPalette.Text, QColor(c["text"]))
        p.setColor(QPalette.Button, QColor(c["button"]))
        p.setColor(QPalette.ButtonText, QColor(c["text"]))
        p.setColor(QPalette.Highlight, QColor(c["accentStrong"]))
        p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
        p.setColor(QPalette.PlaceholderText, QColor(c["textDim"]))
        p.setColor(QPalette.ToolTipBase, QColor(c["menu"]))
        p.setColor(QPalette.ToolTipText, QColor(c["text"]))
        for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
            p.setColor(QPalette.Disabled, role, QColor(c["textOff"]))
        app.setPalette(p)
        app.setStyleSheet(STYLE % c)

    def show_category(self, key):
        page = self.page_widgets.get(key)
        if page is None:
            return
        if self.search.text():
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
        self.nav_buttons[key].setChecked(True)
        QApplication.setOverrideCursor(Qt.BusyCursor)
        try:
            page.on_show()
        finally:
            QApplication.restoreOverrideCursor()
        self.pages.setCurrentWidget(page)
        page.verticalScrollBar().setValue(0)

    def on_search(self, text):
        if not text.strip():
            current = next((k for k, b in self.nav_buttons.items() if b.isChecked()), "home")
            self.pages.setCurrentWidget(self.page_widgets[current])
            return
        self.search_page.search(text)
        self.pages.setCurrentWidget(self.search_page)

    def open_module(self, kid):
        if kid not in self.kcms and not KCMSHELL:
            QMessageBox.information(self, WINDOW_TITLE, L("Dieses Modul ist nicht installiert.", "This module isn't installed."))
            return
        if not open_kcm(kid):
            QMessageBox.warning(self, WINDOW_TITLE, L("Modul konnte nicht geöffnet werden.", "Couldn't open the module."))

    def open_folder(self, path):
        exp = which("neoexplorer")
        if not (exp and run_detached([exp, path])):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))


def main():
    QApplication.setApplicationName(APP_ID)
    QApplication.setApplicationDisplayName(WINDOW_TITLE)
    QApplication.setDesktopFileName(APP_ID)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    start = None
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        a = args[0]
        if a.startswith("kcm_"):
            open_kcm(a)
        else:
            start = a
    w = Settings(start)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
