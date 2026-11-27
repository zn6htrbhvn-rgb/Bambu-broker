# Notebook jako Bambu broker (náhrada za ESP32)

Cíl: starý **Lenovo IdeaPad 120S-11IAP** s čistým terminálovým Linuxem, na kterém běží jen jedna věc:
`bambu_broker.py`. Ten každé 2 minuty přečte Bambu Cloud a pošle tisky na web na PythonAnywhere
(web zůstává tam, na notebooku žádný web neběží). Logika je stejná jako u funkčního `bambu_pc.py`.

Linux: **Debian 13 (netinst), bez grafiky.** Je to nejosekanější rozumná volba: po instalaci
zabere zhruba 1–2 GB a v klidu nic nedělá. Ubuntu Server by šel taky, ale tahá s sebou víc věcí
(snap, cloud-init), které nepotřebuješ.

## Co ten notebook má (ověřeno ze specifikací)

| Věc | Hodnota | Proč to řešíme |
|---|---|---|
| CPU | Intel Celeron N3350 / N3450 / Pentium N4200 (64bit) | stáhneš verzi **amd64** |
| Úložiště | 32 nebo 64 GB eMMC | proto omezujeme logy |
| Wi-Fi | Qualcomm Atheros QCA9377 (ovladač `ath10k`) | firmware je v instalačním ISO Debianu |
| Ethernet | **nemá** | instalace půjde přes Wi-Fi |
| Baterie | 32 Wh | omezení nabíjení viz kapitola Baterie |

