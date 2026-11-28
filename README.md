# Neo Settings

A settings app for KDE Plasma that looks and works like the Windows 11 Settings – in the Neo11 look, matching [Neo Explorer](https://github.com/RembrandtZ4/Neo-Explorer), [Neo11Menu](https://github.com/RembrandtZ4/Neo11Menu) and [Neo11-Icons](https://github.com/RembrandtZ4/Neo11-Icons).

Written in Python with PySide6 (Qt 6). **German and English** – follows the system language.


![Neo Settings](docs/screenshots/desktop.png)

| | |
|---|---|
| ![System](docs/screenshots/system.png) | ![Bluetooth & devices](docs/screenshots/devices.png) |
| ![Personalization](docs/screenshots/personalization.png) | ![Apps](docs/screenshots/apps.png) |
| ![Updates](docs/screenshots/updates.png) | ![Home](docs/screenshots/home.png) |
| ![Taskbar](docs/screenshots/taskbar.png) | |

<sub>Demo screenshots – Neo11 look with [Neo11-Icons](https://github.com/RembrandtZ4/Neo11-Icons) / Demo-Screenshots im Neo11-Look</sub>

## Features (1.2)

- **Expandable cards like Windows 11** – settings open right inside the app: mouse & touchpad (speed, acceleration, scrolling, left-handed), keyboard (Num Lock at startup, key repeat), night light, notifications (do not disturb …), power & sleep incl. power mode, default apps, startup apps, date/time zone, animations & transparency, magnifier, pointer size, screen lock, file search, sign-in options

- Windows 11 layout: account at the top, search box, categories on the left, cards on the right, home page with recommended settings and storage
- **All settings in one place**: every installed KDE settings module is sorted into the matching Windows category (System, Bluetooth & devices, Network & internet, Personalization, Apps, Accounts, Time & language, Gaming, Accessibility, Privacy & security) and opens with one click; *All settings* lists every module, the search finds them all
- Built-in pages:
  - **System** – resolution, refresh rate and scale (with Windows-style 15 s “Keep changes?”), sound output/input and volume, storage, device specifications
  - **Bluetooth** – on/off, paired devices with battery level, connect/disconnect/remove, add device
  - **Network** – Ethernet/Wi-Fi status with IP, Wi-Fi on/off, available networks and connect, VPN/WireGuard toggles
  - **Personalization** – wallpaper gallery and browse, color scheme, accent color, global theme, Plasma style, icons, cursors
  - **Neo11 icons** (new in 1.2.1) – colored or silver style, look of file types, music/video in NeoNote style, icon size – for [Neo11-Icons](https://github.com/RembrandtZ4/Neo11-Icons)
  - **Taskbar** (new in 1.2) – height, position, auto-hide, floating, width; transparency mode, transparency level in % (for Plasma styles in your home folder such as Neo11), blur behind; all settings of the [Neo11 Taskbar](https://github.com/RembrandtZ4/Neo11-Taskbar): alignment (left/center), icon size, button size, spacing, indicator …
  - **Updates** – like Windows Update: check repositories (checkupdates) and AUR (paru/yay), important updates highlighted, install all in a terminal, update history
  - **Gaming** – graphics card and driver, NVIDIA settings, Steam
- Start on a page: `neosettings update`, `neosettings system`, … or open a KDE module directly: `neosettings kcm_mouse`

## Install (Arch / CachyOS)

```
git clone https://github.com/RembrandtZ4/Neo-KDE-Settings.git
cd Neo-KDE-Settings
./install.sh
```

Update: `cd ~/Neo-KDE-Settings && git pull && ./install.sh` · Remove: `sudo pacman -R neo-settings`

---

# Neo Einstellungen (Deutsch)

Eine Einstellungs-App für KDE Plasma, die aussieht und sich bedient wie die Einstellungen von Windows 11 – im Neo11-Look. **Deutsch und Englisch**, je nach Systemsprache.

## Funktionen (1.2)

- **Aufklappbare Karten wie in Windows 11** – Einstellungen direkt in der App: Maus & Touchpad (Geschwindigkeit, Beschleunigung, Scrollen, Linkshänder), Tastatur (NumLock beim Start, Wiederholung), Nachtlicht, Benachrichtigungen (Nicht stören …), Energie & Standby inkl. Energiemodus, Standard-Apps, Autostart, Datum/Zeitzone, Animationen & Transparenz, Bildschirmlupe, Zeigergröße, Bildschirmsperre, Dateisuche, Anmeldeoptionen

- Windows-11-Aufbau: Konto oben, Suchfeld, Kategorien links, Karten rechts, Startseite mit empfohlenen Einstellungen und Speicher
- **Alle Einstellungen an einem Ort**: Jedes installierte KDE-Einstellungsmodul wird in die passende Windows-Kategorie einsortiert und öffnet sich per Klick; „Alle Einstellungen“ listet jedes Modul, die Suche findet alles
- Eigene Seiten:
  - **System** – Auflösung, Bildwiederholrate und Skalierung (mit „Änderungen beibehalten?“ wie unter Windows), Soundausgabe/-eingabe und Lautstärke, Speicher, Gerätespezifikationen
  - **Bluetooth** – ein/aus, gekoppelte Geräte mit Akkustand, verbinden/trennen/entfernen, Gerät hinzufügen
  - **Netzwerk** – Ethernet/WLAN mit IP, WLAN ein/aus, verfügbare Netzwerke verbinden, VPN/WireGuard-Schalter
  - **Personalisierung** – Hintergrundbilder, Farbschema, Akzentfarbe, Globales Design, Plasma-Stil, Symbole, Mauszeiger
  - **Neo11-Symbole** (neu in 1.2.1) – farbiger oder silberner Stil, Aussehen der Dateitypen, Musik/Video im NeoNote-Stil, Symbolgröße – für [Neo11-Icons](https://github.com/RembrandtZ4/Neo11-Icons)
  - **Taskleiste** (neu in 1.2) – Höhe, Position, automatisch ausblenden, schwebend, Breite; Transparenzmodus, Durchsichtigkeit in % (für Plasma-Stile im Benutzerordner wie Neo11), Unschärfe dahinter; alle Einstellungen der [Neo11 Taskleiste](https://github.com/RembrandtZ4/Neo11-Taskbar): Ausrichtung (links/zentriert), Symbolgröße, Knopfgröße, Abstand, Markierung …
  - **Updates** – wie Windows Update: Paketquellen (checkupdates) und AUR (paru/yay) prüfen, wichtige Updates hervorgehoben, alles im Terminal installieren, Updateverlauf
  - **Gaming** – Grafikkarte und Treiber, NVIDIA-Einstellungen, Steam
- Direkt auf einer Seite starten: `neosettings update`, `neosettings system` … oder ein KDE-Modul öffnen: `neosettings kcm_mouse`

## Installieren

```
git clone https://github.com/RembrandtZ4/Neo-KDE-Settings.git
cd Neo-KDE-Settings
./install.sh
```

Aktualisieren: `cd ~/Neo-KDE-Settings && git pull && ./install.sh` · Entfernen: `sudo pacman -R neo-settings`

## Lizenz

GPL-3.0-or-later © 2026 RembrandtZ4
