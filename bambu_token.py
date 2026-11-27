#!/usr/bin/env python3
"""Získá Bambu Cloud token přihlášením z terminálu (bez prohlížeče).
Spuštění: python3 bambu_token.py
Heslo se nezobrazuje a nikam se neukládá, vypíše se jen token."""
import getpass, json, sys, urllib.request, urllib.error

API = "https://api.bambulab.com/v1/user-service/user"
HDR = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}

def post(cesta, data):
    req = urllib.request.Request(API + cesta, json.dumps(data).encode(), HDR)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        print("Chyba", e.code, e.read().decode()[:300]); sys.exit(1)

mail = input("E-mail k účtu Bambu: ").strip()
heslo = getpass.getpass("Heslo k účtu Bambu (přes Apple nemáš? nech prázdné a dej Enter): ")
r = {}
if heslo:
    r = post("/login", {"account": mail, "password": heslo})
if not r.get("accessToken"):
    if not heslo or r.get("loginType") == "verifyCode":
        post("/sendemail/code", {"email": mail, "type": "codeLogin"})
        kod = input("Poslali ti na e-mail kód, napiš ho: ").strip()
        r = post("/login", {"account": mail, "code": kod})
    elif r.get("loginType") == "tfa":
        print("Účet má dvoufázové ověření, tohle skript neumí."); sys.exit(1)
if not r.get("accessToken"):
    print("Token se nezískal, odpověď:", {k: v for k, v in r.items() if k != "accessToken"}); sys.exit(1)
print("\nBAMBU_TOKEN=" + r["accessToken"])
