#!/bin/bash
# Nastaví čerstvý Debian 13 (bez grafiky) jako Bambu brokera.
# Spuštění (ve složce, kde leží i bambu_broker.py, bambu-broker.service, broker.env.example):
#     sudo bash instaluj.sh
# Dá se pustit opakovaně, nic nerozbije a NIKDY nepřepíše už vyplněný broker.env.
set -euo pipefail

# Wi-Fi úspora: "off" = vypnuto (stabilnější spojení), "on" = zapnuto (nižší spotřeba).
# Změníš tady a pustíš skript znovu (sudo bash instaluj.sh).
WIFI_POWERSAVE="${WIFI_POWERSAVE:-off}"
case "$WIFI_POWERSAVE" in on|off) ;; *) echo "WIFI_POWERSAVE musí být on nebo off"; exit 1;; esac

if [ "$(id -u)" -ne 0 ]; then
    echo "Spusť přes sudo:  sudo bash instaluj.sh"; exit 1
fi
cd "$(dirname "$0")"
for f in bambu_broker.py bambu-broker.service broker.env.example; do
    [ -f "$f" ] || { echo "Chybí soubor $f vedle instaluj.sh"; exit 1; }
done

krok() { echo; echo "==> $*"; }

krok "1/8 Balíčky (python3, certifikáty pro HTTPS, iw na Wi-Fi, SSH server, nano)"
apt-get update
apt-get install -y --no-install-recommends python3 ca-certificates iw openssh-server nano

krok "2/8 Skript a služba"
install -d -m 755 /opt/bambu-broker
install -m 644 bambu_broker.py /opt/bambu-broker/bambu_broker.py
install -m 644 bambu-broker.service /etc/systemd/system/bambu-broker.service
install -d -m 700 /etc/bambu-broker
if [ ! -f /etc/bambu-broker/broker.env ]; then
    install -m 600 -o root -g root broker.env.example /etc/bambu-broker/broker.env
    echo "Vytvořen /etc/bambu-broker/broker.env – MUSÍŠ do něj doplnit heslo a token."
else
    echo "broker.env už existuje, nechávám ho být."
fi
chown root:root /etc/bambu-broker/broker.env
chmod 600 /etc/bambu-broker/broker.env

krok "3/8 Zavřené víko nic neuspí, uspání úplně vypnuto"
install -d /etc/systemd/logind.conf.d
cat > /etc/systemd/logind.conf.d/broker-viko.conf <<'X'
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
HandleSuspendKey=ignore
HandleHibernateKey=ignore
IdleAction=ignore
X
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target suspend-then-hibernate.target

krok "4/8 Logy max 50 MB (šetří malé eMMC)"
install -d /etc/systemd/journald.conf.d
cat > /etc/systemd/journald.conf.d/broker-limit.conf <<'X'
[Journal]
Storage=persistent
SystemMaxUse=50M
SystemMaxFileSize=10M
MaxRetentionSec=1month
X
systemctl restart systemd-journald

krok "5/8 Wi-Fi úsporný režim: $WIFI_POWERSAVE"
install -d /etc/network/if-up.d
cat > /etc/network/if-up.d/wifi-bez-powersave <<X
#!/bin/sh
# ifupdown to spustí pokaždé, když naběhne síťové rozhraní.
[ -d "/sys/class/net/\$IFACE/wireless" ] || exit 0
/usr/sbin/iw dev "\$IFACE" set power_save $WIFI_POWERSAVE 2>/dev/null || true
X
chmod 755 /etc/network/if-up.d/wifi-bez-powersave
for d in /sys/class/net/*/wireless; do
    [ -e "$d" ] || continue
    i=$(basename "$(dirname "$d")")
    /usr/sbin/iw dev "$i" set power_save "$WIFI_POWERSAVE" && echo "$i: $(/usr/sbin/iw dev "$i" get power_save)"
done

krok "6/8 Úspora: Bluetooth vypnutý (displej se nechává tak, jak ho máš nastavený)"
# Starší verze tohohle skriptu displej vypínala. Pokud to tu zůstalo, uklidím to.
if [ -f /etc/udev/rules.d/90-broker-podsviceni.rules ]; then
    rm -f /etc/udev/rules.d/90-broker-podsviceni.rules
    echo "Smazáno staré pravidlo, které vypínalo podsvícení."
fi
if grep -q ' consoleblank=60' /etc/default/grub; then
    sed -i 's/ consoleblank=60//' /etc/default/grub
    update-grub
    echo "Odstraněno staré automatické zhasínání konzole (consoleblank=60)."
fi
echo "blacklist btusb" > /etc/modprobe.d/broker-bez-bluetooth.conf

krok "7/8 Omezení nabíjení baterie (Lenovo conservation mode)"
CM=$(ls /sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode 2>/dev/null | head -n1 || true)
CT=$(ls /sys/class/power_supply/BAT*/charge_types 2>/dev/null | head -n1 || true)
if [ -n "$CT" ] && grep -q 'Long_Life' "$CT"; then
    # Novější jádra (6.17+) to mají tady.
    echo "w $CT - - - - Long_Life" > /etc/tmpfiles.d/broker-baterie.conf
    echo Long_Life > "$CT" || true
    echo "Nastaveno přes $CT: $(cat "$CT")"
elif [ -n "$CM" ]; then
    echo "w /sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode - - - - 1" > /etc/tmpfiles.d/broker-baterie.conf
    echo 1 > "$CM" || true
    echo "Nastaveno přes $CM: $(cat "$CM") (1 = zapnuto)"
else
    echo "!! Tenhle notebook nenabízí conservation mode. Baterie se bude držet na 100 %."
    echo "!! Viz NAVOD.md, kapitola Baterie."
fi

krok "8/8 Zapínám službu"
systemctl daemon-reload
systemctl enable bambu-broker.service
if grep -q 'SEM_' /etc/bambu-broker/broker.env; then
    echo
    echo "HOTOVO, ale služba zatím nepoběží: doplň heslo a token:"
    echo "    sudo nano /etc/bambu-broker/broker.env"
    echo "    sudo systemctl restart bambu-broker"
else
    systemctl restart bambu-broker.service
    sleep 3
    systemctl --no-pager status bambu-broker.service || true
fi
echo
echo "Na konec jednou restartuj:  sudo reboot   (projeví se víko a Bluetooth)"
