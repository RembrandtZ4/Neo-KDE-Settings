#!/usr/bin/env bash
# Neo Settings installieren (wieder entfernen: sudo pacman -R neo-settings)
set -e
cd "$(dirname "$0")"
sudo pacman -S --needed --noconfirm pacman-contrib bluez-utils 2>/dev/null || true
makepkg -si --noconfirm --needed -f
rm -rf pkg src neo-settings-*.pkg.tar.*
echo "Fertig – Neo Einstellungen findest du im Startmenü (oder: neosettings)."
