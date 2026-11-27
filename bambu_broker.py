"""
Bambu broker pro notebook s Linuxem – dělá totéž co ESP32 / bambu_pc.py.

Každé 2 minuty se zeptá Bambu Cloudu na posledních 5 tisků a pošle je na web:
  - běžící tisk s [ID = n] v názvu -> web nastaví cívku n jako "v tiskárně",
  - dokončený tisk s [ID = n]      -> odečte gramy z cívky n,
  - bez ID / zrušený tisk           -> fronta "Čeká na přiřazení".
Web si pamatuje, co už zpracoval, takže restart skriptu ničemu nevadí.

Rozdíl proti bambu_pc.py: žádná hesla v kódu. Nastavení čte z proměnných prostředí,
které mu systemd načte ze souboru /etc/bambu-broker/broker.env (práva 600, jen root).
Ruční spuštění na zkoušku:
    sudo bash -c 'set -a; . /etc/bambu-broker/broker.env; python3 /opt/bambu-broker/bambu_broker.py'
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request


def _env(nazev, vychozi=None):
    hodnota = os.environ.get(nazev, "").strip()
    return hodnota if hodnota else vychozi


def _env_int(nazev, vychozi, minimum):
    try:
        return max(minimum, int(_env(nazev, str(vychozi))))
    except ValueError:
        return vychozi


# ================= NASTAVENÍ (z broker.env) =================
SERVER_BASE_URL = _env("SERVER_BASE_URL", "https://huflguy.pythonanywhere.com")
WEB_JMENO = _env("WEB_JMENO", "huflguy")
WEB_HESLO = _env("WEB_HESLO")
BAMBU_TOKEN = _env("BAMBU_TOKEN")
BAMBU_SERIAL = _env("BAMBU_SERIAL", "0300DA620301863")
INTERVAL_S = _env_int("INTERVAL_S", 120, 30)       # méně než 30 s nedává smysl
VYPISOVAT_VSE = _env("VYPISOVAT_VSE", "0") in ("1", "true", "ano", "yes")
# ============================================================

# Kód 2 = chybí nastavení. Služba má RestartPreventExitStatus=2, takže se pak
# nerestartuje dokola, jen zůstane "failed", dokud nastavení nedoplníš.
EXIT_CHYBI_NASTAVENI = 2

HTTP_TIMEOUT_S = 30
TASK_BEZI, TASK_DOKONCEN, TASK_ZRUSEN = 1, 2, 3

BAMBU_TASKS_URL = ("https://api.bambulab.com/v1/user-service/my/tasks"
                   "?deviceId={}&limit=5".format(BAMBU_SERIAL))
WEB_ESP_URL = SERVER_BASE_URL.rstrip("/") + "/api/esp"
WEB_AUTH = "Basic " + base64.b64encode(
    "{}:{}".format(WEB_JMENO, WEB_HESLO or "").encode("utf-8")).decode()

START = time.time()
# Pod systemd přidává čas do logu už journald, tak ho nepíšeme dvakrát.
POD_SYSTEMD = "JOURNAL_STREAM" in os.environ


def log(*args):
    if POD_SYSTEMD:
        print(*args, flush=True)
    else:
        print(time.strftime("%H:%M:%S"), *args, flush=True)


def http(url, headers, data=None):
    """Vrátí (HTTP kód, tělo jako bytes)."""
    req = urllib.request.Request(url, data=data, headers=headers,
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def nacti_tisky():
    """Vrátí (seznam tisků, chyba)."""
    kod, telo = http(BAMBU_TASKS_URL, {
        "Authorization": "Bearer " + BAMBU_TOKEN,
        "User-Agent": "bambu-filament-monitor",
    })
    if kod == 401:
        return None, "TOKEN NEPLATNÝ"
    if kod != 200:
        return None, "CLOUD HTTP {}".format(kod)
    try:
        data = json.loads(telo)
    except ValueError:
        return None, "NEZNÁMÝ FORMÁT ODPOVĚDI"
    tasky = (data.get("hits") or data.get("data")) if isinstance(data, dict) else None
    if not isinstance(tasky, list):
        return None, "NEZNÁMÝ FORMÁT ODPOVĚDI"

    vysledek = []
    for t in tasky:
        if not isinstance(t, dict):
            continue
        if VYPISOVAT_VSE:
            log("  [raw] status={!r} id={} device={} start={} end={} | {}".format(
                t.get("status"), t.get("id"), t.get("deviceId"),
                t.get("startTime"), t.get("endTime"), t.get("title")))
        if str(t.get("deviceId", BAMBU_SERIAL)) != BAMBU_SERIAL:
            continue
        try:
            status = int(t.get("status"))
        except (TypeError, ValueError):
            continue
        if t.get("id") is None:
            continue
        # Cloud má pro běžící tisk víc čísel (1 = začíná/příprava, 4 = tiskne, ověřeno
        # 2026-11-25). Cokoliv kromě 2 (hotovo) a 3 (zrušeno) proto bereme jako "běží".
        if status not in (TASK_DOKONCEN, TASK_ZRUSEN):
            status = TASK_BEZI
        vysledek.append({
            "id": str(t["id"]),
            "status": status,
            "weight": t.get("weight"),
            "nazev": str(t.get("title") or "")[:120] or None,
            "plate": str(t.get("plateName") or "")[:60] or None,
            "start": t.get("startTime"),
            "doba": t.get("costTime"),
        })
    return vysledek, None


def posli_na_web(tisky, chyba):
    payload = {"tisky": tisky or [], "chyba": chyba, "mem_free": None,
               "uptime": int(time.time() - START)}
    kod, telo = http(WEB_ESP_URL, {"Authorization": WEB_AUTH,
                                   "Content-Type": "application/json"},
                     data=json.dumps(payload).encode("utf-8"))
    if kod != 200:
        log("Web vrátil HTTP", kod, telo[:200])
        return False
    try:
        odpoved = json.loads(telo)
    except ValueError:
        odpoved = {}
    for o in odpoved.get("odecteno", []):
        log("Odečteno {} g z cívky {} (tisk {})".format(o.get("spotreba"), o.get("civka"), o.get("id")))
    for f in odpoved.get("fronta", []):
        log("Tisk {} čeká na webu na přiřazení cívky".format(f))
    if odpoved.get("tiskne"):
        log("Právě se tiskne")
    for c in odpoved.get("chyby", []):
        log("Web hlásí:", c)
    if odpoved.get("message"):
        log("Web:", odpoved["message"])
    return True


def jedno_kolo():
    try:
        tisky, chyba = nacti_tisky()
    except Exception as e:
        tisky, chyba = None, "CHYBA CLOUDU: {}".format(type(e).__name__)
    if chyba:
        log("Cloud:", chyba)
    else:
        for t in tisky:
            log("  Cloud: status {} | {} g | {}".format(t["status"], t["weight"], t["nazev"]))
    try:
        return posli_na_web(tisky, chyba)
    except Exception as e:
        log("Web nedostupný:", type(e).__name__, e)
        return False


def main():
    chybi = [n for n, h in (("WEB_HESLO", WEB_HESLO), ("BAMBU_TOKEN", BAMBU_TOKEN))
             if not h or h.startswith("SEM_")]
    if chybi:
        log("Chybí nastavení:", ", ".join(chybi),
            "- doplň je do /etc/bambu-broker/broker.env a restartuj službu.")
        return EXIT_CHYBI_NASTAVENI

    log("Bambu broker běží, každé {} s (tiskárna {}, web {})".format(
        INTERVAL_S, BAMBU_SERIAL, SERVER_BASE_URL))
    try:
        while True:
            log("Kolo", "OK" if jedno_kolo() else "SELHALO")
            time.sleep(INTERVAL_S)
    except KeyboardInterrupt:
        log("Konec.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
