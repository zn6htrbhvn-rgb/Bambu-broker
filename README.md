# Bambu broker

Hlídá Bambu Cloud (tiskárna Bambu Lab A1 mini) a hlásí dokončené tisky webu s databází filamentů,
který pak automaticky odečte spotřebovaný filament. Běží jako služba systemd na notebooku s Debianem 13 (bez grafiky).

Celý postup je v [NAVOD.md](NAVOD.md). Stažení a instalace na notebooku:

```
sudo apt update && sudo apt install -y curl
mkdir -p ~/broker && cd ~/broker
for f in bambu_broker.py bambu-broker.service broker.env.example instaluj.sh tailscale.sh; do
  curl -fsSLO https://raw.githubusercontent.com/zn6htrbhvn-rgb/bambu-broker/main/$f || echo "CHYBA: $f"
done
sudo bash instaluj.sh
```

Hesla a tokeny sem nepatří. Vyplňují se jen na notebooku v `/etc/bambu-broker/broker.env`.
