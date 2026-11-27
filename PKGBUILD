# Maintainer: RembrandtZ4
pkgname=neo-settings
pkgver=1.2.0
pkgrel=1
pkgdesc="Windows 11 style settings app for KDE Plasma (Neo11 look)"
arch=('any')
url="https://github.com/RembrandtZ4/Neo-KDE-Settings"
license=('GPL-3.0-or-later')
depends=('python' 'pyside6' 'kcmutils')
optdepends=('libkscreen: Bildschirm-Einstellungen (kscreen-doctor)'
            'libpulse: Sound-Einstellungen (pactl)'
            'networkmanager: Netzwerk und WLAN (nmcli)'
            'bluez-utils: Bluetooth (bluetoothctl)'
            'pacman-contrib: Nach Updates suchen (checkupdates)'
            'paru: AUR-Updates')
# makepkg findet lokale Quellen nur über den Dateinamen – deshalb flach halten
source=('neosettings.py' 'neosettings.desktop' 'neosettings.svg' 'LICENSE')
sha256sums=('SKIP' 'SKIP' 'SKIP' 'SKIP')

package() {
    install -Dm755 neosettings.py "$pkgdir/usr/lib/neo-settings/neosettings.py"
    install -dm755 "$pkgdir/usr/bin"
    ln -s /usr/lib/neo-settings/neosettings.py "$pkgdir/usr/bin/neosettings"
    install -Dm644 neosettings.desktop "$pkgdir/usr/share/applications/neosettings.desktop"
    install -Dm644 neosettings.svg "$pkgdir/usr/share/icons/hicolor/scalable/apps/neosettings.svg"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
