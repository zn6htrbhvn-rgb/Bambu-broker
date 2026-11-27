#!/bin/bash
# Volitelné: nainstaluje Tailscale, aby ses na notebook (SSH) dostal i mimo domov.
# Spuštění na notebooku:   sudo bash tailscale.sh
# Postup repozitáře je z oficiální stránky https://pkgs.tailscale.com/stable/#debian (Debian trixie).
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then echo "Spusť přes sudo:  sudo bash tailscale.sh"; exit 1; fi

mkdir -p --mode=0755 /usr/share/keyrings
curl -fsSL https://pkgs.tailscale.com/stable/debian/trixie.noarmor.gpg \
    -o /usr/share/keyrings/tailscale-archive-keyring.gpg
curl -fsSL https://pkgs.tailscale.com/stable/debian/trixie.tailscale-keyring.list \
    -o /etc/apt/sources.list.d/tailscale.list
apt-get update
apt-get install -y tailscale
systemctl enable --now tailscaled

echo
echo "Teď se přihlas (vypíše odkaz, otevři ho v prohlížeči na telefonu nebo PC):"
tailscale up
echo
echo "Hotovo. Adresa notebooku v Tailscale síti:  $(tailscale ip -4 | head -n1)"
echo "Dál v admin konzoli https://login.tailscale.com/admin/machines vypni u notebooku 'Key expiry'"
echo "(jinak po 180 dnech přestane spojení fungovat, dokud se znovu nepřihlásíš)."