Zdroje: [Lenovo datasheet](https://static.lenovo.com/shop/emea/content/pdf/Consumer%20notebook/2017/IdeaPad_120S-11IAP_14IAP_DS_EN.pdf),
[Notebookcheck recenze](https://www.notebookcheck.net/Lenovo-Ideapad-120s-11-inch-Notebook-Review.268204.0.html).
Wi-Fi čip uvádí jen Notebookcheck na jejich kusu, tvůj by měl být stejný, ale ověř (krok 5).

---

## 1. Připrav USB flashku (na Windows)

1. Stáhni **Debian netinst amd64**: <https://www.debian.org/download> (soubor `debian-13.x.x-amd64-netinst.iso`, cca 750 MB).
2. Stáhni **Rufus** (<https://rufus.ie>), vyber flashku (smaže se!), vyber ISO, schéma **GPT**, cíl **UEFI**, Start.
   Když se Rufus zeptá na režim, nech **ISO**.

## 2. Nabootuj z flashky

1. Notebook do zásuvky, flashka do USB, zapni a hned mačkej **F12** (u některých kusů **Fn+F12**) = boot menu.
   Když to nejde: **F2** (nebo Fn+F2) = BIOS, tam v *Boot* dej USB na první místo.
   *(Přesnou klávesu jsem pro tenhle model neověřil, tohle je standard Lenovo IdeaPadů.)*
2. Secure Boot můžeš nechat zapnutý, Debian ho podporuje.
3. V menu vyber **Install** (textová instalace, je lehčí než Graphical install).

## 3. Instalace – co kde vybrat

- Jazyk: klidně **English** (chybové hlášky se pak líp googlí), lokace Czechia, klávesnice Czech nebo US.
- **Síť:** vybere Wi-Fi kartu (něco jako `wlp1s0`), zvol svou síť, WPA heslo.
  Když Wi-Fi nenajde vůbec: na chvíli připoj telefon kabelem a zapni **USB tethering**, nebo USB-Ethernet adaptér.
- Hostname: třeba `broker`. Doména: nech prázdné.
- Root heslo: **nech prázdné** → tvůj uživatel pak dostane `sudo` (jednodušší).
- Uživatel: např. `jacob` + heslo.
- **Disk:** *Guided – use entire disk* → vyber eMMC (`mmcblk0`, NE flashku) → *All files in one partition* → potvrď.
- Mirror: Czechia, `deb.debian.org`.
- **Software selection (nejdůležitější!):** odškrtni úplně všechno kromě:
  - `[x] SSH server`
  - `[x] standard system utilities` (malé, ale hodí se – `nano`, `less` atd.)
  - **žádné** desktop prostředí, žádný GNOME.
- GRUB: Yes, na eMMC.
- Hotovo → vytáhni flashku → restart.

## 4. Stáhni soubory na notebook (z GitHubu)

Po startu se přihlas přímo na notebooku a napiš (repozitář je veřejný, žádné heslo v něm není):

```
sudo apt update && sudo apt install -y curl
mkdir -p ~/broker && cd ~/broker
for f in bambu_broker.py bambu-broker.service broker.env.example instaluj.sh tailscale.sh; do
  curl -fsSLO https://raw.githubusercontent.com/zn6htrbhvn-rgb/bambu-broker/main/$f || echo "CHYBA: $f"
done
ls -l
```

Mají tam být všechny soubory a žádné `CHYBA`. (`curl` v základním Debianu nebývá, proto ho první řádek doinstaluje.)
Novou verzi stáhneš stejně: ty samé příkazy přepíšou staré soubory, pak znovu `sudo bash instaluj.sh`.

## 5. Spusť instalační skript

Na notebooku, pořád ve složce `~/broker`:

```
sudo bash instaluj.sh
```

Udělá všechno najednou a dá se pustit znovu, kdyby něco spadlo:

1. nainstaluje jen `python3`, `ca-certificates` (HTTPS) a `iw` (Wi-Fi nástroj),
2. dá skript do `/opt/bambu-broker/` a službu do systemd,
3. vytvoří `/etc/bambu-broker/broker.env` s právy **600** (číst ho může jen root) – už vyplněný nikdy nepřepíše,
4. **zavřené víko nic nedělá**, uspání a hibernace jsou úplně vypnuté,
5. logy max **50 MB**, starší než měsíc se mažou,
6. **Wi-Fi power save** nastaví podle `WIFI_POWERSAVE` (výchozí `off`, viz kapitola Úspora Wi-Fi), při každém připojení znovu,
7. Bluetooth se nenačítá (displej nechá být, jas si nastavuješ sám),
8. zkusí zapnout **omezení nabíjení baterie** (viz níže) a službu zapne.

Pak doplň heslo k webu a Bambu token (najdeš je v `bambu_pc.py` nebo v `config.py` na ESP):

```
sudo nano /etc/bambu-broker/broker.env      # Ctrl+O uložit, Ctrl+X konec
sudo systemctl restart bambu-broker
sudo reboot
```

Po restartu můžeš zavřít víko a dát notebook k routeru / kamkoliv, kde má dobrý signál.
**Starý `bambu_pc.py` na Windows pak vypni** (dvojitý odečet by nehrozil, web si pamatuje, co zpracoval, ale je to zbytečné).

## 6. Kontrola, že to jede

```
systemctl status bambu-broker          # má být "active (running)"
journalctl -u bambu-broker -f          # živý log, Ctrl+C konec
journalctl -u bambu-broker --since today
iw dev                                  # u Wi-Fi rozhraní: power_save ... viz další řádek
iw dev wlp1s0 get power_save            # má být "Power save: off" (název rozhraní dle `iw dev`)
journalctl --disk-usage                 # kolik zabírají logy
cat /sys/class/power_supply/BAT*/capacity   # nabití baterie v %
```

Co znamenají hlášky v logu:

- `Kolo OK` – vše v pohodě.
- `Cloud: TOKEN NEPLATNÝ` – Bambu token vypršel, vlož nový do `broker.env` a restartuj službu.
- `Web vrátil HTTP 401` – špatné heslo k webu.
- `Web nedostupný` / `CHYBA CLOUDU` – výpadek netu, skript to za 2 minuty zkusí znovu sám.
- `Chybí nastavení` – služba se nerestartuje dokola, čeká, až doplníš `broker.env`.

Spadne-li skript nebo se notebook restartuje (výpadek proudu), systemd ho do 30 s spustí znovu.

## Baterie (omezení nabíjení)

Notebook bude pořád v zásuvce a Li-ion baterie držená na 100 % rychleji stárne a může se i nafouknout.
Lenovo IdeaPady mají **conservation mode**: baterie se nabije jen na pevnou hodnotu (podle modelu
obvykle **60 % nebo 80 %**) a dál jede ze zásuvky. V Linuxu ho ovládá ovladač `ideapad_laptop`:

- Debian 13 (jádro 6.12): `/sys/bus/platform/drivers/ideapad_acpi/VPC2004:00/conservation_mode` (1 = zapnuto)
- jádra 6.17+: `/sys/class/power_supply/BAT0/charge_types` (hodnota `Long_Life`)

Skript zkusí obojí. Obecný `charge_control_end_threshold` (volitelná hranice v %) u IdeaPadů **není**.
Zdroj: [TLP – Battery Care Vendor Specifics](https://linrunner.de/tlp/settings/bc-vendors.html).

**⚠ Ověř na zařízení** – že to tvůj 120S opravdu umí, jsem nikde nenašel potvrzené. TLP dokumentace píše,
že některé modely nastavení ignorují. Test: nabij nad 80 %, nech v zásuvce a za pár hodin
`cat /sys/class/power_supply/BAT*/capacity` a `cat /sys/class/power_supply/BAT*/status`.
Když drží kolem 60/80 % se stavem „Not charging“, funguje to.

**Fallback, když to nejde:**
1. Nejjednodušší: nech to být, ale jednou za pár měsíců zkontroluj, jestli se notebook nezačíná „boulit“
   (víko nesedí, touchpad tlačí nahoru). Pak baterii vyndat (je uvnitř, pár šroubků) – notebook pojede i bez ní, jen bez „UPS“ při výpadku proudu.
2. Jestli conservation mode funguje ve Windows (Lenovo Vantage), ale v Linuxu soubor neexistuje, napiš mi výstup
   `ls /sys/bus/platform/drivers/ideapad_acpi/` a `ls /sys/class/power_supply/`.

## Úspora Wi-Fi (power save) – jak to funguje

Wi-Fi čip má režim, kdy většinu času „spí“. Router si pro něj drží došlá data a čip se probouzí
jen v krátkých intervalech (řádově desetiny sekundy), aby se zeptal, jestli pro něj něco je.
- **Zapnuto (`on`):** čip spí, spotřeba je nižší. Cena: odezva je o desítky ms pomalejší a u slabšího signálu nebo
  vrtošivého routeru mohou přibýt výpadky nebo timeouty.
- **Vypnuto (`off`):** čip je pořád vzhůru, spojení je stabilnější, ale bere víc.

Pro tebe: skript se ozývá jednou za 2 minuty, na odezvě v ms nezáleží, takže `on` bude nejspíš v pořádku.
Kolik watů to ušetří, nevím, záleží na čipu. Nezkoušel jsem to na tvém kusu, takže: dej `on`, nech pár dní běžet
a koukni, jestli v `journalctl -u bambu-broker` přibývají `Web nedostupný` / `CHYBA CLOUDU`. Když ano, vrať `off`.

```
sudo WIFI_POWERSAVE=on bash instaluj.sh      # zapnout úsporu
sudo WIFI_POWERSAVE=off bash instaluj.sh     # vypnout úsporu (výchozí)
iw dev wlp1s0 get power_save                 # co je právě nastaveno (název rozhraní z `iw dev`)
```

## Připojení z venku (Tailscale)

Chceš se k notebooku (SSH) dostat i mimo domov. Domácí router ho před internetem schovává,
proto **Tailscale**: soukromá šifrovaná síť jen mezi tvými zařízeními. Je zdarma (plán Personal,
neomezený počet zařízení, do 6 uživatelů; zdroj: [pricing](https://tailscale.com/pricing)).

1. Na notebooku: `sudo bash tailscale.sh` (nainstaluje z oficiálního repozitáře a vypíše odkaz k přihlášení,
   otevři ho a přihlas se účtem).
2. Na svém PC a mobilu nainstaluj aplikaci Tailscale a přihlas se **stejným účtem**.
3. V [admin konzoli](https://login.tailscale.com/admin/machines) u notebooku vypni **Disable Key Expiry**,
   jinak po výchozích 180 dnech přestane spojení fungovat (pak pomůže `sudo tailscale up --force-reauth`).
4. Odkudkoliv: `ssh jacob@<tailscale-adresa-notebooku>` (adresu ukáže skript, nebo `tailscale ip -4`).
   Funguje to i přes mobilní data.

Používá se běžný SSH server, který už máš z instalace Debianu, Tailscale jen vytvoří cestu k němu.
(Tailscale má i vlastní „Tailscale SSH“, ale u něj jsem nepotvrdil, jestli ho free plán plně podporuje, tak ho nepoužívám.)
Neověřeno na tvém notebooku. Vypnutí uspání víkem a Wi-Fi power save (viz výše) pomáhají, aby zůstal dostupný.
Tailscale web nezpřístupňuje, jen SSH. K webu na PythonAnywhere se připojuješ jako dřív.

## Spotřeba

Apollo Lake je úsporný čip a bez grafiky a se ztlumeným displejem notebook skoro nic nedělá.
Záměrně jsem **nepřidal TLP ani `powertop --auto-tune`**: chtěl jsi minimum, a auto-tune by Wi-Fi zase
uspávalo (to nechceme). Kdybys chtěl změřit, kolik to bere: `sudo apt install powertop` a `sudo powertop`
(jen se dívat, nic neladit). Na odpojení z elektřiny se ukáže řádek „The battery reports a discharge rate of X W“.

## Údržba

- Aktualizace jednou za čas: `sudo apt update && sudo apt upgrade`.
- Nový skript: stáhni ho znovu z GitHubu (kapitola 4) a `sudo bash instaluj.sh` (broker.env zůstane).
- SSH je jen v domácí síti (na routeru nic neotvírej), takže riziko je malé.

## Co je ověřené a co ne

- **Ověřeno spuštěním:** `bambu_broker.py` proti falešnému cloudu a webu (status 4 → 1, odečet, odpověď webu),
  chybějící nastavení → konec s kódem 2, syntaxe `instaluj.sh`, `systemd-analyze verify` služby.
- **Zkontrolováno logicky, ověř na notebooku:** Wi-Fi při instalaci, klávesa boot menu, conservation mode,
  že se Wi-Fi nastavení opravdu použije
  (instalátor Debianu u Wi-Fi bez desktopu nejspíš používá `ifupdown`, ale to jsem neověřil).
- Nezkoušel jsem to na skutečném 120S ani na skutečném Debianu 13 – první spuštění sleduj přes `journalctl -u bambu-broker -f`.
